"""
Drafter Agent: Synthesizes draft from topic, needs, budget, and reviewer feedback.
"""
from typing import List, Dict, Any
from agent.base import GrantStateMemory

class DrafterAgent:
    def __init__(self, client: Any, model_name: str):
        self.client = client
        self.model_name = model_name

    def run(self, memory: GrantStateMemory) -> tuple[GrantStateMemory, List[Dict[str, str]]]:
        if not memory.research_needs or not memory.budget_items:
            raise ValueError("Drafting requires both research needs and a budget.")

        needs_bullets = "\n".join([f"- **{n.need_name}**: {n.context}" for n in memory.research_needs])
        budget_bullets = "\n".join([f"- **{b.item_name}** (${b.estimated_cost}): {b.justification}" for b in memory.budget_items])

        history_context = ""
        if memory.reviewer_feedback:
            memory.revision_count += 1
            history_context = f"""
You are revising a previous draft. Here is the reviewer's feedback on the previous draft:
---
{memory.reviewer_feedback}
---
Please strongly consider this feedback to improve the new draft.
"""

        prompt = f"""You are an expert Grant Proposal Writer.
Write a comprehensive, professional, and convincing grant proposal draft.

Topic: {memory.topic}

Research Objectives & Needs:
{needs_bullets}

Budget Justification (Total: ${memory.total_budget}):
{budget_bullets}
{history_context}

The proposal should include the following sections:
1. Executive Summary
2. Problem Statement & Research Context
3. Proposed Objectives
4. Budget Narrative

Do NOT return JSON. Return markdown text representing the grant proposal draft.
"""
        messages = [{"role": "system", "content": prompt}]
        
        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=0.5
        )
        content = response.choices[0].message.content

        logs = [
            {"role": "system", "content": prompt},
            {"role": "assistant_drafter", "content": content}
        ]
        
        memory.draft_content = content.strip()
        
        return memory, logs
