"""
Reviewer Agent: Critiques the draft using a rubric and generates an improvement score.
"""
import json
from typing import List, Dict, Any
from agent.base import GrantStateMemory, RubricScores

class ReviewerAgent:
    def __init__(self, client: Any, model_name: str):
        self.client = client
        self.model_name = model_name

    def run(self, memory: GrantStateMemory) -> tuple[GrantStateMemory, List[Dict[str, str]], bool]:
        """
        Returns (memory, logs, is_approved).
        """
        if not memory.draft_content:
            raise ValueError("No draft found to review.")

        prompt = f"""You are an expert Grant Proposal Evaluator.
Critique the following grant proposal draft based on a rubric.

Draft:
---
{memory.draft_content}
---

Evaluate assigning a score out of 10 for each of the following properties:
1. clarity
2. feasibility
3. budget_justification
4. impact

Calculate the total valid JSON object matching this schema:
{{
    "clarity": (integer 0-10),
    "feasibility": (integer 0-10),
    "budget_justification": (integer 0-10),
    "impact": (integer 0-10),
    "feedback": (string: constructive criticism for improvement)
}}

Return ONLY valid JSON.
"""
        messages = [{"role": "system", "content": prompt}]
        
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.2
            )
            content = response.choices[0].message.content
        except Exception:
            messages.append({"role": "user", "content": "Return the structured JSON output."})
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=0.2
            )
            content = response.choices[0].message.content
            content = content.replace("```json", "").replace("```", "").strip()

        logs = [
            {"role": "system", "content": prompt},
            {"role": "assistant_reviewer", "content": content}
        ]
        
        try:
            data = json.loads(content)
            clarity = int(data.get("clarity", 0))
            feasibility = int(data.get("feasibility", 0))
            budget_justification = int(data.get("budget_justification", 0))
            impact = int(data.get("impact", 0))
            feedback = data.get("feedback", "")
            
            total_score = clarity + feasibility + budget_justification + impact
            
            memory.rubric_scores = RubricScores(
                clarity=clarity,
                feasibility=feasibility,
                budget_justification=budget_justification,
                impact=impact
            )
            
            # The first time it gets a score, save it as initial_score
            if memory.revision_count == 0:
                memory.initial_score = total_score
                
            memory.improvement_score = total_score
            memory.reviewer_feedback = feedback
            
            # Approve if score is >= 32 out of 40, or if we have revised enough times
            is_approved = (total_score >= 32) or (memory.revision_count >= 2)
            
        except Exception as e:
            raise RuntimeError(f"ReviewerAgent failed to parse JSON: {e}\nRaw Output: {content}")
            
        return memory, logs, is_approved
