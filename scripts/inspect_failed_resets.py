"""Inspect reset spacing for the three historical budget failures (no archive payload)."""
import json
from subsceneapi import Archive
from subsceneapi.core import load_json

TARGETS = [
    "city-of-angels_czech-4047.srt",
    "latter-days_french-42531.srt",
    "identity_hungarian-27820.sub",
]

def main():
    a = Archive()
    blocks = {b["block"]: b for b in load_json(a.map_url)["blocks"]}
    report = []
    for suffix in TARGETS:
        matches = [r for r in a.rows if r["name"].endswith("/" + suffix)]
        if len(matches) != 1:
            report.append({"target": suffix, "matches": len(matches)})
            continue
        r = matches[0]
        b = blocks.get(r["block"], {})
        resets = sorted(b.get("resets", []), key=lambda x: x["unpacked"])
        prev = {"packed": 0, "unpacked": 0}
        following = None
        for reset in resets:
            if reset["unpacked"] <= r["offset_uncompressed"]:
                prev = reset
            else:
                following = reset
                break
        item = {"name": r["name"], "block": r["block"],
                "subtitle_size": r["size"], "offset_uncompressed": r["offset_uncompressed"],
                "reset_count": len(resets), "previous_reset": prev,
                "next_reset": following,
                "unpacked_distance_from_reset": r["offset_uncompressed"]-prev["unpacked"],
                "compressed_upper_bound_to_block_end": r["block_packed"]-prev["packed"],
                "map_present": bool(b)}
        if following:
            item["reset_gap_packed"] = following["packed"]-prev["packed"]
            item["reset_gap_unpacked"] = following["unpacked"]-prev["unpacked"]
        report.append(item)
    print(json.dumps(report, indent=2))
    import os
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("## Historical failures: reset diagnostics\n\n```json\n"+json.dumps(report, indent=2)+"\n```\n")

if __name__ == "__main__":
    main()
