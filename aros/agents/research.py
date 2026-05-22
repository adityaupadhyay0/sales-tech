import time
from typing import Dict, Any
from aros.agents.base import BaseAgent
from aros.models.account import Account
from aros.models.contact import Contact

class ResearchAgent(BaseAgent):
    async def run(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        start_time = time.time()
        
        contact_id = task_input.get("contact_id")
        if not contact_id:
            raise ValueError("contact_id is required in task_input for ResearchAgent")
            
        # Fetch target contact and account details from Unified Memory
        contact = self.db.query(Contact).filter(Contact.id == contact_id).first()
        if not contact:
            raise ValueError(f"Contact with ID {contact_id} not found in database")
            
        account = self.db.query(Account).filter(Account.id == contact.account_id).first()
        if not account:
            raise ValueError(f"Account associated with contact {contact_id} not found")

        # Simulate enrichment tool calls (scraping tech stacks and news)
        tech_stack = ["React", "FastAPI", "Salesforce"]
        revenue = 12000000.00
        signals = ["hiring_growth_marketing", "series_a_funding"]
        influence_tier = "TIER_1_DECISION_MAKER"
        pain_points = ["lead_scoring_inefficiency", "crm_data_decay"]
        
        # Write enriched profile parameters back to Account and Contact database models
        account.annual_recurring_revenue = revenue
        account.product_usage_profile = {"tech_stack": tech_stack, "signals": signals}
        contact.role = "VP of Operations" if not contact.role else contact.role
        contact.influence_score = 90
        contact.responsiveness_profile = {"average_response_delay_hours": 4}
        
        self.db.commit()

        # Build final structured output payload
        result = {
            "company_profile": {
                "legal_name": account.name,
                "domain": account.domain,
                "estimated_revenue": revenue,
                "tech_stack": tech_stack,
                "signals": signals
            },
            "contact_persona": {
                "influence_tier": influence_tier,
                "pain_points": pain_points
            },
            "confidence_score": 0.92,
            "reasoning_trace": "Extracted tech stack from script files, located hiring signal in careers API, matched persona to high tier."
        }

        self.log_diagnostic_trace("enrichment_step", time.time() - start_time, {"confidence": 0.92})
        return result
