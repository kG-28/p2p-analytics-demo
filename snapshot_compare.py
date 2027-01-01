"""Compare two synthetic P2P exception snapshots; no real payment decisions."""
from __future__ import annotations

import argparse
import json
from contextlib import closing
from demo import build_demo, extract_report, date_arg


def compare(before: dict, after: dict) -> dict:
    """Match exception rows by invoice line key, retaining changed flag sets."""
    if before["as_of"] >= after["as_of"]:
        raise ValueError("second snapshot must be later than first")
    if before["currency"] != after["currency"]:
        raise ValueError("snapshots must use the same currency")

    def index(report):
        return {(row["invoice_id"], row["invoice_line_no"]): row
                for row in report["exceptions"]}

    old, new = index(before), index(after)
    changes = []
    for key in sorted(old.keys() | new.keys()):
        prev, current = old.get(key), new.get(key)
        prev_flags = prev["flags"] if prev else []
        curr_flags = current["flags"] if current else []
        if prev is None:
            state = "NEWLY_FLAGGED"
        elif current is None:
            state = "NO_LONGER_FLAGGED"
        elif set(prev_flags) != set(curr_flags):
            state = "FLAGS_CHANGED"
        else:
            state = "STILL_FLAGGED"
        changes.append({
            "invoice_id": key[0], "invoice_line_no": key[1],
            "state": state, "prior_flags": prev_flags,
            "current_flags": curr_flags,
            "prior_flagged_value_cents": prev["invoice_value_cents"] if prev else 0,
            "current_flagged_value_cents": current["invoice_value_cents"] if current else 0,
        })
    return {
        "before": before["as_of"], "after": after["as_of"],
        "currency": before["currency"],
        "data_source": "deterministic synthetic snapshot comparison",
        "before_exception_lines": len(old), "after_exception_lines": len(new),
        "before_flagged_value_cents": sum(r["invoice_value_cents"] for r in old.values()),
        "after_flagged_value_cents": sum(r["invoice_value_cents"] for r in new.values()),
        "changes": changes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=date_arg, default="2026-12-27")
    parser.add_argument("--after", type=date_arg, default="2026-12-29")
    args = parser.parse_args()
    try:
        with closing(build_demo(args.before)) as left, closing(build_demo(args.after)) as right:
            result = compare(extract_report(left), extract_report(right))
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
