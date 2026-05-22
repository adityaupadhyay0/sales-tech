import pytest
from fastapi.testclient import TestClient
from aros.main import app
from aros.database import SessionLocal, Base, engine
from aros.models.agent_task import AgentTask
from aros.models.contact import Contact
from aros.models.account import Account
from aros.workflow.engine import WorkflowState

client = TestClient(app)

@pytest.fixture
def db_session():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)

def test_workflow_resumption_after_approval(db_session, monkeypatch):
    # 1. Setup mock data
    account = Account(name="Test Co", domain="test.co")
    db_session.add(account)
    db_session.commit()

    contact = Contact(account_id=account.id, first_name="Alice", last_name="Smith", email="alice@test.co")
    db_session.add(contact)
    db_session.commit()

    # Simulate a paused workflow
    wf_id = "test-wf-123"
    wf_state = WorkflowState(
        instance_id=wf_id,
        workflow_name="Lead Ingestion to Copywriting Flow",
        status="AWAITING_APPROVAL",
        current_step_index=4, # human_approval step
        context={"contact_id": contact.id, "account_id": account.id},
        execution_history=[]
    )
    db_session.add(wf_state)

    task = AgentTask(
        agent_type="OUTREACH",
        status="AWAITING_APPROVAL",
        input_data={"contact_id": contact.id, "workflow_instance_id": wf_id},
        output_data={"subject": "Test Subj", "body": "Test Body"},
        decision_trace={},
        approval_required=True
    )
    db_session.add(task)
    db_session.commit()

    # 2. Mock HubSpot call in approve_task
    # We'll just let it fail or mock it if needed.
    # For now, let's mock the note sync to avoid real network calls
    import httpx
    class MockResponse:
        def __init__(self, status_code):
            self.status_code = status_code
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, *args, **kwargs): return self

    monkeypatch.setattr(httpx.AsyncClient, "post", lambda *args, **kwargs: MockResponse(201).post())

    # 3. Call Approval API
    response = client.post(f"/api/approve/{task.id}")
    assert response.status_code == 200

    # 4. Verify Task is COMPLETED
    db_session.refresh(task)
    assert task.status == "COMPLETED"

    # 5. Verify Workflow resumed and COMPLETED (since followup_1 is the last step now)
    db_session.refresh(wf_state)
    assert wf_state.status == "COMPLETED"
    assert wf_state.current_step_index == 6 # indices: 0:research, 1:qual, 2:outreach, 3:arb, 4:HITL, 5:followup
    # Actually I added followup_1 at index 5. Index will be 6 after it completes.

    assert any(h["step"] == "followup_1" for h in wf_state.execution_history)
