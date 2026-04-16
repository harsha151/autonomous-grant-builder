# Autonomous Grant Proposal Builder: Architecture Document

## Objective
Build a structured multi-agent system that autonomously drafts a grant proposal with review cycles based on a given topic, mimicking a "Research → Budget → Draft → Critique → Revise" pipeline. 

## System Components

1. **State Machine (`state/machine.py`)**: 
   A deterministic, explicit finite-state manager. Prevents ad-hoc hallucinated flows by explicitly enforcing allowable transitions: `IDLE -> RESEARCHING -> BUDGETING -> DRAFTING ↔ REVIEWING -> DONE`.

2. **Run Logger Engine (`observability/logger.py`)**: 
   Persists event logs via a JSONL file and stores historical run metrics into a SQLite database (`codedocgen.db`) assigned to unique Run IDs for transparency and reproducibility.

3. **Section Memory (`agent/base.py`)**: 
   A robust, strictly structured JSON transport layer implemented with dataclasses/Pydantic schemas (`GrantStateMemory`, `ResearchNeed`, `BudgetItem`). Avoids unstructured context loss as multiple agents interact sequentially.

## Multi-Agent Protocol

- **Researcher Agent**: Given the topic, scours internal context and identifies discrete, achievable project objectives & needs. Parses response as structured JSON.
- **Budgeter Agent**: Ingests objectives/needs. Acts as a cost estimation module mapping objectives to individual budget lines and sums up the budget. Outputs as JSON.
- **Drafter Agent**: Gathers unstructured topic, Research Needs, and the Budget constraint and strings them together into a professional, cohesive document. Handles feedback incorporation during Revisions.
- **Reviewer Agent (Evaluator)**: Applies a strictly defined rubric (Clarity, Feasibility, Budget Justification, Impact). Evaluates intermediate Drafts out of 40 total points, generating an "Improvement Score." Triggers the `REVISE_DRAFT` event if the threshold is not met.

## UI Dashboard (`app.py`)
Streamlit-based user-interface satisfying non-negotiables:
- **Agent interaction Panel**: Shows dialogue specifically attributed to each individual agent sub-role (User vs System vs Researcher vs Budgeter).
- **State Transition Dashboard**: Real-time rendering of workflow status.
- **Metrics Dashboard**: Highlights Rubric Delta (Initial vs Final score), Words Generated, total estimated budget.
- **Run Controls**: Start, Stop, and Fixed Seed parameters to ensure execution reproducibility.
