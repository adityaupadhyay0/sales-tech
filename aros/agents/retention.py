import time
from typing import Dict, Any
from aros.agents.base import BaseAgent
from aros.models.account import Account

class RetentionAgent(BaseAgent):
    async def run(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        start_time = time.time()

        account_id = task_input.get("account_id")
        account = self.db.query(Account).filter(Account.id == account_id).first()

        if not account:
            raise ValueError(f"Account {account_id} not found")

        # Detect churn signals
        health_score = account.health_score
        usage_profile = account.product_usage_profile or {}

        risk_level = "LOW"
        if health_score < 40:
            risk_level = "HIGH"
        elif health_score < 70:
            risk_level = "MEDIUM"

        result = {
            "risk_level": risk_level,
            "health_score": health_score,
            "detected_signals": ["low_usage"] if health_score < 50 else [],
            "reasoning_trace": f"Evaluated account health. Score: {health_score} -> Risk: {risk_level}.",
            "confidence_score": 0.92
        }

        self.log_diagnostic_trace("retention_check", time.time() - start_time, {"risk": risk_level})
        return result

class ExpansionAgent(BaseAgent):
    async def run(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        start_time = time.time()

        account_id = task_input.get("account_id")
        account = self.db.query(Account).filter(Account.id == account_id).first()

        if not account:
            raise ValueError(f"Account {account_id} not found")

        # Detect upsell opportunities
        arr = float(account.annual_recurring_revenue)
        usage = account.product_usage_profile or {}

        expansion_potential = "LOW"
        if arr > 1000000 and "Salesforce" in usage.get("tech_stack", []):
            expansion_potential = "HIGH"

        result = {
            "expansion_potential": expansion_potential,
            "target_product": "AROS Enterprise" if expansion_potential == "HIGH" else None,
            "reasoning_trace": f"Evaluated expansion potential based on ARR ({arr}) and tech stack.",
            "confidence_score": 0.88
        }

        self.log_diagnostic_trace("expansion_check", time.time() - start_time, {"potential": expansion_potential})
        return result
