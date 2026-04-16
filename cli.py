"""
CLI Runner — Run the Grant Proposal Agent from command line.
Usage:
  python cli.py --topic "AI for Ocean Cleanup" --seed 42
  python cli.py --eval   (run all 10 evaluation baseline scenarios)
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

import argparse
from evaluation.scenarios import SCENARIOS, get_scenario_by_name
from evaluation.runner import generate_report, run_baseline
from agent.orchestrator import GrantOrchestrator

def main():
    parser = argparse.ArgumentParser(description="Grant Proposal Builder CLI")
    parser.add_argument("--topic",    help="Grant Topic")
    parser.add_argument("--seed",     type=int, default=42)
    parser.add_argument("--scenario", help="Run a named scenario")
    parser.add_argument("--eval",     action="store_true", help="Run all 10 baseline evaluation scenarios")
    parser.add_argument("--output",   help="Write documentation to this file")
    args = parser.parse_args()

    if args.eval:
        print("Running all 10 baseline scenarios...\n")
        results = {}
        for i, scenario in enumerate(SCENARIOS):
            print(f"[{i+1}/10] {scenario['name']}...", end=" ", flush=True)
            r = run_baseline(scenario)
            results[scenario["name"]] = r
            status = "✅" if r.get("parse_success") else "❌"
            print(f"{status} ({r.get('duration_ms', '?')}ms)")
        report = generate_report(results)
        print("\n" + report)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(report)
            print(f"\nReport saved to {args.output}")
        return

    topic = ""
    if args.scenario:
        sc = get_scenario_by_name(args.scenario)
        if not sc:
            names = [s["name"] for s in SCENARIOS]
            print(f"Unknown scenario. Available: {', '.join(names)}")
            sys.exit(1)
        topic = sc["topic"]
    elif args.topic:
        topic = args.topic
    else:
        print("No topic specified. Using built-in example...\n")
        topic = SCENARIOS[0]["topic"]

    print(f"Running Multi-Agent Orchestrator for topic: {topic}")
    
    orch = GrantOrchestrator()
    result = orch.run(topic=topic, seed=args.seed)

    if result["success"]:
        doc_content = result["final_doc"]
        print("\n" + "="*60)
        print("GENERATED DOCUMENTATION:")
        print("="*60)
        print(doc_content[:1500])
        if len(doc_content) > 1500:
            print(f"... ({len(doc_content)} total chars)")

        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(doc_content)
            print(f"\n✅ Proposal saved to {args.output}")
            
        print("\nMETRICS:")
        print(result["metrics"])
    else:
        print(f"Run Error: {result['error']}")

if __name__ == "__main__":
    main()
