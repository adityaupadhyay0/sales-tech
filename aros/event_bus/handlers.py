import logging
from aros.schemas.events import RevenueEvent
from aros.database import SessionLocal
from aros.models.account import Account
from aros.models.contact import Contact
from aros.models.agent_task import AgentTask
from aros.workflow.engine import WorkflowInstance, WorkflowEngine
from aros.agents.research import ResearchAgent
from aros.agents.qualification import QualificationAgent
from aros.agents.outreach import OutreachAgent
from aros.agents.arbitrator import ArbitratorAgent

logger = logging.getLogger("aros.handlers")

async def handle_crm_lead_sync(event: RevenueEvent):
    """
    Subscribed to 'crm.lead.sync' event.
    Ingests lead and triggers sequential multi-agent workflow execution.
    """
    db = SessionLocal()
    try:
        payload = event.payload
        contact_id = payload.get("contact_id")
        email = payload.get("email")
        company_name = payload.get("company", "Unknown Company")
        domain = email.split("@")[1] if "@" in email else "domain.com"
        
        # 1. Ensure Account exists
        account = db.query(Account).filter(Account.domain == domain).first()
        if not account:
            account = Account(name=company_name, domain=domain)
            db.add(account)
            db.commit()
            db.refresh(account)

        # 2. Ensure Contact exists
        contact = db.query(Contact).filter(Contact.email == email).first()
        if not contact:
            contact = Contact(
                id=contact_id,
                account_id=account.id,
                first_name=payload.get("firstname", "Unknown"),
                last_name=payload.get("lastname", "User"),
                email=email,
                role=payload.get("jobtitle")
            )
            db.add(contact)
            db.commit()
            db.refresh(contact)

        # 3. Define the multi-agent workflow DAG steps
        research_agent = ResearchAgent("ResearchAgent", db)
        qual_agent = QualificationAgent("QualificationAgent", db)
        outreach_agent = OutreachAgent("OutreachAgent", db)
        arbitrator_agent = ArbitratorAgent("ArbitratorAgent", db)

        # Step Functions
        async def step_research(ctx):
            res = await research_agent.run({"contact_id": contact.id})
            return {"research_result": res}

        async def step_qualification(ctx):
            res = await qual_agent.run({"contact_id": contact.id})
            return {"qualification_result": res}

        async def step_outreach(ctx):
            res = await outreach_agent.run({"contact_id": contact.id})
            return {"outreach_result": res}

        async def step_arbitration(ctx):
            # Pass any custom simulation risk flags from the event payload
            res = await arbitrator_agent.run({
                "contact_id": contact.id,
                "simulated_churn_risk": payload.get("simulated_churn_risk", False)
            })
            return {"arbitration_result": res}

        steps = [
            {"name": "research", "fn": step_research},
            {"name": "qualification", "fn": step_qualification},
            {"name": "outreach", "fn": step_outreach},
            {"name": "arbitration", "fn": step_arbitration}
        ]

        # 4. Initialize and run workflow
        wf_instance = WorkflowInstance("Lead Ingestion to Copywriting Flow", {
            "contact_id": contact.id,
            "account_id": account.id
        })
        
        # Helper callback to record the final outputs in the database Task log
        async def task_creator_callback(instance, step_name):
            pass # Hook for future checkpoint updates if needed

        wf_instance.context["task_callback"] = task_creator_callback

        engine = WorkflowEngine(db, None)
        await engine.execute_workflow(wf_instance, steps)

        # 5. Extract final agent results and write Task records
        ctx = wf_instance.context
        res_data = ctx.get("research_result", {})
        qual_data = ctx.get("qualification_result", {})
        out_data = ctx.get("outreach_result", {})
        arb_data = ctx.get("arbitration_result", {})

        # Create production AgentTask record awaiting manual review
        allowed = arb_data.get("allow_execution", True)
        task_status = "AWAITING_APPROVAL" if allowed else "FAILED"
        
        # If suppressed due to safety violations, log the denial trace
        denial_reason = arb_data.get("denial_reason")
        trace_log = {
            "workflow_history": wf_instance.execution_history,
            "research_trace": res_data.get("reasoning_trace"),
            "qualification_trace": qual_data.get("reasoning_trace"),
            "outreach_trace": out_data.get("reasoning_trace"),
            "arbitration_trace": arb_data.get("reasoning_trace"),
            "denial_reason": denial_reason
        }

        task = AgentTask(
            agent_type="OUTREACH",
            status=task_status,
            input_data={"contact_id": contact.id},
            output_data={
                "subject": out_data.get("subject"),
                "body": out_data.get("body"),
                "icp_fit_score": qual_data.get("icp_fit_score"),
                "buying_readiness": qual_data.get("buying_readiness"),
                "risk_vectors": qual_data.get("risk_vectors")
            },
            decision_trace=trace_log,
            approval_required=True
        )
        db.add(task)
        db.commit()

        logger.info(f"Ingestion workflow complete for contact {contact.id}. Task status: {task_status}")
    except Exception as e:
        logger.error(f"Failed to execute ingestion workflow: {e}", exc_info=True)
    finally:
        db.close()
