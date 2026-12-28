"""Inspect reset spacing for the three historical budget failures (no archive payload)."""
import json
from subsceneapi import Archive
from subsceneapi.core import load_json

TARGETS = [
    "wake-of-death",
    "windtalkers",
    "women-on-the-verge",
]

def main():
    a = Archive()
    blocks = {b["block"]: b for b in load_json(a.map_url)["blocks"]}
    report = []
    for suffix in TARGETS:
        language = {"wake-of-death": "arabic", "windtalkers": "greek", "women-on-the-verge": "english"}[suffix]
        from subsceneapi.core import detect_language
        matches = [r for r in a.rows if suffix in r["name"].lower() and detect_language(r["name"]) == language]
        if len(matches) != 1:
            report.append({"target": suffix, "matches": len(matches), "candidates": [r["name"] for r in matches]})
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
