"""
Schemas for Grant Proposal Builder run observability.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Any
import json

# ─── Run / Observability ─────────────────────────────────────────

@dataclass
class ToolCall:
    tool_name: str
    input: Any
    output: Any
    duration_ms: float
    success: bool
    error: Optional[str] = None
    timestamp: str = ""

    def model_dump(self) -> dict:
        return {
            "tool_name": self.tool_name,
            "input": self.input,
            "output": self.output,
            "duration_ms": self.duration_ms,
            "success": self.success,
            "error": self.error,
            "timestamp": self.timestamp,
        }


@dataclass
class AgentMessage:
    role: str
    content: str
    timestamp: str = ""

    def model_dump(self) -> dict:
        return {"role": self.role, "content": self.content, "timestamp": self.timestamp}


@dataclass
class RunRecord:
    run_id: str
    seed: int
    scenario: str
    state_history: List[dict] = field(default_factory=list)
    agent_messages: List[AgentMessage] = field(default_factory=list)
    tool_calls: List[ToolCall] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    final_doc: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    started_at: str = ""
    finished_at: str = ""

    def model_dump_json(self) -> str:
        d = {
            "run_id": self.run_id, "seed": self.seed, "scenario": self.scenario,
            "state_history": self.state_history,
            "agent_messages": [m.model_dump() for m in self.agent_messages],
            "tool_calls": [t.model_dump() for t in self.tool_calls],
            "metrics": self.metrics, "final_doc": self.final_doc,
            "success": self.success, "error": self.error,
            "started_at": self.started_at, "finished_at": self.finished_at,
        }
        return json.dumps(d)

    @classmethod
    def from_json(cls, s: str) -> "RunRecord":
        d = json.loads(s)
        msgs = [AgentMessage(**m) for m in d.get("agent_messages", [])]
        tcs = [ToolCall(**t) for t in d.get("tool_calls", [])]
        return cls(
            run_id=d["run_id"], seed=d["seed"], scenario=d["scenario"],
            state_history=d.get("state_history", []),
            agent_messages=msgs, tool_calls=tcs,
            metrics=d.get("metrics", {}), final_doc=d.get("final_doc"),
            success=d.get("success", False), error=d.get("error"),
            started_at=d.get("started_at", ""), finished_at=d.get("finished_at", ""),
        )
