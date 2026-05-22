import pytest
from fastapi.testclient import TestClient
from phase_0.app import app, SimpleLead, SessionLocal, MOCK_OUTBOX

client = TestClient(app)

def setup_function():
    # Clear database and logs before each test
    db = SessionLocal()
    db.query(SimpleLead).delete()
    db.commit()
    db.close()
    MOCK_OUTBOX.clear()

def test_hubspot_webhook_ingestion():
    # 1. Trigger inbound webhook event
    payload = {
        "contact_id": "hs-test-123",
        "firstname": "Sarah",
        "lastname": "Connor",
        "email": "sarah@cyberdyne.io",
        "company": "Cyberdyne Systems",
        "jobtitle": "VP of Infrastructure"
    }
    
    response = client.post("/webhook/hubspot", json=payload)
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    
    # 2. Check SQLite database state
    db = SessionLocal()
    lead = db.query(SimpleLead).filter(SimpleLead.hubspot_id == "hs-test-123").first()
    assert lead is not None
    assert lead.first_name == "Sarah"
    assert lead.last_name == "Connor"
    assert lead.email == "sarah@cyberdyne.io"
    assert lead.company == "Cyberdyne Systems"
    assert lead.job_title == "VP of Infrastructure"
    assert "cyberdyne" in lead.draft_subject.lower()
    assert lead.status == "PENDING"
    db.close()

def test_approve_email_flow():
    # 1. Direct inject lead to test approval flow
    db = SessionLocal()
    lead = SimpleLead(
        hubspot_id="hs-test-456",
        first_name="John",
        last_name="Connor",
        email="john@resistance.net",
        company="Resistance",
        job_title="Commander",
        draft_subject="solving CRM latency at Resistance",
        draft_body="Hi John,\n\nI noticed you are leading operations at Resistance...\n\nBest,\nAROS Autopilot",
        confidence_score="0.95",
        status="PENDING"
    )
    db.add(lead)
    db.commit()
    lead_id = lead.id
    db.close()
    
    # 2. Trigger approval route
    response = client.post(f"/api/approve/{lead_id}")
    # Redirects back to dashboard, so status code is 303 (or 200 if client follows redirects)
    assert response.status_code in [200, 303]
    
    # 3. Assert database update
    db = SessionLocal()
    updated_lead = db.query(SimpleLead).filter(SimpleLead.id == lead_id).first()
    assert updated_lead.status == "APPROVED"
    assert updated_lead.approved_at is not None
    db.close()
    
    # 4. Assert mock outbox delivery log
    assert len(MOCK_OUTBOX) == 1
    email = MOCK_OUTBOX[0]
    assert email["to"] == "john@resistance.net"
    assert email["subject"] == "solving CRM latency at Resistance"
    assert "john@resistance.net" in email["to"]
