import time
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any

logger = logging.getLogger("aros.agents")

class BaseAgent(ABC):
    def __init__(self, name: str, db_session):
        self.name = name
        self.db = db_session

    @abstractmethod
    async def run(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes core agent reasoning.
        Returns a dictionary representing structured output.
        """
        pass

    def log_diagnostic_trace(self, step_name: str, duration: float, metadata: Dict[str, Any]):
        logger.info(f"Agent {self.name} finished step '{step_name}' in {duration:.3f}s. Metrics: {metadata}")
