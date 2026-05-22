import logging
from datetime import datetime
from fastapi import FastAPI, HTTPException, Depends, Form
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import httpx

from aros.database import engine, Base, get_db
from aros.models.account import Account
from aros.models.contact import Contact
from aros.models.agent_task import AgentTask
from aros.models.audit_log import AuditLog
from aros.workflow.engine import WorkflowState, WorkflowInstance, WorkflowEngine
from aros.agents.followup import FollowupAgent
from aros.agents.meeting import MeetingAgent
from aros.agents.intelligence import ForecastAgent, IntelligenceAgent
from aros.schemas.events import RevenueEvent, EventHeader
from aros.event_bus.bus import global_bus
from aros.event_bus.handlers import handle_crm_lead_sync
from aros.integrations.mock_hubspot import router as hubspot_router
from aros.integrations.mock_gmail import MockGmailAdapter

# 1. Initialize databases
Base.metadata.create_all(bind=engine)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("aros.main")

app = FastAPI(title="AROS - Autonomous Revenue Operating System")

# Enable CORS for cross-origin Dashboard dashboard development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount external mock integration routes
app.include_router(hubspot_router)

# Register central Event Bus subscriptions
global_bus.subscribe("crm.lead.sync", handle_crm_lead_sync)

@app.on_event("startup")
async def startup_event():
    logger.info("AROS Production Gateway initialized successfully.")

# Gmail adapter instance
gmail_adapter = MockGmailAdapter()

@app.get("/api/intelligence/forecast")
async def get_forecast(db: Session = Depends(get_db)):
    agent = ForecastAgent("ForecastAgent", db)
    return await agent.run({})

@app.get("/api/intelligence/strategic")
async def get_strategic_insights(db: Session = Depends(get_db)):
    agent = IntelligenceAgent("IntelligenceAgent", db)
    return await agent.run({})

@app.post("/webhook/hubspot")
async def receive_hubspot_webhook(payload: dict):
    logger.info(f"Received HubSpot Webhook notification: {payload}")
    contact_id = payload.get("contact_id")
    email = payload.get("email")
    if not contact_id or not email:
        raise HTTPException(status_code=400, detail="Missing required webhook parameters: contact_id and email")

    event = RevenueEvent(
        header=EventHeader(event_type="crm.lead.sync", source="system.crm_sync"),
        payload=payload
    )
    await global_bus.publish(event)
    return {"status": "success", "event_id": event.header.event_id}

@app.get("/api/digest")
async def get_daily_digest(db: Session = Depends(get_db)):
    tasks = db.query(AgentTask).filter(AgentTask.status == "AWAITING_APPROVAL").all()
    digest = []
    
    for task in tasks:
        contact_id = task.input_data.get("contact_id")
        contact = db.query(Contact).filter(Contact.id == contact_id).first()
        account = db.query(Account).filter(Account.id == contact.account_id).first() if contact else None
        
        digest.append({
            "task_id": task.id,
            "agent_type": task.agent_type,
            "status": task.status,
            "created_at": task.created_at.isoformat(),
            "contact": {
                "name": f"{contact.first_name} {contact.last_name}" if contact else "Unknown Contact",
                "email": contact.email if contact else "",
                "role": contact.role if contact else ""
            } if contact else None,
            "account": {
                "name": account.name if account else "Unknown Account",
                "domain": account.domain if account else "",
                "arr": float(account.annual_recurring_revenue) if account else 0.0,
                "readiness": account.buying_readiness if account else "COLD"
            } if account else None,
            "output": task.output_data,
            "decision_trace": task.decision_trace
        })
        
    return {
        "digest_count": len(digest),
        "tasks": digest,
        "sent_outbox": gmail_adapter.get_outbox()
    }

@app.post("/api/approve/{task_id}")
async def approve_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(AgentTask).filter(AgentTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Agent Task not found")

    contact_id = task.input_data.get("contact_id")
    contact = db.query(Contact).filter(Contact.id == contact_id).first()
    if not contact:
        raise HTTPException(status_code=404, detail="Associated contact record not found")

    subject = task.output_data.get("subject")
    body = task.output_data.get("body")

    await gmail_adapter.send_draft_email(contact.email, subject, body)

    # Sync back to HubSpot
    hubspot_url = "http://localhost:8000/api/hubspot/v3/objects/notes"
    note_payload = {
        "properties": {
            "hs_note_body": f"AROS Outreach Sent: {subject}\n\n{body}",
            "hs_timestamp": datetime.utcnow().isoformat()
        },
        "associations": [{"to": {"id": contact.id}, "type": "contact_to_note"}]
    }
    try:
        async with httpx.AsyncClient() as client:
            await client.post(hubspot_url, json=note_payload)
    except Exception as e:
        logger.warning(f"Failed to sync outreach note to HubSpot: {e}")

    task.status = "COMPLETED"
    task.completed_at = datetime.utcnow()
    task.approved_by = "human.operator"
    
    audit = AuditLog(
        event_type="action.approved",
        actor="human.operator",
        description=f"Approved and sent outreach email to {contact.email}"
    )
    db.add(audit)
    db.commit()

    wf_instance_id = task.input_data.get("workflow_instance_id")
    if wf_instance_id:
        wf_state = db.query(WorkflowState).filter(WorkflowState.instance_id == wf_instance_id).first()
        if wf_state:
            instance = WorkflowInstance.from_db(wf_state)
            followup_agent = FollowupAgent("FollowupAgent", db)

            async def step_followup(ctx):
                res = await followup_agent.run({
                    "contact_id": contact.id,
                    "original_subject": subject,
                    "followup_count": 1
                })
                return {"followup_result": res}

            steps = [
                {"name": "research", "fn": None},
                {"name": "qualification", "fn": None},
                {"name": "outreach", "fn": None},
                {"name": "arbitration", "fn": None},
                {"name": "human_approval", "fn": lambda ctx: None, "manual_approval": True},
                {"name": "followup_1", "fn": step_followup}
            ]

            engine = WorkflowEngine(db, None)
            instance.current_step_index += 1
            await engine.execute_workflow(instance, steps)

    return {"status": "success", "message": f"Email dispatched and workflow resumed for {contact.email}"}

@app.post("/api/reject/{task_id}")
async def reject_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(AgentTask).filter(AgentTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Agent Task not found")

    task.status = "FAILED"
    task.completed_at = datetime.utcnow()
    
    audit = AuditLog(
        event_type="action.rejected",
        actor="human.operator",
        description=f"Rejected outreach task draft {task_id}"
    )
    db.add(audit)
    db.commit()

    wf_instance_id = task.input_data.get("workflow_instance_id")
    if wf_instance_id:
        wf_state = db.query(WorkflowState).filter(WorkflowState.instance_id == wf_instance_id).first()
        if wf_state:
            wf_state.status = "FAILED"
            db.commit()

    return {"status": "success", "message": f"Task draft rejected successfully"}

@app.post("/api/edit/{task_id}")
async def edit_task_output(task_id: str, subject: str = Form(...), body: str = Form(...), db: Session = Depends(get_db)):
    task = db.query(AgentTask).filter(AgentTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Agent Task not found")

    task.output_data["subject"] = subject
    task.output_data["body"] = body
    task.output_data["human_corrected"] = True
    
    db.commit()
    return {"status": "success", "message": "Draft corrections successfully saved"}
