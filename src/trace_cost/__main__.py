"""CLI: print a cost summary for a JSONL trace file.

Usage:
    python3 -m trace_cost PATH [--by model|lane|step]
"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> None:
    import argparse

    parser = argparse.ArgumentParser(
        prog="trace-cost",
        description="Compute cost totals from an agent JSONL trace.",
    )
    parser.add_argument("path", help="JSONL file to analyse")
    parser.add_argument(
        "--by",
        choices=["model", "lane", "step"],
        help="print a breakdown table by this dimension",
    )
    args = parser.parse_args(argv)

    from . import TraceCostError, cost_report, load_jsonl

    try:
        events = load_jsonl(args.path)
    except TraceCostError as e:
        print(f"trace-cost: {e}", file=sys.stderr)
        sys.exit(1)

    report = cost_report(events)

    print(f"total:     ${report.total_usd:.6f}")
    print(f"events:    {report.event_count} ({report.zero_cost_events} without cost)")
    if report.tokens_in or report.tokens_out:
        print(f"tokens in: {report.tokens_in:,}")
        print(f"tokens out:{report.tokens_out:,}")

    breakdown: dict[str, float] = {}
    if args.by == "model":
        breakdown = report.by_model
    elif args.by == "lane":
        breakdown = report.by_lane
    elif args.by == "step":
        breakdown = report.by_step

    if breakdown:
        print(f"\nby {args.by}:")
        for name, usd in sorted(breakdown.items(), key=lambda x: -x[1]):
            pct = (usd / report.total_usd * 100) if report.total_usd else 0.0
            print(f"  {name:<30} ${usd:.6f}  ({pct:.1f}%)")


if __name__ == "__main__":
    main()
