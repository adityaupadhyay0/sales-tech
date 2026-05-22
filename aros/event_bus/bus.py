import asyncio
import logging
from typing import Dict, List, Callable, Awaitable
from aros.schemas.events import RevenueEvent

logger = logging.getLogger("aros.event_bus")

class EventBus:
    def __init__(self):
        # Maps event_type strings to lists of async subscriber handlers
        self._handlers: Dict[str, List[Callable[[RevenueEvent], Awaitable[None]]]] = {}

    def subscribe(self, event_type: str, handler: Callable[[RevenueEvent], Awaitable[None]]):
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)
        logger.info(f"Subscriber registered for event: {event_type} -> {handler.__name__}")

    async def publish(self, event: RevenueEvent):
        event_type = event.header.event_type
        handlers = self._handlers.get(event_type, [])
        logger.info(f"Publishing event {event_type} (ID: {event.header.event_id}) to {len(handlers)} handlers")
        
        for handler in handlers:
            # Execute subscriber handler in background task to avoid blocking the main Event Bus loop
            asyncio.create_task(self._safe_execute(handler, event))

    async def self_publish_sync(self, event: RevenueEvent):
        """Synchronous publishing helper mainly for unit test execution sanity checks"""
        event_type = event.header.event_type
        handlers = self._handlers.get(event_type, [])
        for handler in handlers:
            await handler(event)

    async def _safe_execute(self, handler: Callable[[RevenueEvent], Awaitable[None]], event: RevenueEvent):
        try:
            await handler(event)
        except Exception as e:
            logger.error(f"Error executing event handler {handler.__name__} for event {event.header.event_type}: {e}", exc_info=True)

# Global Event Bus instance
global_bus = EventBus()
