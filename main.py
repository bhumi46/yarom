"""
Yarom - Your Productivity Agent CLI
Main entry point for the command-line interface.
"""
import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.markdown import Markdown
from datetime import datetime
import pytz

from src.config import TIMEZONE, AGENT_NAME
from src.agents.productivity_agent import ProductivityAgent
from src.utils.daily_planner import DailyPlanner
from src.utils.reminders import ReminderSystem
from src.utils.meeting_summarizer import MeetingSummarizer

console = Console()


def get_services():
    """Initialize services with error handling."""
    calendar_service = None
    sheets_service = None
    
    try:
        from src.services.google_calendar import GoogleCalendarService
        calendar_service = GoogleCalendarService()
        console.print("[green]✓ Google Calendar connected[/green]")
    except Exception as e:
        console.print(f"[yellow]⚠ Calendar not available: {e}[/yellow]")
    
    try:
        from src.services.google_sheets import GoogleSheetsService
        sheets_service = GoogleSheetsService()
        console.print("[green]✓ Google Sheets connected[/green]")
    except Exception as e:
        console.print(f"[yellow]⚠ Sheets not available: {e}[/yellow]")
    
    return calendar_service, sheets_service


@click.group()
@click.version_option(version="1.0.0", prog_name="Yarom")
def cli():
    """🤖 Yarom - Your AI-Powered Productivity Agent
    
    A personal productivity bot that helps you:
    
    • 📅 Read your calendar and plan your day
    
    • ⏰ Set and manage task reminders
    
    • 📝 Auto-summarize meetings
    
    • 📊 Track time in Google Sheets
    
    • 🎯 Generate daily progress updates
    """
    pass


@cli.command()
def start():
    """🚀 Start Yarom and get your morning briefing."""
    console.print(Panel.fit(
        f"[bold blue]{AGENT_NAME}[/bold blue]\n"
        "[dim]Your AI-Powered Productivity Assistant[/dim]",
        border_style="blue"
    ))
    
    console.print("\n[dim]Initializing services...[/dim]\n")
    calendar_service, sheets_service = get_services()
    
    # Initialize components
    agent = ProductivityAgent()
    reminders = ReminderSystem()
    planner = DailyPlanner(
        calendar_service=calendar_service,
        sheets_service=sheets_service,
        agent=agent,
        reminder_system=reminders
    )
    
    console.print("\n")
    
    # Create and display day plan
    with console.status("[bold green]Creating your day plan..."):
        plan = planner.create_day_plan()
    
    # Show morning briefing
    briefing = planner.get_morning_briefing()
    console.print(Panel(briefing, title="☀️ Morning Briefing", border_style="yellow"))
    
    # Show AI-generated plan
    if plan.ai_plan:
        console.print("\n")
        console.print(Panel(
            Markdown(plan.ai_plan), 
            title="🧠 AI Day Plan", 
            border_style="blue"
        ))
    
    # Start reminder monitoring
    reminders.start_background_monitor()
    console.print("\n[green]✓ Reminder system active[/green]")
    console.print("[dim]Press Ctrl+C to exit[/dim]")


@cli.command()
def plan():
    """📅 Generate an AI-powered day plan."""
    calendar_service, sheets_service = get_services()
    
    agent = ProductivityAgent()
    planner = DailyPlanner(
        calendar_service=calendar_service,
        sheets_service=sheets_service,
        agent=agent
    )
    
    with console.status("[bold green]Analyzing your day..."):
        plan = planner.create_day_plan()
    
    if plan.ai_plan:
        console.print(Panel(
            Markdown(plan.ai_plan),
            title="🧠 Your Optimized Day Plan",
            border_style="green"
        ))
    else:
        console.print("[yellow]Could not generate AI plan. Check your API key.[/yellow]")


@cli.command()
def calendar():
    """📆 View today's calendar events."""
    try:
        from src.services.google_calendar import GoogleCalendarService
        calendar_service = GoogleCalendarService()
    except Exception as e:
        console.print(f"[red]Error connecting to calendar: {e}[/red]")
        return
    
    events = calendar_service.get_todays_events()
    
    if not events:
        console.print("[yellow]No events scheduled for today![/yellow]")
        return
    
    table = Table(title="📅 Today's Events")
    table.add_column("Time", style="cyan")
    table.add_column("Event", style="green")
    table.add_column("Duration", style="yellow")
    table.add_column("Location", style="dim")
    
    for event in events:
        start = event['start_time']
        end = event['end_time']
        
        if event['is_all_day']:
            time_str = "All day"
            duration = "-"
        else:
            time_str = start.strftime('%H:%M')
            duration_mins = int((end - start).total_seconds() / 60)
            duration = f"{duration_mins // 60}h {duration_mins % 60}m" if duration_mins >= 60 else f"{duration_mins}m"
        
        table.add_row(
            time_str,
            event['title'],
            duration,
            event.get('location', '-')[:30]
        )
    
    console.print(table)


