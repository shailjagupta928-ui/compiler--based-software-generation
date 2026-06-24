"""
Runs the full dataset through the pipeline and prints metrics:
success rate, retries per request, failure types, latency.

Usage: python -m eval.run_eval
"""

from __future__ import annotations
import json
import sys
import time
from collections import Counter

sys.path.append(".")  # allow running from repo root

from eval.dataset import ALL_PROMPTS
from pipeline.orchestrator import Pipeline


def main():
    pipeline = Pipeline()
    rows = []

    for item in ALL_PROMPTS:
        prompt, category = item["prompt"], item["category"]
        start = time.time()
        try:
            result = pipeline.run(prompt)
            ok = result.success
            total_retries = sum(result.retries_per_stage.values())
            failure_codes = [i.code for i in result.issues if i.severity == "error"]
        except Exception as e:  # noqa: BLE001 - eval harness must never crash on one bad prompt
            ok = False
            total_retries = -1
            failure_codes = [f"EXCEPTION:{type(e).__name__}"]
        elapsed_ms = int((time.time() - start) * 1000)

        rows.append({
            "prompt": prompt[:60],
            "category": category,
            "success": ok,
            "retries": total_retries,
            "failure_codes": failure_codes,
            "latency_ms": elapsed_ms,
        })
        print(f"[{category:4}] success={ok!s:5} retries={total_retries:3} latency={elapsed_ms:5}ms :: {prompt[:60]}")

    # ---- aggregate metrics ----
    total = len(rows)
    successes = sum(r["success"] for r in rows)
    success_rate = successes / total if total else 0.0
    avg_retries = sum(r["retries"] for r in rows if r["retries"] >= 0) / max(total, 1)
    avg_latency = sum(r["latency_ms"] for r in rows) / max(total, 1)

    by_category = {}
    for cat in ("real", "edge"):
        cat_rows = [r for r in rows if r["category"] == cat]
        cat_n = len(cat_rows)
        cat_success = sum(r["success"] for r in cat_rows)
        by_category[cat] = {
            "n": cat_n,
            "success_rate": cat_success / cat_n if cat_n else 0.0,
            "avg_latency_ms": sum(r["latency_ms"] for r in cat_rows) / cat_n if cat_n else 0.0,
        }

    failure_counter = Counter()
    for r in rows:
        for code in r["failure_codes"]:
            failure_counter[code] += 1

    summary = {
        "total_prompts": total,
        "overall_success_rate": round(success_rate, 3),
        "avg_retries_per_request": round(avg_retries, 2),
        "avg_latency_ms": round(avg_latency, 1),
        "by_category": by_category,
        "failure_type_breakdown": dict(failure_counter),
    }

    print("\n==== SUMMARY ====")
    print(json.dumps(summary, indent=2))

    with open("eval/results.json", "w") as f:
        json.dump({"rows": rows, "summary": summary}, f, indent=2)
    print("\nFull results written to eval/results.json")


if __name__ == "__main__":
    main()