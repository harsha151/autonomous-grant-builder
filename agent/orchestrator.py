"""
Main Orchestrator for Grant Proposal Builder Multi-Agent System
Delegates tasks to Research, Budget, Draft, and Review agents.
Enforces the mandatory state machine.
"""

import os
import random
from typing import Optional, Callable

try:
    from groq import Groq
except ImportError:
    Groq = None
try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

from state.machine import StateMachine, State, Event
from observability.logger import RunManager
from agent.base import GrantStateMemory
from agent.researcher import ResearcherAgent
from agent.budgeter import BudgeterAgent
from agent.drafter import DrafterAgent
from agent.reviewer import ReviewerAgent

class GrantOrchestrator:
    def __init__(self, api_key: Optional[str] = None, provider: str = "Groq"):
        self.provider = provider
        if provider == "Groq":
            if Groq is None:
                raise ImportError("groq package not installed. Run: pip install groq")
            key = api_key or os.getenv("GROQ_API_KEY", "")
            self.client = Groq(api_key=key)
            self.model = "llama-3.3-70b-versatile"
        elif provider == "OpenAI":
            if OpenAI is None:
                raise ImportError("openai package not installed. Run: pip install openai")
            key = api_key or os.getenv("OPENAI_API_KEY", "")
            self.client = OpenAI(api_key=key)
            self.model = "gpt-4o"
        elif provider == "Google Gemini":
            if OpenAI is None:
                raise ImportError("openai package not installed. Run: pip install openai")
            key = api_key or os.getenv("GOOGLE_GEMINI_API_KEY", "")
            self.client = OpenAI(api_key=key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/")
            self.model = "gemini-2.5-flash"
        else:
             raise ValueError(f"Unknown provider: {provider}")

        self.researcher = ResearcherAgent(self.client, self.model)
        self.budgeter = BudgeterAgent(self.client, self.model)
        self.drafter = DrafterAgent(self.client, self.model)
        self.reviewer = ReviewerAgent(self.client, self.model)

    def run(
        self,
        topic: str,
        seed: int = 42,
        scenario: str = "default",
        on_state_change: Optional[Callable] = None,
        on_message: Optional[Callable] = None,
        stop_flag: Optional[Callable] = None,
    ) -> dict:

        random.seed(seed)
        sm = StateMachine()
        rm = RunManager(seed=seed, scenario=scenario)

        def _state(event: Event, note: str = ""):
            prev = sm.current_state
            sm.trigger(event, note)
            rm.log_state_transition(prev.value, event.value, sm.current_state.value, note)
            if on_state_change:
                on_state_change(sm.current_state.value, sm.to_dict())

        def _msg(role: str, content: str):
            rm.log_agent_message(role, content)
            if on_message:
                on_message(role, content)

        memory = GrantStateMemory(topic=topic)
        
        try:
            _state(Event.START, "Agent run started")
            _msg("user", f"Topic: {topic}")
            
            while sm.current_state != State.DONE:
                if stop_flag and stop_flag():
                    raise RuntimeError("Run stopped by user.")
                
                if sm.current_state == State.RESEARCHING:
                    memory, logs = self.researcher.run(memory)
                    for log in logs:
                        _msg(log["role"], log["content"])
                    _state(Event.RESEARCH_DONE, "Researcher complete")
                
                elif sm.current_state == State.BUDGETING:
                    memory, logs = self.budgeter.run(memory)
                    for log in logs:
                        _msg(log["role"], log["content"])
                    _state(Event.BUDGET_DONE, "Budgeter complete")
                
                elif sm.current_state == State.DRAFTING:
                    memory, logs = self.drafter.run(memory)
                    for log in logs:
                        _msg(log["role"], log["content"])
                    _state(Event.DRAFT_DONE, "Drafter complete")
                
                elif sm.current_state == State.REVIEWING:
                    memory, logs, is_approved = self.reviewer.run(memory)
                    for log in logs:
                        _msg(log["role"], log["content"])
                    
                    if is_approved:
                        _state(Event.APPROVE_DRAFT, "Reviewer approved draft")
                    else:
                        _state(Event.REVISE_DRAFT, "Reviewer requested revision")
                
                elif sm.current_state in [State.IDLE, State.ERROR]:
                    break
                
            metrics = {
                "initial_score": memory.initial_score,
                "improvement_score": memory.improvement_score,
                "revision_count": memory.revision_count,
                "total_budget": memory.total_budget,
                "doc_length_chars": len(memory.draft_content)
            }
            rm.finish(success=True, final_doc=memory.draft_content, metrics=metrics)
            return {
                "success": True,
                "final_doc": memory.draft_content,
                "metrics": metrics,
                "run_id": rm.run_id,
                "state": sm.to_dict(),
                "error": None,
                "memory": memory.model_dump()
            }
            
        except Exception as e:
            try:
                if sm.current_state not in (State.DONE, State.ERROR, State.IDLE):
                    sm.trigger(Event.ERROR_OCCURRED, str(e))
                    if on_state_change:
                        on_state_change(sm.current_state.value, sm.to_dict())
            except Exception:
                pass

            rm.finish(success=False, error=str(e))
            return {
                "success": False,
                "final_doc": "",
                "metrics": {},
                "run_id": rm.run_id,
                "state": sm.to_dict(),
                "error": str(e),
                "memory": memory.model_dump()
            }
