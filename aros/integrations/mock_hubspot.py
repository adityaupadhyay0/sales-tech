from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/hubspot", tags=["hubspot"])

MOCK_HUBSPOT_DB = {
    "leads": [
        {
            "id": "hs-contact-9081",
            "properties": {
                "firstname": "Sarah",
                "lastname": "Connor",
                "email": "sarah@cyberdyne.io",
                "company": "Cyberdyne Systems",
                "website": "cyberdyne.io",
                "jobtitle": "VP of Infrastructure"
            }
        }
    ]
}

@router.get("/v3/objects/contacts/{contact_id}")
async def get_contact(contact_id: str):
    for contact in MOCK_HUBSPOT_DB["leads"]:
        if contact["id"] == contact_id:
            return contact
    raise HTTPException(status_code=404, detail="Hubspot Contact not found")
