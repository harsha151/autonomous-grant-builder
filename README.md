# Code Documentation Generator
**Agentic AI Project — 2-Week Track**

An agentic application that automatically generates structured documentation from source code using Claude AI as the orchestrator with dedicated parsing and documentation tools.

---

## Architecture

```
User Input (code)
       │
       ▼
  ┌─────────────┐
  │ DocAgent    │  ← Claude claude-sonnet-4-20250514 (Orchestrator)
  │ (Orchestrator)│
  └──────┬──────┘
         │ calls
    ┌────┴────────────────────┐
    │                         │
    ▼                         ▼
┌────────────┐     ┌──────────────────────┐
│ parse_code │     │ generate_documentation│
│   Tool     │     │       Tool            │
└────────────┘     └──────────────────────┘
    Python AST          Markdown/JSON/HTML
    JS/Java regex       Pydantic validated
```

### State Machine
```
IDLE → PARSING → ANALYZING → GENERATING → DONE
                                              ↑
                          ERROR ─────────────┘
                            ↑
              Any state can transition to ERROR
```

---

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your API key
```bash
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY=your_key_here
```

### 3. Run the Streamlit UI
```bash
streamlit run app.py
# Open http://localhost:8501
```

### 4. Running Locally on Windows
If you downloaded the code directly to your PC, open PowerShell and run these specific commands to navigate to the correct folder and launch the web interface:
```powershell
cd C:\Users\harsh\Downloads\files
python -m streamlit run app.py
```

Or use the setup script:
```bash
chmod +x run.sh && ./run.sh
```

---

## CLI Usage (No UI needed)

```bash
# Run with a built-in test scenario (no API key needed)
python cli.py --scenario python_simple_functions

# Run on your own code file (no API key needed for tools-only mode)
python cli.py --code myfile.py --language python --format markdown --output docs.md

# Run all 10 evaluation scenarios
python cli.py --eval --output eval_report.md
```

---

## Project Structure

```
codedocgen/
├── app.py                    # Streamlit UI (main entrypoint)
├── cli.py                    # CLI runner
├── requirements.txt
├── run.sh                    # Setup + run script
├── .env.example
│
├── agent/
│   ├── agent.py              # DocAgent: Claude orchestrator + guardrails
│   └── schemas.py            # Pydantic schemas for all I/O
│
├── state/
│   └── machine.py            # State machine (IDLE→PARSING→ANALYZING→GENERATING→DONE)
│
├── tools/
│   ├── code_parser.py        # parse_code tool (AST + regex)
│   └── doc_generator.py      # generate_documentation tool
│
├── observability/
│   └── logger.py             # JSONL logs + SQLite run storage
│
└── evaluation/
    ├── scenarios.py           # 10 test scenarios with seeds
    └── runner.py              # Baseline runner + report generator
```

---

## Required Technical Components (from Guidelines)

| Requirement | Implementation |
|-------------|---------------|
| Explicit state machine | `state/machine.py` — 5 states, logged transitions |
| Run ID per execution | `observability/logger.py` — UUID-based run IDs |
| JSONL logging | `logs/<run_id>.jsonl` — every event logged |
| Reproducibility | `seed` parameter seeds `random`, same seed = same flow |
| Min. 3 metrics | Coverage %, Schema Validity %, Parse Success, Steps |
| 10 test scenarios | `evaluation/scenarios.py` |
| Baseline comparison | `evaluation/runner.py` — direct tool pipeline |
| UI: state machine | Streamlit state panel with transition log |
| UI: tool I/O | Tool Call Inspector with JSON input/output |
| UI: metrics dashboard | 4 metric cards + 3 extra metrics |
| UI: run controls | Start / Stop / Reset / Seed input |
| Tool allowlist | `TOOL_ALLOWLIST` in `tools/__init__.py` |
| Max steps guardrail | `MAX_STEPS=10` (env configurable) |
| Timeout on tools | `TOOL_TIMEOUT=30` (env configurable) |
| Output schema validation | Pydantic v2 on all tool I/O |
| Human override | Stop button in UI + `stop_flag` callback |
| No paid services | Local Python only; Claude API only external call |

---

## Guardrails

- **Tool Allowlist**: Agent can ONLY call `parse_code` and `generate_documentation`
- **Max Steps**: Hard limit of 10 steps per run (configurable via `MAX_STEPS` env var)
- **Timeouts**: 30-second timeout on each tool call (configurable via `TOOL_TIMEOUT`)
- **Schema Validation**: All tool inputs and outputs validated with Pydantic v2
- **Human Override**: Stop button always visible; agent checks stop flag between steps

---

## Supported Languages

| Language | Parser | Features |
|----------|--------|---------|
| Python | `ast` module | Functions, classes, type hints, docstrings, decorators, async |
| JavaScript | Regex heuristics | Functions, arrow functions, classes, imports |
| Java | Regex heuristics | Methods, classes, return types, parameters |

---

## Output Formats

- **Markdown** — Clean GitHub-flavored Markdown with headings, code blocks, parameter tables
- **JSON** — Full structured JSON (Pydantic model dump)
- **HTML** — Self-contained HTML page with teal/dark styling

---

## Evaluation

10 test scenarios covering:
1. Python simple functions (with docstrings)
2. Python class with methods
3. Python functions WITHOUT docstrings (coverage test)
4. Python async functions
5. JavaScript functions
6. JavaScript ES6 class
7. Complex Python class with decorators
8. **Edge case**: Python syntax error (graceful handling)
9. **Edge case**: Empty Python file
10. Multi-class Python module

Each scenario has a fixed seed for reproducibility and expected outcomes for validation.

---

## Demo Script (5–7 min)

1. Show architecture diagram in README
2. Open Streamlit UI, select scenario `python_multiclass_module`, seed=42, click **Start**
3. Watch State Machine panel: IDLE → PARSING → ANALYZING → GENERATING → DONE
4. Show Tool Call Inspector: parse_code input/output, then generate_documentation
5. Show final Markdown documentation in output panel
6. Click **Reset**, enter seed=42 again → identical output proves reproducibility
7. Select scenario `python_syntax_error` → show graceful ERROR state handling
