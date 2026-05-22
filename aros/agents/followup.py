import time
from typing import Dict, Any
from aros.agents.base import BaseAgent
from aros.models.contact import Contact

class FollowupAgent(BaseAgent):
    async def run(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        start_time = time.time()

        contact_id = task_input.get("contact_id")
        contact = self.db.query(Contact).filter(Contact.id == contact_id).first()

        if not contact:
            raise ValueError(f"Contact {contact_id} not found")

        # Determine follow-up stage and context
        followup_count = task_input.get("followup_count", 1)
        original_subject = task_input.get("original_subject", "Our previous conversation")

        subject = f"Re: {original_subject}"

        if followup_count == 1:
            body = (
                f"Hi {contact.first_name},\n\n"
                f"I wanted to follow up on my previous note regarding CRM sync latency.\n\n"
                f"Is this something that's currently on your radar for this quarter?\n\n"
                f"Best,\n"
                f"AROS Autopilot"
            )
        else:
            body = (
                f"Hi {contact.first_name},\n\n"
                f"Just a quick bump on this. If you're not the right person to speak with about your revenue stack, "
                f"could you point me in the right direction?\n\n"
                f"Best,\n"
                f"AROS Autopilot"
            )

        result = {
            "subject": subject,
            "body": body,
            "followup_count": followup_count,
            "reasoning_trace": f"Generated follow-up #{followup_count} with persistent context. Tone remains professional and low-pressure.",
            "confidence_score": 0.95
        }

        self.log_diagnostic_trace("followup_generation", time.time() - start_time, {"count": followup_count})
        return result
