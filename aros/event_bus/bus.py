import json
import logging
import asyncio
from typing import Dict, List, Callable, Awaitable, Optional
import redis.asyncio as redis
import os
from aros.schemas.events import RevenueEvent

logger = logging.getLogger("aros.event_bus")

class EventBus:
    def __init__(self, redis_url: Optional[str] = None):
        self.redis_url = redis_url or os.getenv("REDIS_URL")
        self._handlers: Dict[str, List[Callable[[RevenueEvent], Awaitable[None]]]] = {}
        self._redis: Optional[redis.Redis] = None
        self._listen_task: Optional[asyncio.Task] = None

    async def _get_redis(self) -> redis.Redis:
        if self._redis is None:
            self._redis = await redis.from_url(self.redis_url, decode_responses=True)
        return self._redis

    def subscribe(self, event_type: str, handler: Callable[[RevenueEvent], Awaitable[None]]):
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)
        logger.info(f"Subscriber registered for event: {event_type} -> {handler.__name__}")

    async def publish(self, event: RevenueEvent):
        event_type = event.header.event_type
        event_json = event.model_dump_json()
        
        if self.redis_url:
            r = await self._get_redis()
            await r.publish(event_type, event_json)
            logger.info(f"Published event {event_type} to Redis")
        else:
            # Fallback to in-memory for dev/test
            handlers = self._handlers.get(event_type, [])
            for handler in handlers:
                asyncio.create_task(self._safe_execute(handler, event))

    async def start_listening(self):
        if not self.redis_url:
            return

        r = await self._get_redis()
        pubsub = r.pubsub()

        # Subscribe to all keys currently in handlers
        if self._handlers:
            await pubsub.subscribe(*self._handlers.keys())

        self._listen_task = asyncio.create_task(self._listen_loop(pubsub))
        logger.info("Event Bus started listening to Redis channels")

    async def _listen_loop(self, pubsub):
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    channel = message["channel"]
                    data = message["data"]
                    event = RevenueEvent.model_validate_json(data)

                    handlers = self._handlers.get(channel, [])
                    for handler in handlers:
                        asyncio.create_task(self._safe_execute(handler, event))
        except Exception as e:
            logger.error(f"Error in Event Bus listen loop: {e}", exc_info=True)

    async def self_publish_sync(self, event: RevenueEvent):
        """Synchronous publishing helper for tests"""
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
