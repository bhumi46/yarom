"""
Scheduling Algorithms for Task Optimization.
Implements efficient algorithms for task prioritization and scheduling.
"""
from datetime import datetime, timedelta
from typing import Optional
from dataclasses import dataclass, field
from enum import Enum
import heapq


class Priority(Enum):
    """Task priority levels."""
    CRITICAL = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4
    OPTIONAL = 5


@dataclass(order=True)
class ScheduledTask:
    """
    A task with scheduling metadata.
    Comparable by priority for heap operations.
    """
    sort_key: tuple = field(init=False, repr=False)
    
    id: str = field(compare=False)
    title: str = field(compare=False)
    priority: Priority = field(compare=False)
    estimated_minutes: int = field(compare=False, default=30)
    deadline: Optional[datetime] = field(compare=False, default=None)
    energy_level: str = field(compare=False, default="medium")  # low, medium, high
    created_at: datetime = field(compare=False, default_factory=datetime.now)
    
    # Calculated fields
    urgency_score: float = field(compare=False, default=0.0)
    importance_score: float = field(compare=False, default=0.0)
    
    def __post_init__(self):
        self._calculate_scores()
        # Sort by: urgency (desc), priority (asc), created_at (asc)
        self.sort_key = (-self.urgency_score, self.priority.value, self.created_at)
    
    def _calculate_scores(self):
        """Calculate urgency and importance scores using Eisenhower matrix."""
        # Importance based on priority
        importance_map = {
            Priority.CRITICAL: 10,
            Priority.HIGH: 8,
            Priority.MEDIUM: 5,
            Priority.LOW: 3,
            Priority.OPTIONAL: 1
        }
        self.importance_score = importance_map.get(self.priority, 5)
        
        # Urgency based on deadline
        if self.deadline:
            time_until = (self.deadline - datetime.now()).total_seconds() / 3600  # hours
            if time_until <= 1:
                self.urgency_score = 10
            elif time_until <= 4:
                self.urgency_score = 8
            elif time_until <= 24:
                self.urgency_score = 6
            elif time_until <= 72:
                self.urgency_score = 4
            else:
                self.urgency_score = 2
        else:
            # No deadline - base urgency on priority
            self.urgency_score = self.importance_score * 0.5


@dataclass
class TimeSlot:
    """A time slot for scheduling."""
    start: datetime
    end: datetime
    
    @property
    def duration_minutes(self) -> int:
        return int((self.end - self.start).total_seconds() / 60)
    
    def fits(self, task: ScheduledTask) -> bool:
        """Check if task fits in this slot."""
        return self.duration_minutes >= task.estimated_minutes
    
    def split(self, task: ScheduledTask) -> Optional['TimeSlot']:
        """Split slot after allocating task, return remaining slot."""
        if not self.fits(task):
            return None
        
        new_start = self.start + timedelta(minutes=task.estimated_minutes)
        if new_start < self.end:
            return TimeSlot(start=new_start, end=self.end)
        return None


