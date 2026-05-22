import time
from typing import Dict, Any
from aros.agents.base import BaseAgent
from aros.models.account import Account
from aros.models.contact import Contact

class ArbitratorAgent(BaseAgent):
    async def run(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        start_time = time.time()
        
        contact_id = task_input.get("contact_id")
        account = self.db.query(Account).join(
            Contact, Contact.account_id == Account.id
        ).filter(Contact.id == contact_id).first()

        allow_execution = True
        denial_reason = None
        resolution_tier = "TIER_1_SAFETY_CONSTRAINT"

        # Tier 1: Hardcoded Safety Constraints
        if account:
            if account.health_score < 40:
                allow_execution = False
                denial_reason = "Outbound outreach paused due to critical health alert (active retention threat detected)."
            elif account.buying_readiness == "HOT" and task_input.get("agent_type") == "OUTREACH":
                resolution_tier = "TIER_2_STRATEGIC_ARBITRATION"

        # Tier 2: Strategic Arbitrator Reasoning
        if task_input.get("simulated_churn_risk", False):
            allow_execution = False
            denial_reason = "Outbound outreach suppressed due to active customer retention risk signal."

        # Tier 3: Opt-out check
        contact = self.db.query(Contact).filter(Contact.id == contact_id).first()
        if contact and contact.communication_preference == "OPT_OUT":
            allow_execution = False
            denial_reason = "Contact has opted out of communication."

        result = {
            "allow_execution": allow_execution,
            "resolution_tier": resolution_tier,
            "denial_reason": denial_reason,
            "required_human_intervention": not allow_execution,
            "confidence_score": 1.0,
            "reasoning_trace": f"Evaluated hierarchical safety filters. Verdict: {allow_execution}"
        }

        self.log_diagnostic_trace("arbitration_check", time.time() - start_time, {"allowed": allow_execution})
        return result
