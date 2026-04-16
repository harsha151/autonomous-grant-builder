"""
Budgeter Agent: Estimates costs for research needs.
"""
import json
from typing import List, Dict, Any
from agent.base import GrantStateMemory, BudgetItem

class BudgeterAgent:
    def __init__(self, client: Any, model_name: str):
        self.client = client
        self.model_name = model_name

    def run(self, memory: GrantStateMemory) -> tuple[GrantStateMemory, List[Dict[str, str]]]:
        if not memory.research_needs:
            raise ValueError("No research needs found. Researcher must run before Budgeter.")

        needs_context = ""
        for idx, need in enumerate(memory.research_needs):
            needs_context += f"Need {idx+1}: {need.need_name}\nContext: {need.context}\n\n"
            
        prompt = f"""You are an expert Budget Estimator for Grant Proposals.
Your job is to estimate realistic costs for each of the identified research needs.

Given Research Needs:
{needs_context}

You MUST return a JSON object with two keys:
- "items": an array of objects, each containing:
    - "item_name" (string)
    - "estimated_cost" (number)
    - "justification" (string)
- "total_budget": (number, representing the sum of all estimated costs)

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
            {"role": "assistant_budgeter", "content": content}
        ]
        
        try:
            data = json.loads(content)
            items = data.get("items", [])
            memory.budget_items = []
            for item in items:
                memory.budget_items.append(BudgetItem(
                    item_name=item.get("item_name", "Unknown Item"),
                    estimated_cost=float(item.get("estimated_cost", 0.0)),
                    justification=item.get("justification", "No justification provided.")
                ))
            memory.total_budget = float(data.get("total_budget", 0.0))
        except Exception as e:
            raise RuntimeError(f"BudgeterAgent failed to parse JSON: {e}\nRaw Output: {content}")
            
        return memory, logs
