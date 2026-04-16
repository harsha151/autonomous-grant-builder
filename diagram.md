# Agent Interaction Diagram

```mermaid
stateDiagram-v2
    [*] --> RESEARCHING: START (Provide Topic)
    
    state "Researcher Agent" as R
    state "Budgeter Agent" as B
    state "Drafter Agent" as D
    state "Reviewer Agent" as Rev
    
    RESEARCHING --> R: Analyze Needs
    R --> BUDGETING: RESEARCH_DONE (outputs Needs Array)
    
    BUDGETING --> B: Estimate Costs
    B --> DRAFTING: BUDGET_DONE (outputs Cost Module)
    
    DRAFTING --> D: Synthesize & Organize
    D --> REVIEWING: DRAFT_DONE (outputs Markdown Draft)
    
    REVIEWING --> Rev: Critique Draft against Rubric
    Rev --> DRAFTING: REVISE_DRAFT (Score < Threshold)
    Rev --> DONE: APPROVE_DRAFT (Score >= Threshold or revisions maxed)
    
    DONE --> [*]
```
