import uuid
import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy import Column, String, JSON, DateTime, Integer, ForeignKey
from aros.database import Base

logger = logging.getLogger("aros.workflow")

class WorkflowState(Base):
    __tablename__ = "workflow_states"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workflow_name = Column(String(100), nullable=False)
    instance_id = Column(String(36), unique=True, nullable=False, index=True)
    status = Column(String(50), default="START")
    current_step_index = Column(Integer, default=0)
    context = Column(JSON, nullable=False)
    execution_history = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class WorkflowInstance:
    def __init__(self, workflow_name: str, payload: Dict[str, Any], instance_id: Optional[str] = None):
        self.instance_id = instance_id or str(uuid.uuid4())
        self.workflow_name = workflow_name
        self.state = "START"
        self.current_step_index = 0
        self.context = payload
        self.execution_history: List[Dict[str, Any]] = []

    @classmethod
    def from_db(cls, state_record: WorkflowState):
        instance = cls(state_record.workflow_name, state_record.context, state_record.instance_id)
        instance.state = state_record.status
        instance.current_step_index = state_record.current_step_index
        instance.execution_history = state_record.execution_history
        return instance

class WorkflowEngine:
    def __init__(self, db_session, event_bus):
        self.db = db_session
        self.event_bus = event_bus

    async def execute_workflow(self, instance: WorkflowInstance, steps: List[Dict[str, Any]]):
        """
        Executes or resumes a sequence of steps.
        """
        instance.state = "RUNNING"
        self._persist_state(instance)

        logger.info(f"Executing workflow {instance.workflow_name} (ID: {instance.instance_id}) at step {instance.current_step_index}")

        while instance.current_step_index < len(steps):
            step = steps[instance.current_step_index]
            step_name = step["name"]
            step_fn = step["fn"]
            approval_required = step.get("manual_approval", False)

            instance.state = f"EXECUTING_{step_name.upper()}"
            self._persist_state(instance)

            logger.info(f"Workflow {instance.instance_id} executing step: {step_name}")

            if approval_required:
                instance.state = "AWAITING_APPROVAL"
                self._persist_state(instance)
                logger.info(f"Workflow {instance.instance_id} paused for manual approval at: {step_name}")
                
                if "task_callback" in instance.context:
                    # In a production system, this might be an event or a direct DB write
                    # For now, we assume the caller handles task creation after calling execute_workflow
                    # or uses a callback.
                    await instance.context["task_callback"](instance, step_name)
                return

            try:
                result = await step_fn(instance.context)
                if result:
                    instance.context.update(result)
                
                instance.execution_history.append({
                    "step": step_name,
                    "status": "SUCCESS",
                    "output": result,
                    "timestamp": datetime.utcnow().isoformat()
                })
                instance.current_step_index += 1
            except Exception as e:
                logger.error(f"Workflow {instance.instance_id} failed at step {step_name}: {e}", exc_info=True)
                instance.execution_history.append({
                    "step": step_name,
                    "status": "FAILED",
                    "error": str(e),
                    "timestamp": datetime.utcnow().isoformat()
                })
                instance.state = "FAILED"
                self._persist_state(instance)
                raise e

        instance.state = "COMPLETED"
        self._persist_state(instance)
        logger.info(f"Workflow {instance.workflow_name} (ID: {instance.instance_id}) completed successfully.")

    def _persist_state(self, instance: WorkflowInstance):
        state_record = self.db.query(WorkflowState).filter(WorkflowState.instance_id == instance.instance_id).first()
        if not state_record:
            state_record = WorkflowState(
                instance_id=instance.instance_id,
                workflow_name=instance.workflow_name
            )
            self.db.add(state_record)

        state_record.status = instance.state
        state_record.current_step_index = instance.current_step_index
        state_record.context = instance.context
        state_record.execution_history = instance.execution_history
        self.db.commit()
