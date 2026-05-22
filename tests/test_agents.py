import pytest
from aros.models.account import Account
from aros.models.contact import Contact
from aros.agents.research import ResearchAgent
from aros.agents.qualification import QualificationAgent
from aros.agents.outreach import OutreachAgent
from aros.agents.arbitrator import ArbitratorAgent

@pytest.mark.asyncio
async def test_research_agent(db_session):
    account = Account(name="Siberia Inc", domain="siberia.io")
    db_session.add(account)
    db_session.commit()
    
    contact = Contact(account_id=account.id, first_name="Boris", last_name="Blade", email="boris@siberia.io")
    db_session.add(contact)
    db_session.commit()

    agent = ResearchAgent("TestResearch", db_session)
    result = await agent.run({"contact_id": contact.id})

    assert result["confidence_score"] == 0.92
    assert "signals" in result["company_profile"]
    assert "hiring_growth_marketing" in result["company_profile"]["signals"]
    assert "lead_scoring_inefficiency" in result["contact_persona"]["pain_points"]

@pytest.mark.asyncio
async def test_qualification_scoring(db_session):
    account = Account(name="MegaCorp", domain="megacorp.com", annual_recurring_revenue=15000000.00, product_usage_profile={"tech_stack": ["Salesforce"]})
    db_session.add(account)
    db_session.commit()
    
    contact = Contact(account_id=account.id, first_name="James", last_name="Weyland", email="weyland@megacorp.com", role="VP of Operations")
    db_session.add(contact)
    db_session.commit()

    agent = QualificationAgent("TestQual", db_session)
    result = await agent.run({"contact_id": contact.id})

    assert result["icp_fit_score"] == 100  # 50 + 25 (revenue) + 15 (salesforce) + 10 (VP role)
    assert result["buying_readiness"] == "HOT"
    assert "legacy_tool_friction" in result["risk_vectors"]

@pytest.mark.asyncio
async def test_outreach_email_generation(db_session):
    account = Account(name="Hyperion", domain="hyperion.net")
    db_session.add(account)
    db_session.commit()
    
    contact = Contact(account_id=account.id, first_name="Aenea", last_name="Lamia", email="aenea@hyperion.net", role="Director")
    db_session.add(contact)
    db_session.commit()

    agent = OutreachAgent("TestOutreach", db_session)
    result = await agent.run({"contact_id": contact.id})

    assert "subject" in result
    assert "body" in result
    assert "Hi Aenea" in result["body"]
    assert "!" not in result["body"]  # copy constraint: no exclamation marks!

@pytest.mark.asyncio
async def test_arbitrator_suppression_logic(db_session):
    # Setup high risk account (low health score)
    account = Account(name="Chunky Corp", domain="chunky.com", health_score=30)
    db_session.add(account)
    db_session.commit()
    
    contact = Contact(account_id=account.id, first_name="Mark", last_name="Sloan", email="mark@chunky.com")
    db_session.add(contact)
    db_session.commit()

    agent = ArbitratorAgent("TestArbitrator", db_session)
    
    # Case 1: Triggered by low health score
    result1 = await agent.run({"contact_id": contact.id})
    assert result1["allow_execution"] is False
    assert "retention threat" in result1["denial_reason"]
    
    # Case 2: Triggered by simulated churn risk flag
    account.health_score = 90
    db_session.commit()
    result2 = await agent.run({"contact_id": contact.id, "simulated_churn_risk": True})
    assert result2["allow_execution"] is False
    assert "retention risk" in result2["denial_reason"]
