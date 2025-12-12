# 🤖 Yarom - Your AI-Powered Productivity Agent

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Docker](https://img.shields.io/badge/docker-ready-brightgreen.svg)](https://www.docker.com/)
[![CPU/GPU](https://img.shields.io/badge/compute-CPU%20%7C%20GPU-orange.svg)](#cpu--gpu-support)

A **resource-efficient** personal productivity bot with an **n8n-like workflow engine**, built using modern system design patterns. Supports both **CPU and GPU** inference for local LLM models.

---

## 📋 Table of Contents

- [Features](#-features)
- [System Architecture](#-system-architecture)
- [Quick Start](#-quick-start)
- [Docker Setup](#-docker-setup)
- [CPU / GPU Support](#-cpu--gpu-support)
- [Commands Reference](#-commands-reference)
- [Project Structure](#-project-structure)
- [Algorithms & Data Structures](#-algorithms--data-structures)
- [Workflow Engine](#-workflow-engine-n8n-like)
- [Configuration](#-configuration)
- [API Reference](#-api-reference)
- [Extending the Agent](#-extending-the-agent)
- [Troubleshooting](#-troubleshooting)
- [Contributing](#-contributing)
- [License](#-license)

---

## 🎯 Features

| Feature | Description |
|---------|-------------|
| 📅 **Calendar Integration** | Read Google Calendar, find free slots, track meetings |
| 🧠 **AI Day Planning** | LLM-powered intelligent task prioritization |
| ⏰ **Smart Reminders** | Event-driven reminder system with notifications |
| 📝 **Meeting Summaries** | Auto-generate meeting summaries with action items |
| 📊 **Time Tracking** | Log hours to Google Sheets timesheet |
| 🎯 **Progress Updates** | Generate daily standup/progress reports |
| 🔄 **Workflow Engine** | n8n-like DAG-based task automation |
| 💾 **Resource Efficient** | LRU caching, event-driven, minimal API calls |
| 🖥️ **CPU/GPU Support** | Works with OpenAI API or local LLMs (Ollama) |

---

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          CLI Interface                               │
│                         (main.py - Click)                            │
└────────────────────────────────┬────────────────────────────────────┘
                                 │
┌────────────────────────────────▼────────────────────────────────────┐
│                       Orchestration Layer                            │
│  ┌──────────────────┐  ┌────────────────┐  ┌─────────────────────┐  │
│  │  Daily Planner   │  │   Workflow     │  │   Task Scheduler    │  │
│  │  (Coordinator)   │  │   Engine       │  │   (Algorithms)      │  │
│  └────────┬─────────┘  └───────┬────────┘  └──────────┬──────────┘  │
└───────────┼────────────────────┼─────────────────────┼──────────────┘
            │                    │                     │
┌───────────▼────────────────────▼─────────────────────▼──────────────┐
│                         Event Bus (Pub/Sub)                          │
│                 Decoupled, Async Event Processing                    │
└────────────────────────────────┬────────────────────────────────────┘
                                 │
┌────────────────────────────────▼────────────────────────────────────┐
│                           Core Layer                                 │
│  ┌──────────────────┐  ┌────────────────┐  ┌─────────────────────┐  │
│  │   LRU Cache      │  │  Productivity  │  │   Reminder          │  │
│  │  (Memory/Disk)   │  │  Agent (LLM)   │  │   System            │  │
│  └────────┬─────────┘  └───────┬────────┘  └──────────┬──────────┘  │
└───────────┼────────────────────┼─────────────────────┼──────────────┘
            │                    │                     │
┌───────────▼────────────────────▼─────────────────────▼──────────────┐
│                         Service Layer                                │
│  ┌──────────────────┐  ┌────────────────┐  ┌─────────────────────┐  │
│  │ Google Calendar  │  │ Google Sheets  │  │ Meeting             │  │
│  │ (Cached)         │  │ (Timesheet)    │  │ Summarizer          │  │
│  └──────────────────┘  └────────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
            │                    │                     │
┌───────────▼────────────────────▼─────────────────────▼──────────────┐
│                         LLM Backend                                  │
│  ┌──────────────────┐  ┌────────────────┐  ┌─────────────────────┐  │
│  │   OpenAI API     │  │   Ollama       │  │   Local Models      │  │
│  │   (Cloud)        │  │   (Local GPU)  │  │   (CPU/GPU)         │  │
│  └──────────────────┘  └────────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- Google Cloud Project with Calendar & Sheets APIs enabled
- OpenAI API key (or Ollama for local LLM)

### Installation

```bash
# Clone the repository
git clone https://github.com/bhumi46/yarom.git
cd yarom

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys
```

### Google API Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing
3. Enable APIs:
   - **Google Calendar API**
   - **Google Sheets API**
4. Create OAuth 2.0 credentials (Desktop application)
5. Download JSON and save as `credentials.json`

### First Run

```bash
# View setup instructions
python main.py setup

# Start the agent (will prompt for Google auth on first run)
python main.py start
```

---

## 🐳 Docker Setup

### Quick Start with Docker

```bash
# Build and run (CPU version)
docker build -t yarom .
docker run -it --rm \
  -v $(pwd)/credentials.json:/app/credentials.json \
  -v $(pwd)/.env:/app/.env \
  yarom start

# Or use docker-compose
docker-compose up
```

### GPU Support with Docker

```bash
# Build GPU version
docker build -f Dockerfile.gpu -t yarom:gpu .

# Run with NVIDIA GPU
docker run -it --rm --gpus all \
  -v $(pwd)/credentials.json:/app/credentials.json \
  -v $(pwd)/.env:/app/.env \
  yarom:gpu start
```

### Docker Compose (Recommended)

```bash
# CPU version
docker-compose up yarom

# GPU version (requires nvidia-docker)
docker-compose --profile gpu up yarom-gpu
```

---

## 🖥️ CPU / GPU Support

Yarom is designed to work efficiently on both CPU and GPU:

### Compute Options

| Mode | Backend | Requirements | Best For |
|------|---------|--------------|----------|
| **Cloud (CPU)** | OpenAI API | API key only | Quick start, no GPU needed |
| **Local CPU** | Ollama | 8GB+ RAM | Privacy, offline use |
| **Local GPU** | Ollama + CUDA | NVIDIA GPU, 8GB+ VRAM | Fast local inference |

### Configuration

```bash
# .env configuration

# Option 1: OpenAI (Cloud - works on any CPU)
LLM_BACKEND=openai
OPENAI_API_KEY=sk-your-key-here

# Option 2: Ollama (Local - CPU or GPU)
LLM_BACKEND=ollama
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama2  # or mistral, codellama, etc.

# Option 3: Auto-detect (uses GPU if available)
LLM_BACKEND=auto
```

### Setting Up Ollama (Local LLM)

```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull a model
ollama pull llama2       # 7B model, ~4GB
ollama pull mistral      # 7B model, ~4GB
ollama pull codellama    # For code tasks

# Start Ollama server
ollama serve

# Test
curl http://localhost:11434/api/generate -d '{
  "model": "llama2",
  "prompt": "Hello!"
}'
```

### GPU Detection

The system automatically detects GPU availability:

```python
from src.core.compute import get_compute_device

device = get_compute_device()
# Returns: "cuda" (NVIDIA), "mps" (Apple Silicon), or "cpu"
```

---

## 📖 Commands Reference

### Core Commands

| Command | Description | Example |
|---------|-------------|---------|
| `start` | Launch agent with morning briefing | `python main.py start` |
| `plan` | Generate AI-powered day plan | `python main.py plan` |
| `calendar` | View today's calendar events | `python main.py calendar` |
| `freetime` | Find free time slots | `python main.py freetime` |
| `next` | Get next task suggestion | `python main.py next` |

### Meeting Commands

| Command | Description | Example |
|---------|-------------|---------|
| `summarize <n>` | Summarize meeting #n | `python main.py summarize 1` |
| `summarize --notes "..."` | Include notes in summary | `python main.py summarize 2 -n "Key points..."` |

### Time Tracking

| Command | Description | Example |
|---------|-------------|---------|
| `log-time "task"` | Log time entry | `python main.py log-time "Code review" -h 2 -p "ProjectX"` |
| `timesheet` | View today's entries | `python main.py timesheet` |
| `week` | Weekly summary | `python main.py week` |

### Productivity

| Command | Description | Example |
|---------|-------------|---------|
| `progress` | Generate daily update | `python main.py progress -c "Task 1" -c "Task 2"` |
| `remind "task"` | Set a reminder | `python main.py remind "Review PR" -m 30` |
| `setup` | View setup guide | `python main.py setup` |

### Options

```bash
# Global options
python main.py --version          # Show version
python main.py --help             # Show help

# Command-specific help
python main.py log-time --help
```

---

## 📁 Project Structure

```
yarom/
├── main.py                          # CLI entry point
├── requirements.txt                 # Python dependencies
├── Dockerfile                       # CPU Docker image
├── Dockerfile.gpu                   # GPU Docker image (CUDA)
├── docker-compose.yml               # Docker orchestration
├── .env.example                     # Environment template
├── credentials.example.json         # Google API template
│
├── src/
│   ├── __init__.py
│   ├── config.py                    # Configuration management
│   │
│   ├── core/                        # 🔧 Core Systems
│   │   ├── __init__.py
│   │   ├── cache.py                 # LRU + Disk caching
│   │   ├── events.py                # Pub/Sub event bus
│   │   ├── workflow.py              # n8n-like workflow engine
│   │   ├── scheduler.py             # Scheduling algorithms
│   │   └── compute.py               # CPU/GPU detection
│   │
│   ├── agents/                      # 🧠 AI Agents
│   │   ├── __init__.py
│   │   └── productivity_agent.py    # Main AI agent
│   │
│   ├── services/                    # 🔌 External Services
│   │   ├── __init__.py
│   │   ├── google_calendar.py       # Calendar API (cached)
│   │   ├── google_sheets.py         # Sheets API
│   │   └── llm_backend.py           # LLM abstraction
│   │
│   └── utils/                       # 🛠️ Utilities
│       ├── __init__.py
│       ├── reminders.py             # Reminder system
│       ├── meeting_summarizer.py    # Meeting summaries
│       └── daily_planner.py         # Day orchestrator
│
├── tests/                           # 🧪 Test suite
│   ├── test_cache.py
│   ├── test_workflow.py
│   └── test_scheduler.py
│
└── docs/                            # 📚 Documentation
    ├── api.md
    ├── workflows.md
    └── algorithms.md
```

---

## 🧠 Algorithms & Data Structures

### 1. LRU Cache (Least Recently Used)

**Purpose**: Reduce API calls by caching responses

```python
# Time Complexity: O(1) for get/set
# Space Complexity: O(n) bounded by max_size

from src.core.cache import cached

@cached(ttl=300)  # Cache for 5 minutes
def get_calendar_events():
    return api.fetch_events()  # Only called on cache miss
```

**Implementation**:
- Uses OrderedDict pattern for O(1) operations
- Thread-safe with RLock
- Automatic TTL-based expiration
- LRU eviction when max_size reached

### 2. Priority Queue (Min-Heap)

**Purpose**: Efficient task prioritization

```python
# Time Complexity: O(log n) insert, O(log n) extract-min
# Space Complexity: O(n)

from src.core.scheduler import TaskScheduler, Priority

scheduler = TaskScheduler()
scheduler.add_task(ScheduledTask(
    id="1",
    title="Urgent bug fix",
    priority=Priority.CRITICAL,
    deadline=datetime.now() + timedelta(hours=2)
))

next_task = scheduler.get_next_task()  # Highest priority
```

### 3. Topological Sort (Kahn's Algorithm)

**Purpose**: Order workflow nodes by dependencies

```python
# Time Complexity: O(V + E) where V=nodes, E=edges
# Space Complexity: O(V)

# Workflow: A -> B -> D
#           A -> C -> D

# Execution order: A, B, C, D (or A, C, B, D)
```

### 4. First Fit Decreasing (Bin Packing)

**Purpose**: Allocate tasks to time slots efficiently

```python
# Time Complexity: O(n log n)
# Minimizes fragmentation of time slots

schedule = scheduler.schedule_tasks(
    available_slots=free_time_slots,
    energy_curve={9: "high", 14: "low", ...}
)
```

### 5. Eisenhower Matrix

**Purpose**: Categorize tasks by urgency/importance

```
                 URGENT          NOT URGENT
            ┌─────────────────┬─────────────────┐
IMPORTANT   │   DO FIRST      │   SCHEDULE      │
            │   (Quadrant 1)  │   (Quadrant 2)  │
            ├─────────────────┼─────────────────┤
NOT         │   DELEGATE      │   DELETE        │
IMPORTANT   │   (Quadrant 3)  │   (Quadrant 4)  │
            └─────────────────┴─────────────────┘
```

### 6. Pomodoro Scheduler

**Purpose**: Break work into focused sessions

```python
from src.core.scheduler import PomodoroScheduler

sessions = PomodoroScheduler.plan_pomodoros(task)
# Returns: [25min work, 5min break, 25min work, 5min break, ...]
```

---

## 🔄 Workflow Engine (n8n-like)

The workflow engine allows you to create automated pipelines similar to n8n:

### Creating a Workflow

```python
from src.core.workflow import (
    Workflow, WorkflowNode, TriggerType, workflow_engine
)

# Define workflow
morning_workflow = Workflow(
    id="morning_briefing",
    name="Morning Briefing",
    trigger=TriggerType.SCHEDULE,
    trigger_config={"cron": "0 8 * * *"},  # 8 AM daily
    nodes=[
        WorkflowNode(
            id="fetch_calendar",
            name="Fetch Calendar",
            action=lambda ctx: {"events": calendar.get_todays_events()},
            retry_count=2
        ),
        WorkflowNode(
            id="fetch_tasks",
            name="Fetch Tasks",
            action=lambda ctx: {"tasks": sheets.get_tasks()},
            retry_count=2
        ),
        WorkflowNode(
            id="generate_plan",
            name="Generate AI Plan",
            action=lambda ctx: {
                "plan": agent.plan_day(
                    ctx["dependencies"]["fetch_calendar"]["events"],
                    ctx["dependencies"]["fetch_tasks"]["tasks"]
                )
            },
            dependencies=["fetch_calendar", "fetch_tasks"],
            timeout=60
        ),
        WorkflowNode(
            id="notify",
            name="Send Notification",
            action=lambda ctx: notify(ctx["dependencies"]["generate_plan"]["plan"]),
            dependencies=["generate_plan"],
            skip_on_failure=True
        )
    ]
)

# Register and run
workflow_engine.register_workflow(morning_workflow)
result = workflow_engine.run_workflow("morning_briefing")
```

### Trigger Types

| Trigger | Description | Config Example |
|---------|-------------|----------------|
| `MANUAL` | Run on demand | `{}` |
| `SCHEDULE` | Cron-based | `{"cron": "0 8 * * *"}` |
| `INTERVAL` | Every N seconds | `{"seconds": 3600}` |
| `EVENT` | On system event | `{"event_type": "calendar.sync"}` |

### Event Types

```python
from src.core.events import EventType, on_event

@on_event(EventType.CALENDAR_SYNC)
def on_calendar_sync(event):
    print(f"Calendar synced: {event.data}")

# Available events:
# - CALENDAR_SYNC, CALENDAR_EVENT_STARTING, CALENDAR_EVENT_ENDED
# - TASK_CREATED, TASK_COMPLETED, TASK_DUE_SOON
# - REMINDER_TRIGGERED, REMINDER_CREATED
# - TIMESHEET_ENTRY_ADDED, TIMESHEET_DAILY_SUMMARY
# - AGENT_PLAN_GENERATED, AGENT_SUMMARY_GENERATED
# - SYSTEM_STARTUP, SYSTEM_SHUTDOWN, SYSTEM_ERROR
```

---

## ⚙️ Configuration

### Environment Variables

```bash
# .env file

# === LLM Configuration ===
LLM_BACKEND=openai              # openai, ollama, or auto
OPENAI_API_KEY=sk-...           # For OpenAI
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama2

# === Google API ===
GOOGLE_CREDENTIALS_FILE=credentials.json
GOOGLE_SHEET_ID=your-sheet-id

# === Timezone ===
TIMEZONE=Asia/Kolkata

# === Reminders ===
TASK_REMINDER_BEFORE=15         # minutes
MEETING_REMINDER_BEFORE=10      # minutes

# === Cache Settings ===
CACHE_TTL=300                   # seconds
CACHE_MAX_SIZE=100              # entries

# === Compute ===
FORCE_CPU=false                 # Set true to disable GPU
```

### Google Sheets Format

Create a sheet named **"Timesheet"** with columns:

| Date | Project | Task | Hours | Notes | Timestamp |
|------|---------|------|-------|-------|-----------|
| 2024-01-15 | ProjectX | Code review | 2.0 | Reviewed PRs | 14:30 |

---

## 📚 API Reference

### ProductivityAgent

```python
from src.agents import ProductivityAgent

agent = ProductivityAgent()

# Plan the day
plan = agent.plan_day(events, tasks, preferences)

# Prioritize tasks
priorities = agent.prioritize_tasks(tasks, context)

# Summarize meeting
summary = agent.summarize_meeting(event, notes)

# Generate daily progress
progress = agent.generate_daily_progress(
    completed_tasks, pending_tasks, meetings, blockers
)
```

### TaskScheduler

```python
from src.core.scheduler import TaskScheduler, ScheduledTask, Priority

scheduler = TaskScheduler()

# Add tasks
scheduler.add_task(ScheduledTask(
    id="1",
    title="Write report",
    priority=Priority.HIGH,
    estimated_minutes=60,
    deadline=datetime.now() + timedelta(hours=4),
    energy_level="high"
))

# Get optimized schedule
schedule = scheduler.schedule_tasks(free_slots, energy_curve)

# Get next task
next_task = scheduler.get_next_task()
```

### EventBus

```python
from src.core.events import event_bus, EventType

# Subscribe to events
event_bus.subscribe(EventType.TASK_COMPLETED, handler_function)

# Emit events
event_bus.emit(EventType.TASK_COMPLETED, {"task_id": "123"})

# Decorator approach
@on_event(EventType.CALENDAR_SYNC)
def handle_sync(event):
    print(event.data)
```

---

## 🛠️ Extending the Agent

### Add New LLM Backend

```python
# src/services/llm_backend.py

class CustomLLMBackend:
    def generate(self, prompt: str) -> str:
        # Your implementation
        return response
```

### Add New Data Source

```python
# src/services/notion_service.py

class NotionService:
    def get_tasks(self) -> list[dict]:
        # Fetch from Notion API
        return tasks
```

### Add New Workflow

```python
# Create custom workflow
custom_workflow = Workflow(
    id="my_workflow",
    trigger=TriggerType.EVENT,
    trigger_config={"event_type": "custom.event"},
    nodes=[...]
)
workflow_engine.register_workflow(custom_workflow)
```

### Add New CLI Command

```python
# main.py

@cli.command()
@click.option('--focus', '-f', type=int, default=25)
def pomodoro(focus):
    """Start a Pomodoro session."""
    # Implementation
```

---

## 🔧 Troubleshooting

### Common Issues

**Google Auth Error**
```bash
# Delete token and re-authenticate
rm token.json
python main.py start
```

**Ollama Connection Failed**
```bash
# Ensure Ollama is running
ollama serve

# Test connection
curl http://localhost:11434/api/tags
```

**GPU Not Detected**
```bash
# Check CUDA
nvidia-smi

# Check PyTorch CUDA
python -c "import torch; print(torch.cuda.is_available())"
```

**Cache Issues**
```bash
# Clear cache
rm -rf .cache/
python -c "from src.core.cache import clear_all_caches; clear_all_caches()"
```

---

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup

```bash
# Install dev dependencies
pip install -r requirements-dev.txt

# Run tests
pytest tests/

# Run linting
flake8 src/
black src/ --check

# Type checking
mypy src/
```

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

- [OpenAI](https://openai.com/) for GPT models
- [Ollama](https://ollama.com/) for local LLM support
- [n8n](https://n8n.io/) for workflow inspiration
- [Google APIs](https://developers.google.com/) for Calendar & Sheets

---

<p align="center">
  Built with ❤️ to learn Agentic AI and System Design patterns
</p>
