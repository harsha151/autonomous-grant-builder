"""
Evaluation Runner: Executes baseline (single-agent) against scenarios.
"""
import time
from typing import Dict, Any

from agent.orchestrator import GrantOrchestrator
from agent.base import GrantStateMemory
from observability.logger import RunManager

def run_baseline(scenario: dict) -> dict:
    """
    Simulates a Single-Agent baseline (Drafter only, no research/budgeting cycles).
    Useful to compare against the full multi-agent performance.
    """
    topic = scenario["topic"]
    
    orch = GrantOrchestrator()
    prompt = f"Write a complete, professional, grant proposal for: {topic}. Include Executive Summary, Introduction, Objectives, Budget. Return ONLY the markdown draft."
    
    t0 = time.time()
    try:
        res = orch.client.chat.completions.create(
            model=orch.model,
            messages=[{"role": "user", "content": prompt}]
        )
        draft = res.choices[0].message.content
        duration = (time.time() - t0) * 1000
        
        # Grade it with reviewer
        mem = GrantStateMemory(topic=topic, draft_content=draft)
        mem, _, _ = orch.reviewer.run(mem)
        
        score = mem.improvement_score
        
        return {
            "parse_success": True,
            "duration_ms": int(duration),
            "doc_content": draft,
            "final_score": score,
            "word_count": len(draft.split())
        }
        
    except Exception as e:
        return {
            "parse_success": False,
            "error_message": str(e)
        }

def generate_report(results: dict) -> str:
    lines = ["# Evaluation Report\n"]
    lines.append("| Scenario | Baseline Score | Duration (ms) | Word Count | Status |")
    lines.append("|----------|----------------|---------------|------------|--------|")
    
    avg_score = 0
    success_count = 0
    total = len(results)
    
    for name, r in results.items():
        status = "✅ PASS" if r.get("parse_success") else "❌ FAIL"
        score = r.get("final_score", 0)
        dur = r.get("duration_ms", 0)
        wc = r.get("word_count", 0)
        if r.get("parse_success"):
            success_count += 1
            avg_score += score
            
        lines.append(f"| {name} | {score}/40 | {dur} | {wc} | {status} |")
        
    avg = avg_score / max(1, success_count)
    lines.append(f"\n**Total Scenarios:** {total}")
    lines.append(f"**Success Rate:** {(success_count/max(1, total))*100:.1f}%")
    lines.append(f"**Average Baseline Score:** {avg:.1f}/40")
    
    return "\n".join(lines)
