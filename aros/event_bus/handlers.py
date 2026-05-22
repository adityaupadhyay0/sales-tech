import logging
from datetime import datetime
from aros.schemas.events import RevenueEvent
from aros.database import SessionLocal
from aros.models.account import Account
from aros.models.contact import Contact
from aros.models.opportunity import Opportunity
from aros.models.agent_task import AgentTask
from aros.workflow.engine import WorkflowInstance, WorkflowEngine, WorkflowState
from aros.agents.research import ResearchAgent
from aros.agents.qualification import QualificationAgent
from aros.agents.outreach import OutreachAgent
from aros.agents.arbitrator import ArbitratorAgent
from aros.agents.classifier import ResponseClassifierAgent
from aros.agents.meeting import MeetingAgent
from aros.memory import global_memory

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

            # Phase 1: Opportunity Lifecycle Management
            score = res.get("icp_fit_score", 0)
            if score >= 70:
                opp = db.query(Opportunity).filter(Opportunity.account_id == account.id).first()
                if not opp:
                    opp = Opportunity(
                        account_id=account.id,
                        name=f"New Opp - {account.name}",
                        stage="QUALIFIED" if score >= 90 else "PROSPECT",
                        momentum_score=score
                    )
                    db.add(opp)
                    logger.info(f"Created Opportunity for {account.name} based on ICP fit score {score}")
                else:
                    opp.momentum_score = max(opp.momentum_score, score)
                db.commit()

            return {"qualification_result": res}

        async def step_outreach(ctx):
            res = await outreach_agent.run({"contact_id": contact.id})
            return {"outreach_result": res}

        async def step_arbitration(ctx):
            res = await arbitrator_agent.run({
                "contact_id": contact.id,
                "simulated_churn_risk": payload.get("simulated_churn_risk", False)
            })
            return {"arbitration_result": res}

        steps = [
            {"name": "research", "fn": step_research},
            {"name": "qualification", "fn": step_qualification},
            {"name": "outreach", "fn": step_outreach},
            {"name": "arbitration", "fn": step_arbitration},
            {"name": "human_approval", "fn": lambda ctx: None, "manual_approval": True}
        ]

        # 4. Initialize and run workflow
        wf_instance = WorkflowInstance("Lead Ingestion to Copywriting Flow", {
            "contact_id": contact.id,
            "account_id": account.id,
            "event_payload": payload
        })
        
        engine = WorkflowEngine(db, None)
        await engine.execute_workflow(wf_instance, steps)

        # 5. Extract final agent results and write Task records if workflow reached HITL
        if wf_instance.state == "AWAITING_APPROVAL":
            ctx = wf_instance.context
            res_data = ctx.get("research_result", {})
            qual_data = ctx.get("qualification_result", {})
            out_data = ctx.get("outreach_result", {})
            arb_data = ctx.get("arbitration_result", {})

            allowed = arb_data.get("allow_execution", True)

            task = AgentTask(
                agent_type="OUTREACH",
                status="AWAITING_APPROVAL" if allowed else "FAILED",
                input_data={"contact_id": contact.id, "workflow_instance_id": wf_instance.instance_id},
                output_data={
                    "subject": out_data.get("subject"),
                    "body": out_data.get("body"),
                    "icp_fit_score": qual_data.get("icp_fit_score"),
                    "buying_readiness": qual_data.get("buying_readiness")
                },
                decision_trace={
                    "workflow_history": wf_instance.execution_history,
                    "research_trace": res_data.get("reasoning_trace"),
                    "qualification_trace": qual_data.get("reasoning_trace"),
                    "outreach_trace": out_data.get("reasoning_trace"),
                    "arbitration_trace": arb_data.get("reasoning_trace"),
                    "denial_reason": arb_data.get("denial_reason")
                },
                approval_required=True
            )
            db.add(task)

            if not allowed:
                # Update workflow state to FAILED
                wf_state = db.query(WorkflowState).filter(WorkflowState.instance_id == wf_instance.instance_id).first()
                if wf_state:
                    wf_state.status = "FAILED"

            db.commit()

        logger.info(f"Ingestion workflow complete for contact {contact.id}. Instance status: {wf_instance.state}")
    except Exception as e:
        logger.error(f"Failed to execute ingestion workflow: {e}", exc_info=True)
    finally:
        db.close()

async def handle_inbound_email(payload: dict):
    """
    Handles inbound email event.
    Classifies intent and triggers appropriate workflow transition.
    """
    db = SessionLocal()
    try:
        from_email = payload.get("from")
        body = payload.get("body")

        # 1. Identify Contact
        contact = db.query(Contact).filter(Contact.email == from_email).first()
        if not contact:
            logger.warning(f"Received email from unknown contact: {from_email}")
            return

        # 2. Store in Semantic Memory
        await global_memory.store(body, {
            "type": "inbound_email",
            "contact_id": contact.id,
            "email": from_email,
            "timestamp": datetime.utcnow().isoformat()
        })

        # 3. Classify Response
        classifier = ResponseClassifierAgent("ClassifierAgent", db)
        classification_res = await classifier.run({"email_body": body})
        intent = classification_res["classification"]
        
        logger.info(f"Inbound email from {from_email} classified as {intent}")

        # 4. Find active workflow for this contact and transition
        wf_state = db.query(WorkflowState).filter(
            WorkflowState.context["contact_id"].as_string() == contact.id,
            WorkflowState.status != "COMPLETED",
            WorkflowState.status != "FAILED"
        ).first()

        if wf_state and intent == "POSITIVE_INTENT":
            # Resume workflow to Meeting Coordination
            instance = WorkflowInstance.from_db(wf_state)
            meeting_agent = MeetingAgent("MeetingAgent", db)

            async def step_meeting(ctx):
                res = await meeting_agent.run({"contact_id": contact.id})
                return {"meeting_result": res}

            steps = [
                # In a real system, we'd reconstruct or dynamically extend the steps
                {"name": "research", "fn": None},
                {"name": "qualification", "fn": None},
                {"name": "outreach", "fn": None},
                {"name": "arbitration", "fn": None},
                {"name": "human_approval", "fn": None, "manual_approval": True},
                {"name": "meeting_coordination", "fn": step_meeting}
            ]

            engine = WorkflowEngine(db, None)
            instance.current_step_index = 5 # Jump to meeting coordination
            await engine.execute_workflow(instance, steps)

        elif intent == "NEGATIVE_OPT_OUT":
            # Terminate workflow and mark contact as opted-out
            if wf_state:
                wf_state.status = "FAILED"
                db.commit()
            contact.communication_preference = "OPT_OUT"
            db.commit()

    except Exception as e:
        logger.error(f"Failed to handle inbound email: {e}", exc_info=True)
    finally:
        db.close()