class TaskScheduler:
    """
    Efficient task scheduling using priority queue and time slot allocation.
    
    Algorithms used:
    1. Priority Queue (Min-Heap) - O(log n) insert/extract
    2. Earliest Deadline First (EDF) for time-sensitive tasks
    3. Energy-aware scheduling for optimal task placement
    4. First Fit Decreasing for slot allocation
    """
    
    def __init__(self):
        self._task_heap: list[ScheduledTask] = []
        self._scheduled: list[tuple[TimeSlot, ScheduledTask]] = []
    
    def add_task(self, task: ScheduledTask) -> None:
        """Add task to the priority queue. O(log n)"""
        heapq.heappush(self._task_heap, task)
    
    def add_tasks(self, tasks: list[ScheduledTask]) -> None:
        """Add multiple tasks. O(n log n)"""
        for task in tasks:
            self.add_task(task)
    
    def get_next_task(self) -> Optional[ScheduledTask]:
        """Get highest priority task. O(log n)"""
        if self._task_heap:
            return heapq.heappop(self._task_heap)
        return None
    
    def peek_next_task(self) -> Optional[ScheduledTask]:
        """Peek at highest priority task without removing. O(1)"""
        if self._task_heap:
            return self._task_heap[0]
        return None
    
    def schedule_tasks(self, 
                       available_slots: list[TimeSlot],
                       energy_curve: Optional[dict[int, str]] = None) -> list[tuple[TimeSlot, ScheduledTask]]:
        """
        Schedule tasks into available time slots.
        
        Uses a combination of:
        - First Fit Decreasing (FFD) algorithm for bin packing
        - Energy-aware placement (high-energy tasks in peak hours)
        - Deadline-aware prioritization
        
        Args:
            available_slots: List of free time slots
            energy_curve: Optional dict mapping hour -> energy level
                          e.g., {9: "high", 10: "high", 14: "low", ...}
        
        Returns:
            List of (slot, task) tuples representing the schedule
        """
        # Default energy curve if not provided
        if energy_curve is None:
            energy_curve = {
                8: "medium", 9: "high", 10: "high", 11: "high",
                12: "low", 13: "low", 14: "medium",
                15: "high", 16: "high", 17: "medium"
            }
        
        # Sort tasks by urgency/importance for FFD
        tasks = []
        while self._task_heap:
            tasks.append(heapq.heappop(self._task_heap))
        
        # Sort slots by start time
        slots = sorted(available_slots, key=lambda s: s.start)
        remaining_slots = list(slots)
        
        schedule = []
        unscheduled = []
        
        for task in tasks:
            scheduled = False
            best_slot_idx = None
            best_fit_score = -1
            
            for i, slot in enumerate(remaining_slots):
                if not slot.fits(task):
                    continue
                
                # Calculate fit score
                fit_score = self._calculate_fit_score(
                    slot, task, energy_curve
                )
                
                if fit_score > best_fit_score:
                    best_fit_score = fit_score
                    best_slot_idx = i
            
            if best_slot_idx is not None:
                slot = remaining_slots[best_slot_idx]
                
                # Create task slot
                task_slot = TimeSlot(
                    start=slot.start,
                    end=slot.start + timedelta(minutes=task.estimated_minutes)
                )
                schedule.append((task_slot, task))
                
                # Update remaining slot
                remaining = slot.split(task)
                if remaining and remaining.duration_minutes >= 15:
                    remaining_slots[best_slot_idx] = remaining
                else:
                    remaining_slots.pop(best_slot_idx)
                
                scheduled = True
            
            if not scheduled:
                unscheduled.append(task)
        
        # Put unscheduled tasks back in heap
        for task in unscheduled:
            heapq.heappush(self._task_heap, task)
        
        self._scheduled = schedule
        return schedule
    
    def _calculate_fit_score(self, slot: TimeSlot, task: ScheduledTask,
                            energy_curve: dict[int, str]) -> float:
        """
        Calculate how well a task fits in a slot.
        Higher score = better fit.
        """
        score = 0.0
        hour = slot.start.hour
        slot_energy = energy_curve.get(hour, "medium")
        
        # Energy match bonus
        energy_match = {
            ("high", "high"): 3,
            ("high", "medium"): 1,
            ("high", "low"): -1,
            ("medium", "high"): 1,
            ("medium", "medium"): 2,
            ("medium", "low"): 1,
            ("low", "high"): -1,
            ("low", "medium"): 1,
            ("low", "low"): 2,
        }
        score += energy_match.get((task.energy_level, slot_energy), 0)
        
        # Deadline consideration
        if task.deadline:
            hours_until = (task.deadline - slot.start).total_seconds() / 3600
            if hours_until < task.estimated_minutes / 60:
                score -= 10  # Penalize if won't finish before deadline
            elif hours_until < 2:
                score += 5  # Bonus for scheduling urgent tasks early
        
        # Prefer smaller slots for smaller tasks (minimize fragmentation)
        utilization = task.estimated_minutes / slot.duration_minutes
        if 0.7 <= utilization <= 1.0:
            score += 2  # Good utilization
        
        return score
    
    def get_schedule(self) -> list[tuple[TimeSlot, ScheduledTask]]:
        """Get current scheduled tasks."""
        return sorted(self._scheduled, key=lambda x: x[0].start)
    
    def get_unscheduled(self) -> list[ScheduledTask]:
        """Get tasks that couldn't be scheduled."""
        return list(self._task_heap)
    
    def clear(self) -> None:
        """Clear all tasks and schedule."""
        self._task_heap.clear()
        self._scheduled.clear()