@cli.command()
def freetime():
    """⏰ Show free time slots in your day."""
    try:
        from src.services.google_calendar import GoogleCalendarService
        calendar_service = GoogleCalendarService()
    except Exception as e:
        console.print(f"[red]Error connecting to calendar: {e}[/red]")
        return
    
    slots = calendar_service.get_free_slots()
    
    if not slots:
        console.print("[yellow]No significant free time found today.[/yellow]")
        return
    
    table = Table(title="⏰ Free Time Slots")
    table.add_column("Start", style="green")
    table.add_column("End", style="green")
    table.add_column("Duration", style="cyan")
    table.add_column("Best For", style="yellow")
    
    for slot in slots:
        duration = slot['duration_minutes']
        
        if duration >= 120:
            best_for = "🎯 Deep work"
        elif duration >= 60:
            best_for = "📝 Focused tasks"
        elif duration >= 30:
            best_for = "📧 Quick tasks"
        else:
            best_for = "☕ Break"
        
        table.add_row(
            slot['start'].strftime('%H:%M'),
            slot['end'].strftime('%H:%M'),
            f"{duration // 60}h {duration % 60}m" if duration >= 60 else f"{duration}m",
            best_for
        )
    
    console.print(table)
    
    total = sum(s['duration_minutes'] for s in slots)
    console.print(f"\n[bold]Total free time: {total // 60}h {total % 60}m[/bold]")


@cli.command()
@click.argument('event_index', type=int, required=False)
@click.option('--notes', '-n', help='Meeting notes to include')
def summarize(event_index: int, notes: str):
    """📝 Summarize a meeting from your calendar.
    
    EVENT_INDEX: The number of the event to summarize (from 'calendar' command)
    """
    try:
        from src.services.google_calendar import GoogleCalendarService
        calendar_service = GoogleCalendarService()
    except Exception as e:
        console.print(f"[red]Error connecting to calendar: {e}[/red]")
        return
    
    events = calendar_service.get_todays_events()
    
    if not events:
        console.print("[yellow]No events found to summarize.[/yellow]")
        return
    
    # If no index provided, show list and ask
    if event_index is None:
        console.print("[bold]Select a meeting to summarize:[/bold]\n")
        for i, event in enumerate(events, 1):
            time_str = event['start_time'].strftime('%H:%M') if not event['is_all_day'] else 'All day'
            console.print(f"  {i}. [{time_str}] {event['title']}")
        console.print("\n[dim]Run: yarom summarize <number>[/dim]")
        return
    
    if event_index < 1 or event_index > len(events):
        console.print(f"[red]Invalid event number. Choose 1-{len(events)}[/red]")
        return
    
    event = events[event_index - 1]
    
    agent = ProductivityAgent()
    summarizer = MeetingSummarizer(agent=agent)
    
    with console.status(f"[bold green]Summarizing '{event['title']}'..."):
        summary = summarizer.summarize_meeting(event, notes)
    
    console.print(Panel(
        Markdown(summary['summary']),
        title=f"📝 Summary: {event['title']}",
        border_style="blue"
    ))


@cli.command()
@click.option('--completed', '-c', multiple=True, help='Tasks completed today')
@click.option('--blockers', '-b', multiple=True, help='Current blockers')
def progress(completed: tuple, blockers: tuple):
    """📊 Generate a daily progress update."""
    calendar_service, sheets_service = get_services()
    
    agent = ProductivityAgent()
    planner = DailyPlanner(
        calendar_service=calendar_service,
        sheets_service=sheets_service,
        agent=agent
    )
    
    # Create plan to get context
    with console.status("[bold green]Gathering context..."):
        plan = planner.create_day_plan()
    
    # Get pending tasks
    pending = [
        t.get('title', t) if isinstance(t, dict) else t
        for t in plan.tasks
    ]
    
    with console.status("[bold green]Generating progress update..."):
        update = planner.get_end_of_day_summary(
            completed_tasks=list(completed) if completed else [],
            blockers=list(blockers) if blockers else []
        )
    
    console.print(Panel(
        Markdown(update),
        title="📊 Daily Progress Update",
        border_style="green"
    ))
    
    # Offer to save
    if sheets_service:
        console.print("\n[dim]Use 'yarom save-progress' to save to Google Sheets[/dim]")


@cli.command()
@click.argument('title')
@click.option('--hours', '-h', type=float, required=True, help='Hours spent')
@click.option('--project', '-p', default='General', help='Project name')
@click.option('--notes', '-n', default='', help='Additional notes')
def log_time(title: str, hours: float, project: str, notes: str):
    """⏱️ Log time to your Google Timesheet.
    
    TITLE: Description of the work done
    """
    try:
        from src.services.google_sheets import GoogleSheetsService
        sheets_service = GoogleSheetsService()
    except Exception as e:
        console.print(f"[red]Error connecting to Sheets: {e}[/red]")
        return
    
    tz = pytz.timezone(TIMEZONE)
    today = datetime.now(tz).strftime('%Y-%m-%d')
    
    success = sheets_service.add_time_entry(
        date=today,
        project=project,
        task=title,
        hours=hours,
        notes=notes
    )
    
    if success:
        console.print(f"[green]✓ Logged {hours}h for '{title}' under {project}[/green]")
    else:
        console.print("[red]Failed to log time entry[/red]")


