import time
from typing import Dict, Any
from aros.agents.base import BaseAgent
from aros.models.account import Account

class ArbitratorAgent(BaseAgent):
    async def run(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        start_time = time.time()
        
        contact_id = task_input.get("contact_id")
        # Locate related account
        account = self.db.query(Account).join(
            Contact, Contact.account_id == Account.id
        ).filter(Contact.id == contact_id).first()

        allow_execution = True
        denial_reason = None
        resolution_tier = "TIER_1_SAFETY_CONSTRAINT"

        # Safety Guardrail: Suppress outreach if account has explicit active churn/health risk
        if account and account.health_score < 40:
            allow_execution = False
            denial_reason = "Outbound outreach paused due to critical health alert: active retention threat detected."
        elif task_input.get("simulated_churn_risk", False):
            allow_execution = False
            denial_reason = "Outbound outreach suppressed due to active customer retention risk signal."

        result = {
            "allow_execution": allow_execution,
            "resolution_tier": resolution_tier,
            "denial_reason": denial_reason,
            "required_human_intervention": not allow_execution,
            "confidence_score": 1.0,
            "reasoning_trace": f"Evaluated safety filters. Account health: {account.health_score if account else 'N/A'}. Verdict: {allow_execution}"
        }

        self.log_diagnostic_trace("arbitration_check", time.time() - start_time, {"allowed": allow_execution})
        return result
from aros.models.contact import Contact  # inline import fix