class EisenhowerMatrix:
    """
    Eisenhower Matrix for task prioritization.
    Categorizes tasks into 4 quadrants based on urgency and importance.
    """
    
    QUADRANT_DO = "do"           # Urgent + Important
    QUADRANT_SCHEDULE = "schedule"  # Not Urgent + Important
    QUADRANT_DELEGATE = "delegate"  # Urgent + Not Important
    QUADRANT_DELETE = "delete"      # Not Urgent + Not Important
    
    @staticmethod
    def categorize(task: ScheduledTask) -> str:
        """Categorize a task into an Eisenhower quadrant."""
        is_urgent = task.urgency_score >= 6
        is_important = task.importance_score >= 6
        
        if is_urgent and is_important:
            return EisenhowerMatrix.QUADRANT_DO
        elif not is_urgent and is_important:
            return EisenhowerMatrix.QUADRANT_SCHEDULE
        elif is_urgent and not is_important:
            return EisenhowerMatrix.QUADRANT_DELEGATE
        else:
            return EisenhowerMatrix.QUADRANT_DELETE
    
    @staticmethod
    def categorize_all(tasks: list[ScheduledTask]) -> dict[str, list[ScheduledTask]]:
        """Categorize all tasks into quadrants."""
        result = {
            EisenhowerMatrix.QUADRANT_DO: [],
            EisenhowerMatrix.QUADRANT_SCHEDULE: [],
            EisenhowerMatrix.QUADRANT_DELEGATE: [],
            EisenhowerMatrix.QUADRANT_DELETE: []
        }
        
        for task in tasks:
            quadrant = EisenhowerMatrix.categorize(task)
            result[quadrant].append(task)
        
        return result


class PomodoroScheduler:
    """
    Pomodoro-based scheduling for focus sessions.
    Breaks work into 25-min focused sessions with 5-min breaks.
    """
    
    WORK_DURATION = 25  # minutes
    SHORT_BREAK = 5     # minutes
    LONG_BREAK = 15     # minutes (after 4 pomodoros)
    
    @staticmethod
    def plan_pomodoros(task: ScheduledTask, 
                       start_time: Optional[datetime] = None) -> list[dict]:
        """
        Plan pomodoro sessions for a task.
        
        Returns list of sessions with start/end times.
        """
        start = start_time or datetime.now()
        pomodoros_needed = (task.estimated_minutes + PomodoroScheduler.WORK_DURATION - 1) // PomodoroScheduler.WORK_DURATION
        
        sessions = []
        current_time = start
        
        for i in range(pomodoros_needed):
            # Work session
            work_end = current_time + timedelta(minutes=PomodoroScheduler.WORK_DURATION)
            sessions.append({
                "type": "work",
                "task": task.title,
                "pomodoro": i + 1,
                "start": current_time,
                "end": work_end
            })
            current_time = work_end
            
            # Break (skip after last pomodoro)
            if i < pomodoros_needed - 1:
                is_long_break = (i + 1) % 4 == 0
                break_duration = PomodoroScheduler.LONG_BREAK if is_long_break else PomodoroScheduler.SHORT_BREAK
                break_end = current_time + timedelta(minutes=break_duration)
                sessions.append({
                    "type": "long_break" if is_long_break else "short_break",
                    "start": current_time,
                    "end": break_end
                })
                current_time = break_end
        
        return sessions
    
    @staticmethod
    def total_time(estimated_minutes: int) -> int:
        """Calculate total time including breaks for estimated work time."""
        pomodoros = (estimated_minutes + PomodoroScheduler.WORK_DURATION - 1) // PomodoroScheduler.WORK_DURATION
        work_time = pomodoros * PomodoroScheduler.WORK_DURATION
        
        # Calculate breaks
        short_breaks = (pomodoros - 1) - ((pomodoros - 1) // 4)
        long_breaks = (pomodoros - 1) // 4
        break_time = short_breaks * PomodoroScheduler.SHORT_BREAK + long_breaks * PomodoroScheduler.LONG_BREAK
        
        return work_time + break_time if pomodoros > 0 else 0
