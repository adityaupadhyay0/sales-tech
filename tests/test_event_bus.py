import pytest
import asyncio
from aros.schemas.events import RevenueEvent, EventHeader
from aros.event_bus.bus import EventBus

@pytest.mark.asyncio
async def test_event_bus_pub_sub():
    bus = EventBus()
    received_payloads = []

    async def mock_handler(event: RevenueEvent):
        received_payloads.append(event.payload)

    # Subscribe to event type
    bus.subscribe("test.event.sync", mock_handler)

    # Construct and publish event
    event = RevenueEvent(
        header=EventHeader(
            event_type="test.event.sync",
            source="test.suite"
        ),
        payload={"message": "hello world"}
    )
    
    # Use sync helper to run inline for deterministic testing
    await bus.self_publish_sync(event)

    assert len(received_payloads) == 1
    assert received_payloads[0]["message"] == "hello world"
