import logging
import uuid
from datetime import datetime

logger = logging.getLogger("aros.integrations.linkedin")

MOCK_LINKEDIN_OUTBOX = []

class MockLinkedInAdapter:
    async def send_message(self, linkedin_url: str, content: str) -> dict:
        msg_record = {
            "id": str(uuid.uuid4()),
            "to": linkedin_url,
            "content": content,
            "status": "SENT",
            "timestamp": datetime.utcnow().isoformat()
        }
        MOCK_LINKEDIN_OUTBOX.append(msg_record)
        logger.info(f"[MOCK LINKEDIN] Message sent to {linkedin_url}")
        return msg_record

class MockSMSAdapter:
    async def send_sms(self, phone: str, content: str) -> dict:
        msg_record = {
            "id": str(uuid.uuid4()),
            "to": phone,
            "content": content,
            "status": "SENT",
            "timestamp": datetime.utcnow().isoformat()
        }
        logger.info(f"[MOCK SMS] Message sent to {phone}")
        return msg_record
