"""
Lightweight Workflow Engine.
Similar to n8n but in-process, designed for minimal resource usage.

This implements a DAG (Directed Acyclic Graph) based workflow system
that can chain operations efficiently.
"""
import threading
import time
from typing import Callable, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import json
from pathlib import Path

from src.core.events import event_bus, EventType, Event


class NodeStatus(Enum):
    """Workflow node execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class TriggerType(Enum):
    """Types of workflow triggers."""
    MANUAL = "manual"           # Triggered by user
    SCHEDULE = "schedule"       # Cron-like schedule
    EVENT = "event"             # Triggered by event
    WEBHOOK = "webhook"         # HTTP trigger (for future)
    INTERVAL = "interval"       # Run every N seconds


@dataclass
class WorkflowNode:
    """
    A single node in a workflow.
    Represents one step/action in the workflow.
    """
    id: str
    name: str
    action: Callable[[dict], dict]  # Takes input, returns output
    dependencies: list[str] = field(default_factory=list)
    retry_count: int = 0
    retry_delay: int = 1  # seconds
    timeout: int = 30  # seconds
    skip_on_failure: bool = False
    
    # Runtime state
    status: NodeStatus = NodeStatus.PENDING
    output: dict = field(default_factory=dict)
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@dataclass
class Workflow:
    """
    A complete workflow definition.
    Workflows are DAGs of nodes that execute in dependency order.
    """
    id: str
    name: str
    nodes: list[WorkflowNode] = field(default_factory=list)
    trigger: TriggerType = TriggerType.MANUAL
    trigger_config: dict = field(default_factory=dict)
    enabled: bool = True
    
    # Runtime
    last_run: Optional[datetime] = None
    run_count: int = 0


class WorkflowEngine:
    """
    Lightweight workflow execution engine.
    
    Features:
    - DAG-based execution with dependency resolution
    - Multiple trigger types (schedule, event, manual)
    - Retry logic with exponential backoff
    - Minimal memory footprint
    - Event integration
    
    This is similar to n8n's workflow engine but optimized for
    single-process, low-resource environments.
    """
    
    def __init__(self):
        self.workflows: dict[str, Workflow] = {}
        self._scheduler_running = False
        self._scheduler_thread: Optional[threading.Thread] = None
        self._interval_trackers: dict[str, float] = {}
    
    def register_workflow(self, workflow: Workflow) -> None:
        """Register a workflow with the engine."""
        self.workflows[workflow.id] = workflow
        
        # Set up event triggers
        if workflow.trigger == TriggerType.EVENT:
            event_type = workflow.trigger_config.get("event_type")
            if event_type:
                event_bus.subscribe(
                    EventType(event_type),
                    lambda e, wf=workflow: self.run_workflow(wf.id, e.data)
                )
    
    def run_workflow(self, workflow_id: str, 
                     initial_data: dict = None) -> dict:
        """
        Execute a workflow.
        
        Args:
            workflow_id: ID of the workflow to run
            initial_data: Initial data to pass to first nodes
            
        Returns:
            Dict with workflow results and status
        """
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            return {"error": f"Workflow {workflow_id} not found"}
        
        if not workflow.enabled:
            return {"error": "Workflow is disabled"}
        
        # Reset node states
        for node in workflow.nodes:
            node.status = NodeStatus.PENDING
            node.output = {}
            node.error = None
        
        # Build execution order using topological sort
        execution_order = self._topological_sort(workflow.nodes)
        
        # Execute nodes in order
        context = {"input": initial_data or {}, "outputs": {}}
        
        for node in execution_order:
            result = self._execute_node(node, context)
            context["outputs"][node.id] = result
            
            if node.status == NodeStatus.FAILED and not node.skip_on_failure:
                break
        
        # Update workflow stats
        workflow.last_run = datetime.now()
        workflow.run_count += 1
        
        # Emit completion event
        event_bus.emit(
            EventType.AGENT_PLAN_GENERATED,
            {"workflow_id": workflow_id, "outputs": context["outputs"]}
        )
        
        return {
            "workflow_id": workflow_id,
            "status": "completed" if all(
                n.status in [NodeStatus.COMPLETED, NodeStatus.SKIPPED] 
                for n in workflow.nodes
            ) else "failed",
            "outputs": context["outputs"]
        }
    
    def _execute_node(self, node: WorkflowNode, context: dict) -> dict:
        """Execute a single workflow node with retry logic."""
        node.status = NodeStatus.RUNNING
        node.started_at = datetime.now()
        
        # Check if dependencies are satisfied
        for dep_id in node.dependencies:
            dep_output = context["outputs"].get(dep_id, {})
            if not dep_output or dep_output.get("status") == "failed":
                if node.skip_on_failure:
                    node.status = NodeStatus.SKIPPED
                    return {"status": "skipped", "reason": f"Dependency {dep_id} failed"}
                else:
                    node.status = NodeStatus.FAILED
                    node.error = f"Dependency {dep_id} not satisfied"
                    return {"status": "failed", "error": node.error}
        
        # Prepare input from dependencies
        node_input = {
            **context["input"],
            "dependencies": {
                dep_id: context["outputs"].get(dep_id, {})
                for dep_id in node.dependencies
            }
        }
        
        # Execute with retry logic
        attempts = 0
        max_attempts = node.retry_count + 1
        last_error = None
        
        while attempts < max_attempts:
            try:
                result = node.action(node_input)
                node.output = result
                node.status = NodeStatus.COMPLETED
                node.completed_at = datetime.now()
                return {"status": "completed", **result}
            
            except Exception as e:
                last_error = str(e)
                attempts += 1
                
                if attempts < max_attempts:
                    # Exponential backoff
                    delay = node.retry_delay * (2 ** (attempts - 1))
                    time.sleep(min(delay, 30))  # Cap at 30 seconds
        
        # All retries exhausted
        node.status = NodeStatus.FAILED
        node.error = last_error
        node.completed_at = datetime.now()
        return {"status": "failed", "error": last_error}
    
    def _topological_sort(self, nodes: list[WorkflowNode]) -> list[WorkflowNode]:
        """
        Sort nodes by dependencies using Kahn's algorithm.
        Ensures nodes are executed after their dependencies.
        """
        # Build adjacency list and in-degree count
        node_map = {n.id: n for n in nodes}
        in_degree = {n.id: 0 for n in nodes}
        
        for node in nodes:
            for dep in node.dependencies:
                if dep in in_degree:
                    in_degree[node.id] += 1
        
        # Start with nodes that have no dependencies
        queue = [n for n in nodes if in_degree[n.id] == 0]
        result = []
        
        while queue:
            node = queue.pop(0)
            result.append(node)
            
            # Reduce in-degree for dependent nodes
            for other in nodes:
                if node.id in other.dependencies:
                    in_degree[other.id] -= 1
                    if in_degree[other.id] == 0:
                        queue.append(other)
        
        return result
    
    def start_scheduler(self) -> None:
        """Start the background scheduler for interval/schedule triggers."""
        if self._scheduler_running:
            return
        
        self._scheduler_running = True
        self._scheduler_thread = threading.Thread(
            target=self._scheduler_loop, 
            daemon=True
        )
        self._scheduler_thread.start()
    
    def stop_scheduler(self) -> None:
        """Stop the background scheduler."""
        self._scheduler_running = False
        if self._scheduler_thread:
            self._scheduler_thread.join(timeout=2)
    
    def _scheduler_loop(self) -> None:
        """Background loop for scheduled workflows."""
        while self._scheduler_running:
            now = time.time()
            
            for workflow in self.workflows.values():
                if not workflow.enabled:
                    continue
                
                if workflow.trigger == TriggerType.INTERVAL:
                    interval = workflow.trigger_config.get("seconds", 60)
                    last_run = self._interval_trackers.get(workflow.id, 0)
                    
                    if now - last_run >= interval:
                        self._interval_trackers[workflow.id] = now
                        # Run in separate thread to not block scheduler
                        threading.Thread(
                            target=self.run_workflow,
                            args=(workflow.id,),
                            daemon=True
                        ).start()
            
            time.sleep(1)  # Check every second
    
    def stats(self) -> dict:
        """Get workflow engine statistics."""
        return {
            "total_workflows": len(self.workflows),
            "enabled_workflows": sum(1 for w in self.workflows.values() if w.enabled),
            "total_runs": sum(w.run_count for w in self.workflows.values()),
            "scheduler_running": self._scheduler_running
        }


# Global workflow engine instance
workflow_engine = WorkflowEngine()


# ============================================
# Pre-built Workflow Templates
# ============================================

def create_morning_workflow(
    get_calendar: Callable,
    get_tasks: Callable,
    generate_plan: Callable,
    send_notification: Callable
) -> Workflow:
    """
    Create the morning briefing workflow.
    
    Flow:
    1. Fetch calendar events
    2. Fetch pending tasks
    3. Generate AI plan (depends on 1, 2)
    4. Send notification (depends on 3)
    """
    return Workflow(
        id="morning_briefing",
        name="Morning Briefing",
        trigger=TriggerType.SCHEDULE,
        trigger_config={"cron": "0 8 * * *"},  # 8 AM daily
        nodes=[
            WorkflowNode(
                id="fetch_calendar",
                name="Fetch Calendar Events",
                action=lambda ctx: {"events": get_calendar()},
                retry_count=2
            ),
            WorkflowNode(
                id="fetch_tasks",
                name="Fetch Pending Tasks",
                action=lambda ctx: {"tasks": get_tasks()},
                retry_count=2
            ),
            WorkflowNode(
                id="generate_plan",
                name="Generate AI Day Plan",
                action=lambda ctx: {
                    "plan": generate_plan(
                        ctx["dependencies"]["fetch_calendar"].get("events", []),
                        ctx["dependencies"]["fetch_tasks"].get("tasks", [])
                    )
                },
                dependencies=["fetch_calendar", "fetch_tasks"],
                timeout=60
            ),
            WorkflowNode(
                id="notify",
                name="Send Notification",
                action=lambda ctx: {
                    "sent": send_notification(
                        ctx["dependencies"]["generate_plan"].get("plan", "")
                    )
                },
                dependencies=["generate_plan"],
                skip_on_failure=True
            )
        ]
    )


def create_meeting_end_workflow(
    get_event: Callable,
    generate_summary: Callable,
    save_summary: Callable,
    create_followup: Callable
) -> Workflow:
    """
    Workflow triggered when a meeting ends.
    
    Flow:
    1. Get meeting details
    2. Generate AI summary
    3. Save to sheets (parallel with 4)
    4. Create follow-up reminder
    """
    return Workflow(
        id="meeting_end",
        name="Post-Meeting Processing",
        trigger=TriggerType.EVENT,
        trigger_config={"event_type": "calendar.event.ended"},
        nodes=[
            WorkflowNode(
                id="get_meeting",
                name="Get Meeting Details",
                action=lambda ctx: {"event": get_event(ctx["input"].get("event_id"))}
            ),
            WorkflowNode(
                id="generate_summary",
                name="Generate Summary",
                action=lambda ctx: {
                    "summary": generate_summary(
                        ctx["dependencies"]["get_meeting"].get("event", {})
                    )
                },
                dependencies=["get_meeting"],
                timeout=60
            ),
            WorkflowNode(
                id="save_summary",
                name="Save to Sheets",
                action=lambda ctx: {
                    "saved": save_summary(
                        ctx["dependencies"]["generate_summary"].get("summary", {})
                    )
                },
                dependencies=["generate_summary"],
                skip_on_failure=True
            ),
            WorkflowNode(
                id="create_followup",
                name="Create Follow-up",
                action=lambda ctx: {
                    "reminder": create_followup(
                        ctx["dependencies"]["generate_summary"].get("summary", {})
                    )
                },
                dependencies=["generate_summary"],
                skip_on_failure=True
            )
        ]
    )
