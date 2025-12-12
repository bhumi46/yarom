"""
Event-Driven Architecture.
Lightweight pub/sub system for decoupled, resource-efficient communication.
Similar to n8n's event triggers but built-in.
"""
import threading
import queue
from typing import Callable, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import time


class EventType(Enum):
    """Supported event types in the system."""
    # Calendar events
    CALENDAR_SYNC = "calendar.sync"
    CALENDAR_EVENT_STARTING = "calendar.event.starting"
    CALENDAR_EVENT_ENDED = "calendar.event.ended"
    
    # Task events
    TASK_CREATED = "task.created"
    TASK_COMPLETED = "task.completed"
    TASK_DUE_SOON = "task.due_soon"
    
    # Reminder events
    REMINDER_TRIGGERED = "reminder.triggered"
    REMINDER_CREATED = "reminder.created"
    
    # Timesheet events
    TIMESHEET_ENTRY_ADDED = "timesheet.entry.added"
    TIMESHEET_DAILY_SUMMARY = "timesheet.daily_summary"
    
    # Agent events
    AGENT_PLAN_GENERATED = "agent.plan.generated"
    AGENT_SUMMARY_GENERATED = "agent.summary.generated"
    
    # System events
    SYSTEM_STARTUP = "system.startup"
    SYSTEM_SHUTDOWN = "system.shutdown"
    SYSTEM_ERROR = "system.error"


@dataclass
class Event:
    """Represents a system event."""
    type: EventType
    data: dict = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    source: str = "system"
    priority: int = 5  # 1 = highest, 10 = lowest


class EventBus:
    """
    Lightweight event bus for pub/sub messaging.
    
    Features:
    - Async event processing with worker thread
    - Priority queue for event ordering
    - Subscriber filtering by event type
    - Low memory footprint
    
    This is similar to n8n's trigger system but in-process.
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        """Singleton pattern for global event bus."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._subscribers: dict[EventType, list[Callable]] = {}
        self._event_queue: queue.PriorityQueue = queue.PriorityQueue()
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None
        self._event_count = 0
        self._initialized = True
    
    def subscribe(self, event_type: EventType, handler: Callable[[Event], None]) -> None:
        """
        Subscribe to an event type.
        
        Args:
            event_type: The type of event to listen for
            handler: Callback function that receives the Event
        """
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        
        if handler not in self._subscribers[event_type]:
            self._subscribers[event_type].append(handler)
    
    def unsubscribe(self, event_type: EventType, handler: Callable) -> bool:
        """Unsubscribe a handler from an event type."""
        if event_type in self._subscribers:
            try:
                self._subscribers[event_type].remove(handler)
                return True
            except ValueError:
                pass
        return False
    
    def publish(self, event: Event) -> None:
        """
        Publish an event to the bus.
        Events are processed asynchronously by priority.
        """
        # Use negative priority so lower numbers = higher priority in PriorityQueue
        self._event_queue.put((event.priority, self._event_count, event))
        self._event_count += 1
    
    def emit(self, event_type: EventType, data: dict = None, 
             source: str = "system", priority: int = 5) -> None:
        """Convenience method to create and publish an event."""
        event = Event(
            type=event_type,
            data=data or {},
            source=source,
            priority=priority
        )
        self.publish(event)
    
    def _process_event(self, event: Event) -> None:
        """Process a single event by calling all subscribers."""
        handlers = self._subscribers.get(event.type, [])
        
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                # Emit error event but don't recurse infinitely
                if event.type != EventType.SYSTEM_ERROR:
                    self.emit(
                        EventType.SYSTEM_ERROR,
                        {"error": str(e), "original_event": event.type.value},
                        priority=1
                    )
    
    def _worker(self) -> None:
        """Background worker that processes events."""
        while self._running:
            try:
                # Wait for event with timeout to allow shutdown
                priority, count, event = self._event_queue.get(timeout=0.5)
                self._process_event(event)
                self._event_queue.task_done()
            except queue.Empty:
                continue
            except Exception:
                continue
    
    def start(self) -> None:
        """Start the event processing worker."""
        if self._running:
            return
        
        self._running = True
        self._worker_thread = threading.Thread(target=self._worker, daemon=True)
        self._worker_thread.start()
    
    def stop(self) -> None:
        """Stop the event processing worker."""
        self._running = False
        if self._worker_thread:
            self._worker_thread.join(timeout=2)
    
    def process_sync(self) -> None:
        """Process all pending events synchronously (for testing)."""
        while not self._event_queue.empty():
            try:
                priority, count, event = self._event_queue.get_nowait()
                self._process_event(event)
            except queue.Empty:
                break
    
    def stats(self) -> dict:
        """Get event bus statistics."""
        return {
            "subscribers": {
                et.value: len(handlers) 
                for et, handlers in self._subscribers.items()
            },
            "pending_events": self._event_queue.qsize(),
            "total_events_published": self._event_count,
            "running": self._running
        }


# Global event bus instance
event_bus = EventBus()


def on_event(event_type: EventType):
    """
    Decorator to register a function as an event handler.
    
    Usage:
        @on_event(EventType.CALENDAR_SYNC)
        def handle_calendar_sync(event: Event):
            print(f"Calendar synced: {event.data}")
    """
    def decorator(func: Callable):
        event_bus.subscribe(event_type, func)
        return func
    return decorator
