"""
State Machine for Grant Proposal Builder
States: IDLE → RESEARCHING → BUDGETING → DRAFTING ↔ REVIEWING → DONE | ERROR
"""

from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List


class State(str, Enum):
    IDLE        = "IDLE"
    RESEARCHING = "RESEARCHING"
    BUDGETING   = "BUDGETING"
    DRAFTING    = "DRAFTING"
    REVIEWING   = "REVIEWING"
    DONE        = "DONE"
    ERROR       = "ERROR"


class Event(str, Enum):
    START          = "START"
    RESEARCH_DONE  = "RESEARCH_DONE"
    BUDGET_DONE    = "BUDGET_DONE"
    DRAFT_DONE     = "DRAFT_DONE"
    REVISE_DRAFT   = "REVISE_DRAFT"
    APPROVE_DRAFT  = "APPROVE_DRAFT"
    RESET          = "RESET"
    ERROR_OCCURRED = "ERROR_OCCURRED"


# Allowed transitions: (current_state, event) -> next_state
TRANSITIONS = {
    (State.IDLE,        Event.START):          State.RESEARCHING,
    (State.RESEARCHING, Event.RESEARCH_DONE):  State.BUDGETING,
    (State.RESEARCHING, Event.ERROR_OCCURRED): State.ERROR,
    (State.BUDGETING,   Event.BUDGET_DONE):    State.DRAFTING,
    (State.BUDGETING,   Event.ERROR_OCCURRED): State.ERROR,
    (State.DRAFTING,    Event.DRAFT_DONE):     State.REVIEWING,
    (State.DRAFTING,    Event.ERROR_OCCURRED): State.ERROR,
    (State.REVIEWING,   Event.REVISE_DRAFT):   State.DRAFTING,
    (State.REVIEWING,   Event.APPROVE_DRAFT):  State.DONE,
    (State.REVIEWING,   Event.ERROR_OCCURRED): State.ERROR,
    (State.DONE,        Event.RESET):          State.IDLE,
    (State.ERROR,       Event.RESET):          State.IDLE,
}


@dataclass
class Transition:
    previous_state: State
    event: Event
    next_state: State
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    note: str = ""


class StateMachine:
    def __init__(self):
        self.current_state: State = State.IDLE
        self.history: List[Transition] = []

    def trigger(self, event: Event, note: str = "") -> State:
        # Special case for wildcard reset
        if event == Event.RESET:
            prev = self.current_state
            self.current_state = State.IDLE
            self.history.append(Transition(
                previous_state=prev,
                event=event,
                next_state=self.current_state,
                note=note,
            ))
            return self.current_state

        key = (self.current_state, event)
        if key not in TRANSITIONS:
            raise ValueError(
                f"Invalid transition: {self.current_state} + {event}"
            )
        prev = self.current_state
        self.current_state = TRANSITIONS[key]
        self.history.append(Transition(
            previous_state=prev,
            event=event,
            next_state=self.current_state,
            note=note,
        ))
        return self.current_state

    def reset(self):
        self.trigger(Event.RESET, note="Manual reset")

    def to_dict(self) -> dict:
        return {
            "current_state": self.current_state.value,
            "history": [
                {
                    "previous_state": t.previous_state.value if isinstance(t.previous_state, State) else str(t.previous_state),
                    "event": t.event.value if isinstance(t.event, Event) else str(t.event),
                    "next_state": t.next_state.value if isinstance(t.next_state, State) else str(t.next_state),
                    "timestamp": t.timestamp,
                    "note": t.note,
                }
                for t in self.history
            ],
        }
