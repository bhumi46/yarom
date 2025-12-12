"""
Daily Planner Module.
Orchestrates daily planning, combining calendar, tasks, and AI insights.
"""
from datetime import datetime
from typing import Optional
from dataclasses import dataclass, field
import pytz

from src.config import TIMEZONE
from src.agents.productivity_agent import ProductivityAgent
from src.services.google_calendar import GoogleCalendarService
from src.services.google_sheets import GoogleSheetsService
from src.utils.reminders import ReminderSystem


@dataclass
class DayPlan:
    """Represents a complete day plan."""
    date: datetime
    events: list[dict] = field(default_factory=list)
    tasks: list[dict] = field(default_factory=list)
    free_slots: list[dict] = field(default_factory=list)
    ai_plan: str = ""
    priorities: list[dict] = field(default_factory=list)
    notes: str = ""


class DailyPlanner:
    """
    Orchestrates daily planning and productivity workflows.
    
    This is a key agentic component that:
    1. Gathers context from multiple sources
    2. Uses AI to create optimized plans
    3. Manages the planning lifecycle
    """
    
    def __init__(self, 
                 calendar_service: Optional[GoogleCalendarService] = None,
                 sheets_service: Optional[GoogleSheetsService] = None,
                 agent: Optional[ProductivityAgent] = None,
                 reminder_system: Optional[ReminderSystem] = None):
        self.calendar = calendar_service
        self.sheets = sheets_service
        self.agent = agent or ProductivityAgent()
        self.reminders = reminder_system or ReminderSystem()
        self.timezone = pytz.timezone(TIMEZONE)
        self.current_plan: Optional[DayPlan] = None
    
    def create_day_plan(self, date: Optional[datetime] = None,
                       tasks: Optional[list[dict]] = None,
                       preferences: Optional[dict] = None) -> DayPlan:
        """
        Create a comprehensive day plan.
        
        This method:
        1. Fetches calendar events
        2. Gathers pending tasks
        3. Finds free time slots
        4. Uses AI to optimize the plan
        5. Sets up reminders
        """
        date = date or datetime.now(self.timezone)
        
        # Initialize the plan
        plan = DayPlan(date=date)
        
        # 1. Get calendar events
        if self.calendar:
            try:
                plan.events = self.calendar.get_todays_events()
            except Exception as e:
                print(f"Error fetching calendar: {e}")
                plan.events = []
        
        # 2. Get tasks (from sheets or provided list)
        if tasks:
            plan.tasks = tasks
        elif self.sheets:
            try:
                entries = self.sheets.get_todays_entries()
                plan.tasks = [{"title": e.get("task", ""), **e} for e in entries]
            except Exception as e:
                print(f"Error fetching tasks: {e}")
                plan.tasks = []
        
        # 3. Find free slots
        if self.calendar:
            try:
                plan.free_slots = self.calendar.get_free_slots(date)
            except Exception as e:
                print(f"Error finding free slots: {e}")
                plan.free_slots = []
        
        # 4. Use AI to create optimized plan
        plan.ai_plan = self.agent.plan_day(
            events=plan.events,
            tasks=plan.tasks,
            preferences=preferences
        )
        
        # 5. Prioritize tasks
        if plan.tasks:
            plan.priorities = self.agent.prioritize_tasks(plan.tasks)
        
        # 6. Set up reminders for events
        if self.reminders and plan.events:
            self.reminders.sync_with_calendar(plan.events)
        
        self.current_plan = plan
        return plan
    
    def get_morning_briefing(self) -> str:
        """
        Generate a morning briefing message.
        
        A friendly summary of the day ahead.
        """
        if not self.current_plan:
            self.create_day_plan()
        
        plan = self.current_plan
        now = datetime.now(self.timezone)
        
        # Build the briefing
        briefing = []
        briefing.append(f"☀️ Good {'morning' if now.hour < 12 else 'afternoon'}!")
        briefing.append(f"📅 Today is {now.strftime('%A, %B %d, %Y')}")
        briefing.append("")
        
        # Events summary
        if plan.events:
            briefing.append(f"📆 You have {len(plan.events)} event(s) today:")
            for event in plan.events[:5]:  # Show first 5
                time_str = event['start_time'].strftime('%H:%M') if hasattr(event['start_time'], 'strftime') else 'All day'
                briefing.append(f"   • {time_str} - {event['title']}")
            if len(plan.events) > 5:
                briefing.append(f"   ... and {len(plan.events) - 5} more")
        else:
            briefing.append("📆 No meetings scheduled today - great for deep work!")
        
        briefing.append("")
        
        # Free time
        if plan.free_slots:
            total_free = sum(s['duration_minutes'] for s in plan.free_slots)
            briefing.append(f"⏰ Free time available: {total_free // 60}h {total_free % 60}m")
            
            # Best focus block
            best_slot = max(plan.free_slots, key=lambda s: s['duration_minutes'])
            briefing.append(f"   Best focus block: {best_slot['start'].strftime('%H:%M')} - {best_slot['end'].strftime('%H:%M')}")
        
        briefing.append("")
        
        # Tasks
        if plan.tasks:
            briefing.append(f"✅ Pending tasks: {len(plan.tasks)}")
            for task in plan.tasks[:3]:
                title = task.get('title', task) if isinstance(task, dict) else task
                briefing.append(f"   • {title}")
        
        return "\n".join(briefing)
    
    def get_end_of_day_summary(self, completed_tasks: list[str] = None,
                               blockers: list[str] = None) -> str:
        """Generate an end-of-day summary."""
        if not self.current_plan:
            self.create_day_plan()
        
        plan = self.current_plan
        completed = completed_tasks or []
        
        # Get pending tasks
        pending = [
            t.get('title', t) if isinstance(t, dict) else t 
            for t in plan.tasks 
            if (t.get('title', t) if isinstance(t, dict) else t) not in completed
        ]
        
        return self.agent.generate_daily_progress(
            completed_tasks=completed,
            pending_tasks=pending,
            meetings=plan.events,
            blockers=blockers
        )
    
    def suggest_next_task(self) -> Optional[dict]:
        """
        Suggest the best task to work on right now.
        
        Considers:
        - Time until next meeting
        - Task priorities
        - Available time slots
        """
        if not self.current_plan:
            self.create_day_plan()
        
        plan = self.current_plan
        
        if not plan.tasks:
            return None
        
        # Get time until next event
        now = datetime.now(self.timezone)
        next_event = None
        for event in plan.events:
            event_time = event['start_time']
            if event_time.tzinfo is None:
                event_time = self.timezone.localize(event_time)
            if event_time > now:
                next_event = event
                break
        
        available_minutes = 60  # Default
        if next_event:
            event_time = next_event['start_time']
            if event_time.tzinfo is None:
                event_time = self.timezone.localize(event_time)
            available_minutes = int((event_time - now).total_seconds() / 60)
        
        # Use priorities if available
        if plan.priorities:
            # Find highest priority task that fits in available time
            for p in sorted(plan.priorities, key=lambda x: x.get('priority', 3), reverse=True):
                return {
                    "task": p.get('task', p),
                    "priority": p.get('priority', 3),
                    "reason": p.get('reason', 'Highest priority'),
                    "available_minutes": available_minutes
                }
        
        # Fallback to first task
        first_task = plan.tasks[0]
        return {
            "task": first_task.get('title', first_task) if isinstance(first_task, dict) else first_task,
            "priority": 3,
            "reason": "Next in queue",
            "available_minutes": available_minutes
        }
    
    def add_task(self, title: str, due_time: Optional[datetime] = None,
                priority: int = 3, notes: str = "") -> dict:
        """Add a new task to the day plan."""
        task = {
            "title": title,
            "due_time": due_time,
            "priority": priority,
            "notes": notes,
            "created_at": datetime.now(self.timezone),
            "completed": False
        }
        
        if self.current_plan:
            self.current_plan.tasks.append(task)
        
        # Set up reminder if due time is provided
        if due_time and self.reminders:
            self.reminders.add_task_reminder(title, due_time, message=notes)
        
        return task
    
    def complete_task(self, title: str) -> bool:
        """Mark a task as complete."""
        if not self.current_plan:
            return False
        
        for task in self.current_plan.tasks:
            task_title = task.get('title', task) if isinstance(task, dict) else task
            if task_title == title:
                if isinstance(task, dict):
                    task['completed'] = True
                    task['completed_at'] = datetime.now(self.timezone)
                return True
        
        return False
    
    def refresh_plan(self) -> DayPlan:
        """Refresh the current day plan with latest data."""
        return self.create_day_plan()
