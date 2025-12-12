"""
AI Agent Core Module.
The brain of the productivity agent - handles AI-powered decision making,
task prioritization, and natural language processing.
"""
from datetime import datetime
from typing import Optional
from openai import OpenAI
import pytz

from src.config import OPENAI_API_KEY, TIMEZONE


class ProductivityAgent:
    """
    Core AI Agent that orchestrates all productivity tasks.
    
    This is the central "agentic" component that:
    1. Understands user intent
    2. Plans and prioritizes tasks
    3. Summarizes information
    4. Makes intelligent decisions
    """
    
    def __init__(self):
        self.client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
        self.timezone = pytz.timezone(TIMEZONE)
        self.context = {
            "calendar_events": [],
            "timesheet_entries": [],
            "pending_tasks": [],
            "completed_tasks": [],
        }
    
    def _call_llm(self, system_prompt: str, user_prompt: str, 
                  temperature: float = 0.7) -> str:
        """Make a call to the LLM."""
        if not self.client:
            return self._fallback_response(user_prompt)
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=temperature,
                max_tokens=1000
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"LLM Error: {e}")
            return self._fallback_response(user_prompt)
    
    def _fallback_response(self, prompt: str) -> str:
        """Provide a fallback response when LLM is not available."""
        return "I'm operating in offline mode. Please configure OPENAI_API_KEY for AI-powered features."
    
    def update_context(self, key: str, value: any):
        """Update the agent's context with new information."""
        self.context[key] = value
    
    def plan_day(self, events: list[dict], tasks: list[dict], 
                 preferences: Optional[dict] = None) -> str:
        """
        Generate an intelligent day plan based on calendar events and tasks.
        
        This is a key agentic function - it takes context and makes decisions
        about how to structure the day.
        """
        system_prompt = """You are a productivity assistant helping plan someone's workday.
        
Your job is to:
1. Analyze their calendar events and tasks
2. Identify gaps in their schedule for focused work
3. Suggest optimal times for different types of tasks
4. Warn about potential conflicts or overloading
5. Provide a clear, actionable day plan

Be concise but thorough. Use time blocks and priorities."""

        # Format events for the prompt
        events_text = self._format_events_for_prompt(events)
        tasks_text = self._format_tasks_for_prompt(tasks)
        
        user_prompt = f"""Please plan my day based on the following:

TODAY'S DATE: {datetime.now(self.timezone).strftime('%A, %B %d, %Y')}

CALENDAR EVENTS:
{events_text}

PENDING TASKS:
{tasks_text}

PREFERENCES:
{preferences if preferences else 'No specific preferences'}

Please provide a structured day plan with time blocks."""

        return self._call_llm(system_prompt, user_prompt, temperature=0.5)
    
    def prioritize_tasks(self, tasks: list[dict], 
                         context: Optional[str] = None) -> list[dict]:
        """
        Intelligently prioritize a list of tasks.
        Returns tasks with priority scores and reasoning.
        """
        system_prompt = """You are a task prioritization expert.
        
Analyze the tasks and assign priorities based on:
1. Urgency (deadlines, time sensitivity)
2. Importance (impact, dependencies)
3. Effort required
4. Current context and energy levels

Return a JSON-formatted list with priority scores (1-5) and brief reasoning."""

        tasks_text = "\n".join([f"- {t.get('title', t)}" for t in tasks])
        
        user_prompt = f"""Prioritize these tasks:

{tasks_text}

Context: {context if context else 'Regular workday'}

Return as JSON array with format: [{{"task": "...", "priority": 1-5, "reason": "..."}}]"""

        response = self._call_llm(system_prompt, user_prompt, temperature=0.3)
        
        # Try to parse the response as JSON
        try:
            import json
            # Extract JSON from response if it's wrapped in text
            start = response.find('[')
            end = response.rfind(']') + 1
            if start != -1 and end != 0:
                return json.loads(response[start:end])
        except:
            pass
        
        return tasks  # Return original if parsing fails
    
    def summarize_meeting(self, event: dict, notes: Optional[str] = None) -> str:
        """
        Generate a meeting summary with action items.
        """
        system_prompt = """You are a meeting summarization assistant.
        
Create a concise meeting summary that includes:
1. Key discussion points
2. Decisions made
3. Action items with owners
4. Follow-up dates if mentioned
5. Any blockers or concerns raised

Be professional and actionable."""

        meeting_info = f"""
Meeting: {event.get('title', 'Unknown')}
Date: {event.get('start_time', 'Unknown')}
Duration: {self._calculate_duration(event)}
Attendees: {', '.join([a.get('name', a.get('email', 'Unknown')) for a in event.get('attendees', [])])}
Description: {event.get('description', 'No description')}
"""

        user_prompt = f"""{meeting_info}

{'Meeting Notes:' + notes if notes else 'No notes provided - generate a template based on the meeting info.'}

Please provide a structured summary."""

        return self._call_llm(system_prompt, user_prompt)
    
    def generate_daily_progress(self, completed_tasks: list[str], 
                                pending_tasks: list[str],
                                meetings: list[dict],
                                blockers: Optional[list[str]] = None) -> str:
        """
        Generate a daily progress update/standup report.
        """
        system_prompt = """You are a productivity assistant generating a daily progress update.
        
Create a professional daily standup/progress report that:
1. Summarizes what was accomplished
2. Lists what's planned for tomorrow
3. Highlights any blockers or needs
4. Is concise but informative

Format it professionally for team sharing."""

        user_prompt = f"""Generate a daily progress update:

DATE: {datetime.now(self.timezone).strftime('%A, %B %d, %Y')}

COMPLETED TODAY:
{chr(10).join(['- ' + t for t in completed_tasks]) if completed_tasks else '- No tasks completed'}

MEETINGS ATTENDED:
{chr(10).join(['- ' + m.get('title', 'Unknown meeting') for m in meetings]) if meetings else '- No meetings'}

PLANNED FOR TOMORROW:
{chr(10).join(['- ' + t for t in pending_tasks]) if pending_tasks else '- No tasks planned'}

BLOCKERS:
{chr(10).join(['- ' + b for b in blockers]) if blockers else '- No blockers'}

Please format this as a professional daily update."""

        return self._call_llm(system_prompt, user_prompt)
    
    def suggest_time_for_task(self, task: str, free_slots: list[dict], 
                              task_duration: int = 60) -> Optional[dict]:
        """
        Suggest the best time slot for a specific task.
        Uses AI to match task type with optimal time of day.
        """
        system_prompt = """You are a productivity expert who understands 
chronobiology and optimal work patterns.

Given a task and available time slots, suggest the best slot considering:
1. Task type (creative, analytical, administrative)
2. Time of day (energy levels, focus patterns)
3. Duration needed vs. available

Return the slot index (0-based) and brief reasoning."""

        slots_text = "\n".join([
            f"{i}. {s['start'].strftime('%H:%M')} - {s['end'].strftime('%H:%M')} ({s['duration_minutes']} mins)"
            for i, s in enumerate(free_slots)
        ])
        
        user_prompt = f"""Task: {task}
Duration needed: {task_duration} minutes

Available slots:
{slots_text}

Which slot is best? Return as: SLOT: [number], REASON: [brief explanation]"""

        response = self._call_llm(system_prompt, user_prompt, temperature=0.3)
        
        # Parse response
        try:
            if "SLOT:" in response:
                slot_num = int(response.split("SLOT:")[1].split(",")[0].strip())
                if 0 <= slot_num < len(free_slots):
                    return free_slots[slot_num]
        except:
            pass
        
        # Fallback: return first slot that fits
        for slot in free_slots:
            if slot["duration_minutes"] >= task_duration:
                return slot
        return None
    
    def _format_events_for_prompt(self, events: list[dict]) -> str:
        """Format calendar events for LLM prompt."""
        if not events:
            return "No events scheduled"
        
        lines = []
        for e in events:
            start = e.get("start_time")
            if hasattr(start, "strftime"):
                time_str = start.strftime("%H:%M")
            else:
                time_str = str(start)
            
            lines.append(f"- {time_str}: {e.get('title', 'Unknown')} ({self._calculate_duration(e)})")
        
        return "\n".join(lines)
    
    def _format_tasks_for_prompt(self, tasks: list[dict]) -> str:
        """Format tasks for LLM prompt."""
        if not tasks:
            return "No pending tasks"
        
        lines = []
        for t in tasks:
            if isinstance(t, dict):
                lines.append(f"- {t.get('title', t.get('task', str(t)))}")
            else:
                lines.append(f"- {t}")
        
        return "\n".join(lines)
    
    def _calculate_duration(self, event: dict) -> str:
        """Calculate event duration as a string."""
        try:
            start = event.get("start_time")
            end = event.get("end_time")
            if start and end:
                duration = end - start
                hours = duration.seconds // 3600
                minutes = (duration.seconds % 3600) // 60
                if hours > 0:
                    return f"{hours}h {minutes}m"
                return f"{minutes}m"
        except:
            pass
        return "Unknown duration"
