"""trace-cost: compute cost totals from agent JSONL traces.

Public API:
    cost_report(events)     -> CostReport
    load_jsonl(path)        -> list[dict]
    CostReport              dataclass with total_usd, by_model, by_lane, by_step, etc.
    TraceCostError          base exception
"""

from .report import CostReport, TraceCostError, cost_report, load_jsonl

__all__ = ["cost_report", "load_jsonl", "CostReport", "TraceCostError"]
__version__ = "0.1.0"
