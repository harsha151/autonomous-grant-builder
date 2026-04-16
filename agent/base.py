"""
Base Agent classes and Shared Data Structures for Grant Proposal Builder.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

# ──────────────────────────────────────────────────────────────────
# Data Structures (Section Memory + Cost Module structures)
# ──────────────────────────────────────────────────────────────────

class ResearchNeed(BaseModel):
    need_name: str
    context: str

class BudgetItem(BaseModel):
    item_name: str
    estimated_cost: float
    justification: str

class RubricScores(BaseModel):
    clarity: int = Field(default=0, ge=0, le=10, description="Score out of 10 for clarity.")
    feasibility: int = Field(default=0, ge=0, le=10, description="Score out of 10 for feasibility.")
    budget_justification: int = Field(default=0, ge=0, le=10, description="Score out of 10 for budget justification.")
    impact: int = Field(default=0, ge=0, le=10, description="Score out of 10 for expected impact.")

class GrantStateMemory(BaseModel):
    topic: str = ""
    research_needs: List[ResearchNeed] = []
    budget_items: List[BudgetItem] = []
    total_budget: float = 0.0
    draft_content: str = ""
    reviewer_feedback: str = ""
    rubric_scores: Optional[RubricScores] = None
    initial_score: float = 0.0
    improvement_score: float = 0.0  # Sum of rubric scores
    revision_count: int = 0