@cli.command()
def timesheet():
    """📋 View today's timesheet entries."""
    try:
        from src.services.google_sheets import GoogleSheetsService
        sheets_service = GoogleSheetsService()
    except Exception as e:
        console.print(f"[red]Error connecting to Sheets: {e}[/red]")
        return
    
    entries = sheets_service.get_todays_entries()
    
    if not entries:
        console.print("[yellow]No timesheet entries for today.[/yellow]")
        console.print("[dim]Use 'yarom log-time' to add entries[/dim]")
        return
    
    table = Table(title="📋 Today's Time Entries")
    table.add_column("Project", style="cyan")
    table.add_column("Task", style="green")
    table.add_column("Hours", style="yellow")
    table.add_column("Notes", style="dim")
    
    total_hours = 0
    for entry in entries:
        hours = float(entry.get('hours', 0))
        total_hours += hours
        table.add_row(
            entry.get('project', '-'),
            entry.get('task', '-'),
            str(hours),
            entry.get('notes', '-')[:40]
        )
    
    console.print(table)
    console.print(f"\n[bold]Total hours: {total_hours}[/bold]")


@cli.command()
def week():
    """📅 View weekly summary."""
    try:
        from src.services.google_sheets import GoogleSheetsService
        sheets_service = GoogleSheetsService()
    except Exception as e:
        console.print(f"[red]Error connecting to Sheets: {e}[/red]")
        return
    
    summary = sheets_service.get_weekly_summary()
    
    console.print(Panel(
        f"[bold]Days worked:[/bold] {summary['days_worked']}\n"
        f"[bold]Total hours:[/bold] {summary['total_hours']}\n"
        f"[bold]Entries:[/bold] {len(summary['entries'])}",
        title="📅 Weekly Summary",
        border_style="blue"
    ))


@cli.command()
@click.argument('title')
@click.option('--minutes', '-m', type=int, default=30, help='Remind in N minutes')
def remind(title: str, minutes: int):
    """⏰ Set a quick reminder.
    
    TITLE: What to remind about
    """
    tz = pytz.timezone(TIMEZONE)
    from datetime import timedelta
    
    reminder_time = datetime.now(tz) + timedelta(minutes=minutes)
    
    reminders = ReminderSystem()
    reminder_id = reminders.add_custom_reminder(title, reminder_time)
    
    console.print(f"[green]✓ Reminder set for {reminder_time.strftime('%H:%M')}[/green]")
    console.print(f"[dim]ID: {reminder_id}[/dim]")
    
    # Start monitor
    console.print("\n[dim]Starting reminder monitor... Press Ctrl+C to exit[/dim]")
    reminders.start_background_monitor(check_interval=30)
    
    try:
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        reminders.stop_background_monitor()
        console.print("\n[yellow]Reminder monitor stopped[/yellow]")


@cli.command()
def next():
    """🎯 Get a suggestion for what to work on next."""
    calendar_service, sheets_service = get_services()
    
    agent = ProductivityAgent()
    planner = DailyPlanner(
        calendar_service=calendar_service,
        sheets_service=sheets_service,
        agent=agent
    )
    
    with console.status("[bold green]Analyzing your day..."):
        planner.create_day_plan()
    
    suggestion = planner.suggest_next_task()
    
    if suggestion:
        console.print(Panel(
            f"[bold]{suggestion['task']}[/bold]\n\n"
            f"Priority: {'⭐' * suggestion.get('priority', 3)}\n"
            f"Reason: {suggestion.get('reason', 'Next in queue')}\n"
            f"Available time: {suggestion.get('available_minutes', '?')} minutes",
            title="🎯 Suggested Next Task",
            border_style="green"
        ))
    else:
        console.print("[yellow]No tasks to suggest. Add some tasks first![/yellow]")


@cli.command()
def setup():
    """🔧 Set up Google API credentials."""
    console.print(Panel(
        "[bold]Setup Instructions[/bold]\n\n"
        "1. Go to [link=https://console.cloud.google.com/]Google Cloud Console[/link]\n"
        "2. Create a new project or select existing\n"
        "3. Enable these APIs:\n"
        "   • Google Calendar API\n"
        "   • Google Sheets API\n"
        "4. Create OAuth 2.0 credentials (Desktop app)\n"
        "5. Download the credentials JSON\n"
        "6. Save it as 'credentials.json' in this directory\n"
        "7. Copy '.env.example' to '.env' and fill in values\n\n"
        "[dim]Run 'yarom start' to authenticate[/dim]",
        title="🔧 Setup Guide",
        border_style="blue"
    ))


def main():
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()
