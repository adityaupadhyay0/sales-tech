import pytest
from aros.models.account import Account
from aros.models.contact import Contact
from aros.models.opportunity import Opportunity
from aros.models.agent_task import AgentTask
from aros.models.audit_log import AuditLog

def test_account_creation(db_session):
    account = Account(name="Acme Corporation", domain="acme.com", annual_recurring_revenue=15000000.00)
    db_session.add(account)
    db_session.commit()
    
    saved = db_session.query(Account).filter(Account.domain == "acme.com").first()
    assert saved is not None
    assert saved.id is not None
    assert float(saved.annual_recurring_revenue) == 15000000.00
    assert saved.buying_readiness == "COLD"

def test_contact_account_relationship(db_session):
    account = Account(name="Weyland Industries", domain="weyland.corp")
    db_session.add(account)
    db_session.commit()
    
    contact = Contact(
        account_id=account.id,
        first_name="Ellen",
        last_name="Ripley",
        email="ripley@weyland.corp",
        role="Warrant Officer"
    )
    db_session.add(contact)
    db_session.commit()
    
    saved_contact = db_session.query(Contact).filter(Contact.email == "ripley@weyland.corp").first()
    assert saved_contact is not None
    assert saved_contact.account_id == account.id
    assert saved_contact.first_name == "Ellen"
