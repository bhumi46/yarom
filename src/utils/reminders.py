"""
Task Reminder System.
Handles scheduling and delivering reminders for tasks and meetings.
"""
import threading
import time
from datetime import datetime, timedelta
from typing import Callable, Optional
from dataclasses import dataclass, field
import schedule
import pytz

from src.config import TIMEZONE, TASK_REMINDER_BEFORE, MEETING_REMINDER_BEFORE


@dataclass
class Reminder:
    """Represents a reminder."""
    id: str
    title: str
    reminder_time: datetime
    event_time: datetime
    reminder_type: str  # "meeting", "task", "custom"
    message: str = ""
    notified: bool = False
    metadata: dict = field(default_factory=dict)


class ReminderSystem:
    """
    Manages reminders for tasks and meetings.
    
    This is an agentic component that:
    1. Monitors upcoming events
    2. Triggers timely reminders
    3. Can be extended with different notification channels
    """
    
    def __init__(self, notification_callback: Optional[Callable] = None):
        self.reminders: dict[str, Reminder] = {}
        self.timezone = pytz.timezone(TIMEZONE)
        self.notification_callback = notification_callback or self._default_notification
        self._running = False
        self._thread: Optional[threading.Thread] = None
    
    def _default_notification(self, reminder: Reminder):
        """Default notification handler - prints to console."""
        icon = "📅" if reminder.reminder_type == "meeting" else "✅"
        print(f"\n{icon} REMINDER: {reminder.title}")
        print(f"   ⏰ In {self._time_until(reminder.event_time)}")
        if reminder.message:
            print(f"   📝 {reminder.message}")
        print()
    
    def _time_until(self, event_time: datetime) -> str:
        """Calculate human-readable time until event."""
        now = datetime.now(self.timezone)
        if event_time.tzinfo is None:
            event_time = self.timezone.localize(event_time)
        
        diff = event_time - now
        minutes = int(diff.total_seconds() / 60)
        
        if minutes < 1:
            return "now!"
        elif minutes < 60:
            return f"{minutes} minutes"
        else:
            hours = minutes // 60
            mins = minutes % 60
            return f"{hours}h {mins}m"
    
    def add_meeting_reminder(self, event: dict, 
                            minutes_before: Optional[int] = None) -> str:
        """Add a reminder for a calendar event/meeting."""
        minutes_before = minutes_before or MEETING_REMINDER_BEFORE
        
        event_time = event.get("start_time")
        if event_time.tzinfo is None:
            event_time = self.timezone.localize(event_time)
        
        reminder_time = event_time - timedelta(minutes=minutes_before)
        
        reminder_id = f"meeting_{event.get('id', datetime.now().timestamp())}"
        
        self.reminders[reminder_id] = Reminder(
            id=reminder_id,
            title=event.get("title", "Meeting"),
            reminder_time=reminder_time,
            event_time=event_time,
            reminder_type="meeting",
            message=f"Meeting at {event.get('location', 'No location')}",
            metadata=event
        )
        
        return reminder_id
    
    def add_task_reminder(self, task_title: str, due_time: datetime,
                         minutes_before: Optional[int] = None,
                         message: str = "") -> str:
        """Add a reminder for a task."""
        minutes_before = minutes_before or TASK_REMINDER_BEFORE
        
        if due_time.tzinfo is None:
            due_time = self.timezone.localize(due_time)
        
        reminder_time = due_time - timedelta(minutes=minutes_before)
        
        reminder_id = f"task_{datetime.now().timestamp()}"
        
        self.reminders[reminder_id] = Reminder(
            id=reminder_id,
            title=task_title,
            reminder_time=reminder_time,
            event_time=due_time,
            reminder_type="task",
            message=message
        )
        
        return reminder_id
    
    def add_custom_reminder(self, title: str, reminder_time: datetime,
                           message: str = "") -> str:
        """Add a custom reminder."""
        if reminder_time.tzinfo is None:
            reminder_time = self.timezone.localize(reminder_time)
        
        reminder_id = f"custom_{datetime.now().timestamp()}"
        
        self.reminders[reminder_id] = Reminder(
            id=reminder_id,
            title=title,
            reminder_time=reminder_time,
            event_time=reminder_time,
            reminder_type="custom",
            message=message
        )
        
        return reminder_id
    
    def remove_reminder(self, reminder_id: str) -> bool:
        """Remove a reminder by ID."""
        if reminder_id in self.reminders:
            del self.reminders[reminder_id]
            return True
        return False
    
    def get_upcoming_reminders(self, hours: int = 24) -> list[Reminder]:
        """Get all reminders within the next N hours."""
        now = datetime.now(self.timezone)
        cutoff = now + timedelta(hours=hours)
        
        upcoming = []
        for reminder in self.reminders.values():
            if not reminder.notified and reminder.reminder_time <= cutoff:
                upcoming.append(reminder)
        
        return sorted(upcoming, key=lambda r: r.reminder_time)
    
    def check_and_notify(self):
        """Check for due reminders and send notifications."""
        now = datetime.now(self.timezone)
        
        for reminder in self.reminders.values():
            if not reminder.notified:
                reminder_time = reminder.reminder_time
                if reminder_time.tzinfo is None:
                    reminder_time = self.timezone.localize(reminder_time)
                
                if reminder_time <= now:
                    self.notification_callback(reminder)
                    reminder.notified = True
    
    def sync_with_calendar(self, events: list[dict]):
        """Sync reminders with calendar events."""
        # Track existing meeting reminder IDs
        existing_meeting_ids = {
            rid for rid in self.reminders.keys() 
            if rid.startswith("meeting_")
        }
        
        for event in events:
            event_id = event.get("id")
            reminder_id = f"meeting_{event_id}"
            
            if reminder_id not in self.reminders:
                self.add_meeting_reminder(event)
            
            existing_meeting_ids.discard(reminder_id)
        
        # Remove reminders for events that no longer exist
        for old_id in existing_meeting_ids:
            self.remove_reminder(old_id)
    
    def start_background_monitor(self, check_interval: int = 60):
        """Start a background thread to monitor reminders."""
        if self._running:
            return
        
        self._running = True
        
        def run():
            while self._running:
                self.check_and_notify()
                time.sleep(check_interval)
        
        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
    
    def stop_background_monitor(self):
        """Stop the background monitor."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
    
    def clear_all(self):
        """Clear all reminders."""
        self.reminders.clear()
    
    def get_stats(self) -> dict:
        """Get reminder statistics."""
        total = len(self.reminders)
        notified = sum(1 for r in self.reminders.values() if r.notified)
        by_type = {}
        
        for r in self.reminders.values():
            by_type[r.reminder_type] = by_type.get(r.reminder_type, 0) + 1
        
        return {
            "total": total,
            "pending": total - notified,
            "notified": notified,
            "by_type": by_type
        }
