"""
Researcher Agent: Gathers context and objectives based on the topic.
"""
import json
from typing import List, Dict, Any
from agent.base import GrantStateMemory, ResearchNeed

class ResearcherAgent:
    def __init__(self, client: Any, model_name: str):
        self.client = client
        self.model_name = model_name

    def run(self, memory: GrantStateMemory) -> tuple[GrantStateMemory, List[Dict[str, str]]]:
        """
        Runs the researcher step.
        Returns updated memory and list of new message logs.
        """
        prompt = f"""You are an expert Grant Researcher.
Your job is to analyze the following grant topic and identify 3 to 5 specific research needs or objectives.
Provide a clear literature context or explanation for each.

Grant Topic: {memory.topic}

You MUST return a JSON object with a single key "needs" which contains an array of objects.
Each object must have the fields:
- "need_name" (string)
- "context" (string)

Return ONLY valid JSON.
"""
        messages = [{"role": "system", "content": prompt}]
        
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.3
            )
            content = response.choices[0].message.content
        except Exception as e:
            # Fallback for models or providers that don't support response_format="json_object"
            messages.append({"role": "user", "content": "Return the structured JSON output."})
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=0.3
            )
            content = response.choices[0].message.content
            # Strip markdown json blocks if present
            content = content.replace("```json", "").replace("```", "").strip()

        logs = [
            {"role": "system", "content": prompt},
            {"role": "assistant_researcher", "content": content}
        ]
        
        try:
            data = json.loads(content)
            needs = data.get("needs", [])
            for item in needs:
                memory.research_needs.append(ResearchNeed(
                    need_name=item.get("need_name", "Unknown Need"),
                    context=item.get("context", "No context provided.")
                ))
        except Exception as e:
            # Re-raise to trigger ERROR state in orchestrator
            raise RuntimeError(f"ResearcherAgent failed to parse JSON: {e}\nRaw Output: {content}")
            
        return memory, logs
