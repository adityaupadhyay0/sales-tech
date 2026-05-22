import uuid
import logging
from datetime import datetime

logger = logging.getLogger("aros.integrations.gmail")

MOCK_SMTP_OUTBOX = []

class MockGmailAdapter:
    def __init__(self):
        pass

    async def send_draft_email(self, to_email: str, subject: str, html_content: str) -> dict:
        email_record = {
            "message_id": f"msg-{uuid.uuid4()}",
            "recipient": to_email,
            "subject": subject,
            "body": html_content,
            "status": "SENT",
            "timestamp": datetime.utcnow().isoformat()
        }
        MOCK_SMTP_OUTBOX.append(email_record)
        logger.info(f"[MOCK SMTP] Email dispatched successfully to {to_email} with subject: {subject}")
        return email_record

    def clear_outbox(self):
        MOCK_SMTP_OUTBOX.clear()

    def get_outbox(self):
        return MOCK_SMTP_OUTBOX
