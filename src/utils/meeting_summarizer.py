"""
Meeting Summarizer Module.
Handles meeting summary generation and storage.
"""
from datetime import datetime
from typing import Optional
import pytz

from src.config import TIMEZONE
from src.agents.productivity_agent import ProductivityAgent
from src.services.google_sheets import GoogleSheetsService


class MeetingSummarizer:
    """
    Handles meeting summaries - generating, storing, and retrieving.
    
    Works with the ProductivityAgent for AI-powered summarization
    and GoogleSheetsService for persistence.
    """
    
    def __init__(self, agent: Optional[ProductivityAgent] = None,
                 sheets_service: Optional[GoogleSheetsService] = None):
        self.agent = agent or ProductivityAgent()
        self.sheets_service = sheets_service
        self.timezone = pytz.timezone(TIMEZONE)
        self.summaries: dict[str, dict] = {}  # In-memory cache
    
    def summarize_meeting(self, event: dict, notes: Optional[str] = None) -> dict:
        """
        Generate a summary for a meeting.
        
        Args:
            event: Calendar event dictionary
            notes: Optional meeting notes to include
            
        Returns:
            Dictionary containing the summary and metadata
        """
        # Generate AI summary
        summary_text = self.agent.summarize_meeting(event, notes)
        
        summary = {
            "event_id": event.get("id"),
            "title": event.get("title", "Unknown Meeting"),
            "date": event.get("start_time"),
            "attendees": event.get("attendees", []),
            "summary": summary_text,
            "notes": notes,
            "generated_at": datetime.now(self.timezone),
        }
        
        # Cache the summary
        self.summaries[event.get("id", str(datetime.now().timestamp()))] = summary
        
        return summary
    
    def save_summary_to_sheet(self, summary: dict, 
                              sheet_name: str = "Meeting Summaries") -> bool:
        """Save a meeting summary to Google Sheets."""
        if not self.sheets_service:
            print("Google Sheets service not configured")
            return False
        
        try:
            date_str = summary["date"].strftime("%Y-%m-%d %H:%M") if hasattr(summary["date"], "strftime") else str(summary["date"])
            attendees_str = ", ".join([
                a.get("name", a.get("email", "Unknown")) 
                for a in summary.get("attendees", [])
            ])
            
            values = [[
                date_str,
                summary.get("title", ""),
                attendees_str,
                summary.get("summary", ""),
                summary.get("notes", ""),
                summary.get("generated_at", datetime.now()).strftime("%Y-%m-%d %H:%M")
            ]]
            
            body = {"values": values}
            
            self.sheets_service.service.spreadsheets().values().append(
                spreadsheetId=self.sheets_service.spreadsheet_id,
                range=f"{sheet_name}!A:F",
                valueInputOption="USER_ENTERED",
                body=body
            ).execute()
            
            return True
        except Exception as e:
            print(f"Error saving summary: {e}")
            return False
    
    def get_summary(self, event_id: str) -> Optional[dict]:
        """Get a cached summary by event ID."""
        return self.summaries.get(event_id)
    
    def get_all_summaries(self, date: Optional[datetime] = None) -> list[dict]:
        """Get all summaries, optionally filtered by date."""
        summaries = list(self.summaries.values())
        
        if date:
            summaries = [
                s for s in summaries 
                if hasattr(s["date"], "date") and s["date"].date() == date.date()
            ]
        
        return sorted(summaries, key=lambda s: s["date"], reverse=True)
    
    def extract_action_items(self, summary: dict) -> list[str]:
        """Extract action items from a summary."""
        summary_text = summary.get("summary", "")
        
        # Simple extraction - look for action item patterns
        action_items = []
        lines = summary_text.split("\n")
        
        in_action_section = False
        for line in lines:
            line = line.strip()
            
            # Check if we're in an action items section
            if "action" in line.lower() and ("item" in line.lower() or ":" in line):
                in_action_section = True
                continue
            
            # Check for bullet points or numbered items
            if in_action_section:
                if line.startswith(("-", "•", "*")) or (len(line) > 2 and line[0].isdigit() and line[1] in ".):"):
                    action_items.append(line.lstrip("-•* 0123456789.)"))
                elif line == "":
                    in_action_section = False
            
            # Also check for TODO patterns
            if "TODO:" in line.upper() or "ACTION:" in line.upper():
                action_items.append(line.split(":", 1)[-1].strip())
        
        return action_items
    
    def generate_follow_up_reminder(self, summary: dict) -> str:
        """Generate a follow-up reminder message for a meeting."""
        action_items = self.extract_action_items(summary)
        
        if not action_items:
            return f"Follow up on meeting: {summary.get('title', 'Unknown')}"
        
        items_text = "\n".join([f"- {item}" for item in action_items[:5]])
        return f"Follow up on '{summary.get('title', 'Unknown')}':\n{items_text}"
