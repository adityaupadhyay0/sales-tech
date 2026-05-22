import uuid
import logging
from typing import Dict, Any, List, Callable, Awaitable

logger = logging.getLogger("aros.workflow")

class WorkflowInstance:
    def __init__(self, workflow_name: str, payload: Dict[str, Any]):
        self.instance_id = str(uuid.uuid4())
        self.workflow_name = workflow_name
        self.state = "START"
        self.context = payload
        self.execution_history: List[Dict[str, Any]] = []

class WorkflowEngine:
    def __init__(self, db_session, event_bus):
        self.db = db_session
        self.event_bus = event_bus

    async def execute_workflow(self, instance: WorkflowInstance, steps: List[Dict[str, Any]]):
        """
        Executes a sequence of steps.
        Each step in steps should have:
        - "name": str
        - "fn": callable(context) -> dict (updates context)
        - "manual_approval": bool (if True, workflow pauses here and outputs task to AWAITING_APPROVAL)
        """
        instance.state = "RUNNING"
        logger.info(f"Starting workflow {instance.workflow_name} (ID: {instance.instance_id})")

        for step in steps:
            step_name = step["name"]
            step_fn = step["fn"]
            approval_required = step.get("manual_approval", False)

            instance.state = f"EXECUTING_{step_name.upper()}"
            logger.info(f"Workflow {instance.instance_id} executing step: {step_name}")

            if approval_required:
                # Set workflow state to pause and emit task for manual review
                instance.state = "AWAITING_APPROVAL"
                logger.info(f"Workflow {instance.instance_id} paused at checkpoint: {step_name}")
                
                # Update task db state using callback or manual mapping
                if "task_callback" in instance.context:
                    await instance.context["task_callback"](instance, step_name)
                return

            try:
                # Run the actual step function (e.g., execute an agent)
                result = await step_fn(instance.context)
                if result:
                    instance.context.update(result)
                
                instance.execution_history.append({
                    "step": step_name,
                    "status": "SUCCESS",
                    "output": result
                })
            except Exception as e:
                logger.error(f"Workflow {instance.instance_id} failed at step {step_name}: {e}", exc_info=True)
                instance.execution_history.append({
                    "step": step_name,
                    "status": "FAILED",
                    "error": str(e)
                })
                instance.state = "FAILED"
                raise e

        instance.state = "COMPLETED"
        logger.info(f"Workflow {instance.workflow_name} (ID: {instance.instance_id}) completed successfully.")
