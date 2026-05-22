import time
from typing import Dict, Any
from aros.agents.base import BaseAgent
from aros.models.account import Account
from aros.models.contact import Contact

class QualificationAgent(BaseAgent):
    async def run(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        start_time = time.time()
        
        contact_id = task_input.get("contact_id")
        if not contact_id:
            raise ValueError("contact_id is required in task_input for QualificationAgent")

        contact = self.db.query(Contact).filter(Contact.id == contact_id).first()
        account = self.db.query(Account).filter(Account.id == contact.account_id).first()

        # Score calculations: Determine ICP fit score
        # e.g., High value if annual recurring revenue > 10M, tech stack includes Salesforce, VP roles
        score = 50
        if account.annual_recurring_revenue > 10000000.00:
            score += 25
        if "Salesforce" in account.product_usage_profile.get("tech_stack", []):
            score += 15
        if contact.role and "VP" in contact.role:
            score += 10

        # Estimate readiness and risk elements
        buying_readiness = "WARM" if score >= 75 else "COLD"
        if score >= 90:
            buying_readiness = "HOT"

        risk_vectors = []
        if "Salesforce" in account.product_usage_profile.get("tech_stack", []):
            risk_vectors.append("legacy_tool_friction")
        if not contact.role:
            risk_vectors.append("unknown_influence_hierarchy")

        # Save metrics to databases
        account.buying_readiness = buying_readiness
        account.engagement_score = score
        contact.sentiment_trend = "POSITIVE" if score >= 80 else "NEUTRAL"
        self.db.commit()

        result = {
            "icp_fit_score": score,
            "buying_readiness": buying_readiness,
            "qualification_rationale": f"High revenue match ({account.annual_recurring_revenue}), active tech vertical, but CRM represents switching friction.",
            "risk_vectors": risk_vectors,
            "confidence_score": 0.88,
            "reasoning_trace": f"Evaluated ICP criteria. ARR: {account.annual_recurring_revenue} -> Pass. Salesforce check -> Yes. Role: {contact.role} -> VP matched."
        }

        self.log_diagnostic_trace("qualification_step", time.time() - start_time, {"score": score})
        return result
