import pytest
from aros.models.account import Account
from aros.models.contact import Contact
from aros.models.agent_task import AgentTask
from aros.schemas.events import RevenueEvent, EventHeader
from aros.event_bus.handlers import handle_crm_lead_sync

@pytest.mark.asyncio
async def test_lead_ingestion_to_copywriting_workflow_success(db_session, monkeypatch):
    """
    Verifies successful path: lead sync -> enrichment -> scoring -> copywriting -> safety pass.
    Assures an AgentTask is successfully written to database in AWAITING_APPROVAL state.
    """
    # 1. Override the global SessionLocal inside the handler file so it uses our function-isolated db session
    import aros.event_bus.handlers as handlers
    monkeypatch.setattr(handlers, "SessionLocal", lambda: db_session)

    # 2. Simulate HubSpot incoming lead sync event
    payload = {
        "contact_id": "hs-contact-9900",
        "firstname": "John",
        "lastname": "Connor",
        "email": "john@cyberdyne.io",
        "company": "Cyberdyne Systems",
        "jobtitle": "VP of Infrastructure"
    }
    
    event = RevenueEvent(
        header=EventHeader(
            event_type="crm.lead.sync",
            source="system.crm_sync"
        ),
        payload=payload
    )

    # 3. Call handler synchronously
    await handle_crm_lead_sync(event)

    # 4. Assert entities created in test database
    account = db_session.query(Account).filter(Account.domain == "cyberdyne.io").first()
    assert account is not None
    assert float(account.annual_recurring_revenue) == 12000000.00
    assert account.buying_readiness == "HOT"

    contact = db_session.query(Contact).filter(Contact.email == "john@cyberdyne.io").first()
    assert contact is not None
    assert contact.role == "VP of Infrastructure"

    # 5. Assert AgentTask created in AWAITING_APPROVAL state with rich data payload
    task = db_session.query(AgentTask).filter(AgentTask.agent_type == "OUTREACH").first()
    assert task is not None
    assert task.status == "AWAITING_APPROVAL"
    assert task.output_data["subject"] == "solving CRM sync latency at Cyberdyne Systems"
    assert "CRM sync latencies" in task.output_data["body"]
    assert task.output_data["icp_fit_score"] == 100
    
    # 6. Verify decision reasoning traces are logged
    assert "research_trace" in task.decision_trace
    assert "qualification_trace" in task.decision_trace
    assert "outreach_trace" in task.decision_trace
    assert "arbitration_trace" in task.decision_trace

@pytest.mark.asyncio
async def test_lead_ingestion_suppressed_due_to_churn_safety(db_session, monkeypatch):
    """
    Verifies safety block: lead sync with simulated active churn risk flag.
    Assures the workflow executes, but the resulting AgentTask state is saved as FAILED (Suppressed).
    """
    import aros.event_bus.handlers as handlers
    monkeypatch.setattr(handlers, "SessionLocal", lambda: db_session)

    payload = {
        "contact_id": "hs-contact-9911",
        "firstname": "Sarah",
        "lastname": "Connor",
        "email": "sarah@cyberdyne.io",
        "company": "Cyberdyne Systems",
        "jobtitle": "VP of Infrastructure",
        "simulated_churn_risk": True  # Safety suppression trigger flag
    }
    
    event = RevenueEvent(
        header=EventHeader(
            event_type="crm.lead.sync",
            source="system.crm_sync"
        ),
        payload=payload
    )

    await handle_crm_lead_sync(event)

    # Assert AgentTask created in FAILED state due to safety policy block
    task = db_session.query(AgentTask).filter(AgentTask.agent_type == "OUTREACH").first()
    assert task is not None
    assert task.status == "FAILED"
    assert "active customer retention risk" in task.decision_trace["denial_reason"]
