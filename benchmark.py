"""Compare configurations using the same synthetic failure fixtures."""
import json
import math
import time
from pathlib import Path
from fixtures import make_case

ROOT = Path(__file__).parent
CONFIGS = {"Baseline": (None, None), "A": ("rule", "retry"),
           "B": ("rule", "correct_arguments"), "C": ("independent", "retry"),
           "D": ("independent", "correct_arguments"), "E": ("independent", "fallback")}


def benchmark(cases, validation, recovery):
    durations, correct, checked, rejected, attempts = [], 0, 0, 0, 0
    for case in cases:
        agent, calls, release = make_case(case, validation, recovery)
        try:
            start = time.perf_counter()
            result = agent.run(case["request"])
            durations.append(time.perf_counter() - start)
            expected = case["expected_result"]
            correct += bool(result["ok"] and type(result["result"]) is type(expected) and result["result"] == expected)
            attempts = max(attempts, agent.last_attempts)
            for _, _, value, accepted in agent.observations if validation else []:
                if type(value) is type(expected) and value == expected:
                    checked += 1
                    rejected += not accepted
        finally:
            release.set()
    return {"requests": len(cases), "correct": correct, "task_success_pct": 100 * correct / len(cases),
            "correct_responses_evaluated": checked, "correct_responses_rejected": rejected,
            "false_rejection_pct": 100 * rejected / checked if checked else None,
            "p95_seconds": sorted(durations)[math.ceil(.95 * len(durations)) - 1], "max_recovery_attempts": attempts}


def main():
    cases = json.loads((ROOT / "test_cases.json").read_text())
    results = {}
    print("Config    Correct   Success   False reject   P95 seconds   Max retries   Meets targets")
    for name, (validation, recovery) in CONFIGS.items():
        row = benchmark(cases, validation, recovery)
        rate = row["false_rejection_pct"]
        row["meets_constraints"] = (row["task_success_pct"] >= 90 and rate is not None and rate <= 5
                                    and row["p95_seconds"] <= 2 and row["max_recovery_attempts"] <= 3)
        results[name] = {"validation": validation, "recovery": recovery, **row}
        false = "N/A" if rate is None else f"{rate:.1f}%"
        print(f"{name:9} {row['correct']:2}/{row['requests']:<6} {row['task_success_pct']:6.1f}%   {false:12} {row['p95_seconds']:11.6f} {row['max_recovery_attempts']:13}   {row['meets_constraints']}")
    (ROOT / "benchmark_results.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
