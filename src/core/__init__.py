"""
Core package initialization.
Contains optimized algorithms, caching, event-driven architecture, and compute detection.
"""
from src.core.cache import (
    LRUCache, 
    DiskCache, 
    cached, 
    get_cache_stats, 
    clear_all_caches
)
from src.core.events import (
    EventBus, 
    Event, 
    EventType, 
    event_bus, 
    on_event
)
from src.core.workflow import (
    WorkflowEngine, 
    Workflow, 
    WorkflowNode, 
    TriggerType,
    workflow_engine,
    create_morning_workflow,
    create_meeting_end_workflow
)
from src.core.scheduler import (
    TaskScheduler,
    ScheduledTask,
    TimeSlot,
    Priority,
    EisenhowerMatrix,
    PomodoroScheduler
)
from src.core.compute import (
    ComputeDevice,
    get_compute_device,
    get_torch_device,
    LLMBackend,
    get_llm_backend,
    get_optimal_config,
    print_device_info
)

__all__ = [
    # Cache
    "LRUCache", "DiskCache", "cached", "get_cache_stats", "clear_all_caches",
    # Events
    "EventBus", "Event", "EventType", "event_bus", "on_event",
    # Workflow
    "WorkflowEngine", "Workflow", "WorkflowNode", "TriggerType", 
    "workflow_engine", "create_morning_workflow", "create_meeting_end_workflow",
    # Scheduler
    "TaskScheduler", "ScheduledTask", "TimeSlot", "Priority",
    "EisenhowerMatrix", "PomodoroScheduler",
    # Compute
    "ComputeDevice", "get_compute_device", "get_torch_device",
    "LLMBackend", "get_llm_backend", "get_optimal_config", "print_device_info"
]
