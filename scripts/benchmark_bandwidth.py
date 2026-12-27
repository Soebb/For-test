"""Measure compressed archive transfer for a reproducible random sample."""
import argparse
import csv
import json
import random
import statistics
import time
from pathlib import Path
from subsceneapi import Archive

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--count", type=int, default=100)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--budget-mib", type=int, default=512)
    args = p.parse_args()
    a = Archive(max_decode_bytes=args.budget_mib * 1024**2)
    if not a.rows or args.count < 1:
        raise ValueError("Empty index or invalid count")
    rows = random.Random(args.seed).sample(a.rows, min(args.count, len(a.rows)))
    # Separate one-time archive header traffic from per-extraction traffic.
    a._init()
    header_bytes = a._remote.downloaded
    results = []
    for row in rows:
        before = a._remote.downloaded
        start = time.monotonic()
        error = ""
        try:
            a.extract(row["name"])
        except Exception as exc:
            error = str(exc)
        transferred = a._remote.downloaded - before
        results.append({"name": row["name"], "bytes": transferred,
                        "seconds": round(time.monotonic()-start, 3), "error": error})
        print(json.dumps(results[-1], ensure_ascii=True), flush=True)
    good = sorted(r["bytes"] for r in results if not r["error"])
    summary = {"sample": len(rows), "success": len(good), "failed": len(rows)-len(good),
               "seed": args.seed, "budget_mib": args.budget_mib,
               "header_bytes": header_bytes,
               "total_extraction_bytes": sum(r["bytes"] for r in results)}
    if good:
        summary.update(min_bytes=min(good), max_bytes=max(good),
                       mean_bytes=statistics.mean(good), median_bytes=statistics.median(good),
                       p95_bytes=good[min(len(good)-1, (95*len(good)+99)//100-1)])
    Path("bandwidth-report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with open("bandwidth-samples.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["name", "bytes", "seconds", "error"])
        w.writeheader()
        w.writerows(results)
    print(json.dumps(summary, indent=2), flush=True)
    import os
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("## Bandwidth benchmark (bytes)\n\n```json\n" + json.dumps(summary, indent=2) + "\n```\n")

if __name__ == "__main__":
    main()
