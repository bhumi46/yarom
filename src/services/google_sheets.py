"""
Google Sheets Integration Module.
Handles reading/writing to Google Timesheet for tracking work hours and tasks.
"""
import os
from datetime import datetime, timedelta
from typing import Optional
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import pytz

from src.config import SCOPES, GOOGLE_CREDENTIALS_FILE, GOOGLE_TOKEN_FILE, GOOGLE_SHEET_ID, TIMEZONE


class GoogleSheetsService:
    """Service class for Google Sheets API operations (Timesheet)."""
    
    def __init__(self, spreadsheet_id: Optional[str] = None):
        self.spreadsheet_id = spreadsheet_id or GOOGLE_SHEET_ID
        self.service = None
        self.timezone = pytz.timezone(TIMEZONE)
        self._authenticate()
    
    def _authenticate(self):
        """Authenticate with Google Sheets API."""
        creds = None
        
        # Load existing token
        if os.path.exists(GOOGLE_TOKEN_FILE):
            creds = Credentials.from_authorized_user_file(str(GOOGLE_TOKEN_FILE), SCOPES)
        
        # Refresh or get new credentials
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(GOOGLE_CREDENTIALS_FILE):
                    raise FileNotFoundError(
                        f"Credentials file not found: {GOOGLE_CREDENTIALS_FILE}\n"
                        "Please download it from Google Cloud Console."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(GOOGLE_CREDENTIALS_FILE, SCOPES)
                creds = flow.run_local_server(port=0)
            
            # Save the credentials
            with open(GOOGLE_TOKEN_FILE, "w") as token:
                token.write(creds.to_json())
        
        self.service = build("sheets", "v4", credentials=creds)
    
    def get_timesheet_data(self, sheet_name: str = "Timesheet", 
                           range_name: str = "A:G") -> list[list]:
        """Fetch timesheet data from the specified sheet."""
        full_range = f"{sheet_name}!{range_name}"
        
        result = self.service.spreadsheets().values().get(
            spreadsheetId=self.spreadsheet_id,
            range=full_range
        ).execute()
        
        return result.get("values", [])
    
    def get_todays_entries(self, sheet_name: str = "Timesheet") -> list[dict]:
        """Get all timesheet entries for today."""
        data = self.get_timesheet_data(sheet_name)
        
        if not data:
            return []
        
        headers = data[0] if data else []
        today = datetime.now(self.timezone).strftime("%Y-%m-%d")
        
        entries = []
        for row in data[1:]:
            if len(row) > 0 and row[0] == today:
                entry = {}
                for i, header in enumerate(headers):
                    entry[header.lower().replace(" ", "_")] = row[i] if i < len(row) else ""
                entries.append(entry)
        
        return entries
    
    def get_weekly_summary(self, sheet_name: str = "Timesheet") -> dict:
        """Get a summary of hours worked this week."""
        data = self.get_timesheet_data(sheet_name)
        
        if not data:
            return {"total_hours": 0, "days_worked": 0, "entries": []}
        
        headers = data[0] if data else []
        now = datetime.now(self.timezone)
        start_of_week = now - timedelta(days=now.weekday())
        
        total_hours = 0
        days_worked = set()
        weekly_entries = []
        
        for row in data[1:]:
            if len(row) > 0:
                try:
                    entry_date = datetime.strptime(row[0], "%Y-%m-%d")
                    if entry_date >= start_of_week.replace(tzinfo=None):
                        entry = {}
                        for i, header in enumerate(headers):
                            entry[header.lower().replace(" ", "_")] = row[i] if i < len(row) else ""
                        
                        weekly_entries.append(entry)
                        days_worked.add(row[0])
                        
                        # Try to extract hours (assuming hours column exists)
                        hours_col = next(
                            (i for i, h in enumerate(headers) if "hour" in h.lower()), 
                            None
                        )
                        if hours_col and hours_col < len(row):
                            try:
                                total_hours += float(row[hours_col])
                            except ValueError:
                                pass
                except ValueError:
                    continue
        
        return {
            "total_hours": total_hours,
            "days_worked": len(days_worked),
            "entries": weekly_entries
        }
    
    def add_time_entry(self, date: str, project: str, task: str, 
                       hours: float, notes: str = "", 
                       sheet_name: str = "Timesheet") -> bool:
        """Add a new time entry to the timesheet."""
        values = [[date, project, task, str(hours), notes, 
                   datetime.now(self.timezone).strftime("%H:%M")]]
        
        body = {"values": values}
        
        try:
            self.service.spreadsheets().values().append(
                spreadsheetId=self.spreadsheet_id,
                range=f"{sheet_name}!A:F",
                valueInputOption="USER_ENTERED",
                body=body
            ).execute()
            return True
        except Exception as e:
            print(f"Error adding time entry: {e}")
            return False
    
    def add_daily_progress(self, summary: str, tasks_completed: list[str], 
                           tasks_pending: list[str], blockers: list[str] = None,
                           sheet_name: str = "Daily Progress") -> bool:
        """Add a daily progress update to a separate sheet."""
        today = datetime.now(self.timezone).strftime("%Y-%m-%d")
        time_now = datetime.now(self.timezone).strftime("%H:%M")
        
        values = [[
            today,
            time_now,
            summary,
            "\n".join(tasks_completed),
            "\n".join(tasks_pending),
            "\n".join(blockers) if blockers else ""
        ]]
        
        body = {"values": values}
        
        try:
            self.service.spreadsheets().values().append(
                spreadsheetId=self.spreadsheet_id,
                range=f"{sheet_name}!A:F",
                valueInputOption="USER_ENTERED",
                body=body
            ).execute()
            return True
        except Exception as e:
            print(f"Error adding daily progress: {e}")
            return False
    
    def create_timesheet_template(self) -> bool:
        """Create a new timesheet with default headers if it doesn't exist."""
        headers = [["Date", "Project", "Task", "Hours", "Notes", "Timestamp"]]
        
        try:
            # Check if sheet exists
            sheet_metadata = self.service.spreadsheets().get(
                spreadsheetId=self.spreadsheet_id
            ).execute()
            
            sheets = sheet_metadata.get("sheets", [])
            sheet_names = [s["properties"]["title"] for s in sheets]
            
            if "Timesheet" not in sheet_names:
                # Create the sheet
                self.service.spreadsheets().batchUpdate(
                    spreadsheetId=self.spreadsheet_id,
                    body={
                        "requests": [{
                            "addSheet": {
                                "properties": {"title": "Timesheet"}
                            }
                        }]
                    }
                ).execute()
            
            # Add headers
            self.service.spreadsheets().values().update(
                spreadsheetId=self.spreadsheet_id,
                range="Timesheet!A1:F1",
                valueInputOption="USER_ENTERED",
                body={"values": headers}
            ).execute()
            
            return True
        except Exception as e:
            print(f"Error creating timesheet template: {e}")
            return False
