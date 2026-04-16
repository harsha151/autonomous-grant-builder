"""
Observability: JSONL logger + SQLite run storage.
Every run gets a unique Run ID. All events appended to JSONL.
"""

import json
import os
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from agent.schemas import RunRecord, AgentMessage, ToolCall


LOG_DIR = Path(os.getenv("LOG_DIR", "./logs"))
DB_PATH = Path(os.getenv("DB_PATH", "./grantbuilder.db"))

LOG_DIR.mkdir(parents=True, exist_ok=True)


# ──────────────────────────────────────────────────────────────────
# Database
# ──────────────────────────────────────────────────────────────────

def _get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS runs (
            run_id      TEXT PRIMARY KEY,
            seed        INTEGER,
            scenario    TEXT,
            success     INTEGER,
            error       TEXT,
            metrics_json TEXT,
            final_doc   TEXT,
            started_at  TEXT,
            finished_at TEXT,
            full_record TEXT
        )
    """)
    conn.commit()
    return conn


def save_run(record: RunRecord):
    conn = _get_conn()
    conn.execute("""
        INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?,?,?,?,?)
    """, (
        record.run_id, record.seed, record.scenario,
        int(record.success), record.error,
        json.dumps(record.metrics), record.final_doc,
        record.started_at, record.finished_at,
        record.model_dump_json(),
    ))
    conn.commit()
    conn.close()


def load_run(run_id: str) -> Optional[RunRecord]:
    conn = _get_conn()
    row = conn.execute("SELECT full_record FROM runs WHERE run_id=?", (run_id,)).fetchone()
    conn.close()
    if row:
        return RunRecord.from_json(row["full_record"])
    return None


def list_runs(limit: int = 50) -> list:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT run_id, seed, scenario, success, started_at FROM runs "
        "ORDER BY started_at DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ──────────────────────────────────────────────────────────────────
# JSONL Logger
# ──────────────────────────────────────────────────────────────────

def _jsonl_path(run_id: str) -> Path:
    return LOG_DIR / f"{run_id}.jsonl"


def log_event(run_id: str, event_type: str, payload: dict):
    entry = {
        "run_id": run_id,
        "event_type": event_type,
        "timestamp": datetime.utcnow().isoformat(),
        **payload,
    }
    with open(_jsonl_path(run_id), "a") as f:
        f.write(json.dumps(entry) + "\n")


def read_log(run_id: str) -> list:
    path = _jsonl_path(run_id)
    if not path.exists():
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


# ──────────────────────────────────────────────────────────────────
# Run Manager
# ──────────────────────────────────────────────────────────────────

class RunManager:
    def __init__(self, seed: int, scenario: str):
        self.run_id = str(uuid.uuid4())[:8]
        self.record = RunRecord(
            run_id=self.run_id,
            seed=seed,
            scenario=scenario,
            started_at=datetime.utcnow().isoformat(),
        )
        log_event(self.run_id, "run_started", {
            "seed": seed, "scenario": scenario,
        })

    def log_state_transition(self, prev: str, event: str, next_state: str, note: str = ""):
        entry = {"previous_state": prev, "event": event,
                 "next_state": next_state, "note": note,
                 "timestamp": datetime.utcnow().isoformat()}
        self.record.state_history.append(entry)
        log_event(self.run_id, "state_transition", entry)

    def log_agent_message(self, role: str, content: str):
        msg = AgentMessage(role=role, content=content,
                           timestamp=datetime.utcnow().isoformat())
        self.record.agent_messages.append(msg)
        log_event(self.run_id, "agent_message", {"role": role, "content": content[:500]})

    def log_tool_call(self, tool_call: ToolCall):
        self.record.tool_calls.append(tool_call)
        log_event(self.run_id, "tool_call", {
            "tool_name": tool_call.tool_name,
            "success": tool_call.success,
            "duration_ms": tool_call.duration_ms,
        })

    def finish(self, success: bool, final_doc: str = "", error: str = "", metrics: dict = {}):
        self.record.success = success
        self.record.final_doc = final_doc
        self.record.error = error
        self.record.metrics = metrics
        self.record.finished_at = datetime.utcnow().isoformat()
        save_run(self.record)
        log_event(self.run_id, "run_finished", {
            "success": success, "error": error, "metrics": metrics
        })
