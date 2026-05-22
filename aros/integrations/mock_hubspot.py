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
    ],
    "notes": []
}

@router.get("/v3/objects/contacts/{contact_id}")
async def get_contact(contact_id: str):
    for contact in MOCK_HUBSPOT_DB["leads"]:
        if contact["id"] == contact_id:
            return contact
    raise HTTPException(status_code=404, detail="Hubspot Contact not found")

@router.post("/v3/objects/notes")
async def create_note(payload: dict):
    """
    Simulates writing an engagement note back to HubSpot.
    Expected payload: { "properties": { "hs_note_body": "...", "hubspot_owner_id": "...", "hs_timestamp": "..." }, "associations": [...] }
    """
    MOCK_HUBSPOT_DB["notes"].append(payload)
    return {"id": "note-123", "status": "created"}

@router.patch("/v3/objects/contacts/{contact_id}")
async def update_contact(contact_id: str, payload: dict):
    """
    Simulates updating a contact property (e.g. status) in HubSpot.
    """
    for contact in MOCK_HUBSPOT_DB["leads"]:
        if contact["id"] == contact_id:
            contact["properties"].update(payload.get("properties", {}))
            return contact
    raise HTTPException(status_code=404, detail="Hubspot Contact not found")
