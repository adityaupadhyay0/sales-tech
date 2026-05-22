import time
from typing import Dict, Any
from aros.agents.base import BaseAgent
from aros.models.account import Account
from aros.models.agent_task import AgentTask

class TrustAgent(BaseAgent):
    """
    Implements the 'Trust Unlock' system.
    Evaluates human approval history to determine if an agent can move to full autonomy.
    """
    async def run(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        start_time = time.time()

        agent_type = task_input.get("agent_type")

        # Query recent task history
        recent_tasks = self.db.query(AgentTask).filter(
            AgentTask.agent_type == agent_type,
            AgentTask.status.in_(["COMPLETED", "FAILED"])
        ).order_by(AgentTask.completed_at.desc()).limit(10).all()

        approval_rate = 0.0
        if recent_tasks:
            approvals = [t for t in recent_tasks if t.status == "COMPLETED" and not t.output_data.get("human_corrected")]
            approval_rate = len(approvals) / len(recent_tasks)

        autonomous_allowed = approval_rate >= 0.9 and len(recent_tasks) >= 5

        result = {
            "agent_type": agent_type,
            "approval_rate": approval_rate,
            "sample_size": len(recent_tasks),
            "autonomous_allowed": autonomous_allowed,
            "reasoning_trace": f"Evaluated trust for {agent_type}. Rate: {approval_rate:.2f} over {len(recent_tasks)} tasks."
        }

        self.log_diagnostic_trace("trust_evaluation", time.time() - start_time, {"allowed": autonomous_allowed})
        return result
