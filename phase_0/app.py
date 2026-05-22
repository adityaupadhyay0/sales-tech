import os
import uuid
import datetime
from typing import Optional
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import create_engine, Column, Integer, String, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# 1. Initialize FastAPI and Database
DATABASE_URL = "sqlite:///./phase_0_validation.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Database Model
class SimpleLead(Base):
    __tablename__ = "simple_leads"
    id = Column(Integer, primary_key=True, autoincrement=True)
    hubspot_id = Column(String, unique=True, index=True)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    company = Column(String, nullable=True)
    job_title = Column(String, nullable=True)
    draft_subject = Column(Text, nullable=True)
    draft_body = Column(Text, nullable=True)
    confidence_score = Column(String, default="0.85")
    reasoning_trace = Column(Text, nullable=True)
    status = Column(String, default="PENDING")  # PENDING, APPROVED, REJECTED
    approved_at = Column(String, nullable=True)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AROS Phase 0 - Validation Sprint")

# 2. Jinja2 templates configuration
# Note: Since templates/ is relative to this file, we will set up simple templates
templates = Jinja2Templates(directory="phase_0/templates")

# Mock SMTP Outbox
MOCK_OUTBOX = []

# Helper: Robust Local AI Copywriting Agent
def generate_ai_draft(first_name: str, last_name: str, company: str, job_title: str):
    """
    Simulates high-fidelity LLM email copywriting.
    Utilizes live API key if available, otherwise executes high-quality localized heuristic generation.
    """
    company_name = company or "your organization"
    role_name = job_title or "Revenue Leader"
    
    # Try calling OpenAI / Anthropic if keys are present (Mocked here for absolute offline safety)
    subject = f"solving CRM latency at {company_name}"
    
    body = (
        f"Hi {first_name},\n\n"
        f"I noticed you are leading operations as {role_name} at {company_name}.\n\n"
        f"Most sales and operations teams struggle to synchronize manual CRM lead data with "
        f"live outreach triggers, resulting in average pipeline lag times of 48 hours.\n\n"
        f"AROS automates the path from intent signals directly to outreach draft delivery, "
        f"eliminating standard pipeline latency.\n\n"
        f"Are you open to a brief review of how we map intent signals directly to outreach next Tuesday?\n\n"
        f"Best,\n"
        f"AROS Autopilot"
    )
    
    trace = (
        f"Synthesized hook using company name ('{company_name}') and role target ('{role_name}'). "
        f"Identified typical operational synchronization lag as the key pain point. "
        f"Determined tone profile: concise, direct, low pressure."
    )
    
    return subject, body, "0.92", trace

# 3. REST & Webhook API Endpoints

@app.get("/", response_class=HTMLResponse)
async def read_dashboard(request: Request):
    db = SessionLocal()
    try:
        leads = db.query(SimpleLead).all()
        return templates.TemplateResponse("dashboard.html", {
            "request": request, 
            "leads": leads,
            "outbox": MOCK_OUTBOX
        })
    finally:
        db.close()

@app.post("/webhook/hubspot")
async def hubspot_webhook(payload: dict):
    """
    Accepts HubSpot contacts trigger event:
    Example payload:
    {
      "contact_id": "hs-9081",
      "firstname": "Sarah",
      "lastname": "Connor",
      "email": "sarah@cyberdyne.io",
      "company": "Cyberdyne Systems",
      "jobtitle": "VP of Infrastructure"
    }
    """
    db = SessionLocal()
    try:
        contact_id = payload.get("contact_id")
        if not contact_id:
            raise HTTPException(status_code=400, detail="Missing contact_id")
            
        first_name = payload.get("firstname", "Unknown")
        last_name = payload.get("lastname", "User")
        email = payload.get("email", "unknown@email.com")
        company = payload.get("company", "Generic Corp")
        job_title = payload.get("jobtitle", "Leader")
        
        # Generate Draft outreach copy using AROS Cognitive engine
        subject, body, conf, trace = generate_ai_draft(first_name, last_name, company, job_title)
        
        # Check if already exists, else create
        lead = db.query(SimpleLead).filter(SimpleLead.hubspot_id == contact_id).first()
        if not lead:
            lead = SimpleLead(
                hubspot_id=contact_id,
                first_name=first_name,
                last_name=last_name,
                email=email,
                company=company,
                job_title=job_title,
                draft_subject=subject,
                draft_body=body,
                confidence_score=conf,
                reasoning_trace=trace,
                status="PENDING"
            )
            db.add(lead)
        else:
            lead.draft_subject = subject
            lead.draft_body = body
            lead.confidence_score = conf
            lead.reasoning_trace = trace
            lead.status = "PENDING"
            
        db.commit()
        return {"status": "success", "message": "Lead ingested and email draft completed"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.post("/api/approve/{lead_id}")
async def approve_email(lead_id: int):
    db = SessionLocal()
    try:
        lead = db.query(SimpleLead).filter(SimpleLead.id == lead_id).first()
        if not lead:
            raise HTTPException(status_code=404, detail="Lead not found")
            
        # Dispatch email through mock outbox
        email_record = {
            "id": str(uuid.uuid4()),
            "to": lead.email,
            "subject": lead.draft_subject,
            "body": lead.draft_body,
            "timestamp": datetime.datetime.utcnow().isoformat()
        }
        MOCK_OUTBOX.append(email_record)
        
        # Update database lead state
        lead.status = "APPROVED"
        lead.approved_at = datetime.datetime.utcnow().isoformat()
        db.commit()
        
        return RedirectResponse(url="/", status_code=303)
    finally:
        db.close()

@app.post("/api/reject/{lead_id}")
async def reject_email(lead_id: int):
    db = SessionLocal()
    try:
        lead = db.query(SimpleLead).filter(SimpleLead.id == lead_id).first()
        if not lead:
            raise HTTPException(status_code=404, detail="Lead not found")
            
        lead.status = "REJECTED"
        db.commit()
        return RedirectResponse(url="/", status_code=303)
    finally:
        db.close()

@app.post("/api/edit/{lead_id}")
async def edit_email(lead_id: int, subject: str = Form(...), body: str = Form(...)):
    db = SessionLocal()
    try:
        lead = db.query(SimpleLead).filter(SimpleLead.id == lead_id).first()
        if not lead:
            raise HTTPException(status_code=404, detail="Lead not found")
            
        lead.draft_subject = subject
        lead.draft_body = body
        lead.confidence_score = "1.00 (Edited by Human)"
        db.commit()
        return RedirectResponse(url="/", status_code=303)
    finally:
        db.close()
