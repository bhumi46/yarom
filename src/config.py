"""
Configuration module for the Productivity Agent.
Handles environment variables and settings.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Base directory
BASE_DIR = Path(__file__).parent.parent

# Google API Settings
GOOGLE_CREDENTIALS_FILE = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
GOOGLE_TOKEN_FILE = BASE_DIR / "token.json"
GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "")

# Google API Scopes
SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/spreadsheets",
]

# OpenAI Settings
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Timezone
TIMEZONE = os.getenv("TIMEZONE", "Asia/Kolkata")

# Reminder Settings (in minutes)
TASK_REMINDER_BEFORE = int(os.getenv("TASK_REMINDER_BEFORE", "15"))
MEETING_REMINDER_BEFORE = int(os.getenv("MEETING_REMINDER_BEFORE", "10"))

# Agent Settings
AGENT_NAME = "Yarom - Your Productivity Agent"
