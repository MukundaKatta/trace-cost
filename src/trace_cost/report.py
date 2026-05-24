"""Core cost engine: extract cost fields from agent JSONL events and aggregate."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable


# Fields we try for cost in order of preference.
_COST_KEYS = ("cost_usd", "cost", "price_usd", "usd")

# Fields we try for token counts.
_TOKENS_IN_KEYS = ("tokens_in", "input_tokens", "prompt_tokens")
_TOKENS_OUT_KEYS = ("tokens_out", "output_tokens", "completion_tokens")

# Fields we try for model name.
_MODEL_KEYS = ("model", "model_id", "model_name")

# Fields we try for step/event name.
_NAME_KEYS = ("name", "step", "kind", "event_type", "type")

# Field for lane (trace-merge output).
_LANE_KEY = "lane"


class TraceCostError(Exception):
    """Base exception for trace-cost failures."""


@dataclass
class CostReport:
    """Aggregated cost summary for a JSONL trace.

    Attributes:
        total_usd: sum of all cost_usd values across the trace.
        tokens_in: sum of all input token counts.
        tokens_out: sum of all output token counts.
        by_model: total cost per model name.
        by_lane: total cost per lane (populated when events have a "lane" field).
        by_step: total cost per step/kind name.
        event_count: total events that contributed any cost or token data.
        zero_cost_events: events with no cost field at all.
    """

    total_usd: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    by_model: dict[str, float] = field(default_factory=dict)
    by_lane: dict[str, float] = field(default_factory=dict)
    by_step: dict[str, float] = field(default_factory=dict)
    event_count: int = 0
    zero_cost_events: int = 0


def _get_float(event: dict[str, Any], keys: tuple[str, ...]) -> float | None:
    """Try each key in order; return float if found and numeric, else None."""
    for k in keys:
        v = event.get(k)
        if v is None:
            continue
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            return float(v)
        if isinstance(v, str):
            try:
                return float(v)
            except ValueError:
                continue
    return None


def _get_int(event: dict[str, Any], keys: tuple[str, ...]) -> int | None:
    v = _get_float(event, keys)
    return int(v) if v is not None else None


def _get_str(event: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for k in keys:
        v = event.get(k)
        if v is not None and isinstance(v, str) and v.strip():
            return v.strip()
    return None


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    """Load a JSONL file into a list of event dicts. Blank lines are skipped."""
    p = Path(path)
    if not p.exists():
        raise TraceCostError(f"file does not exist: {p}")
    events: list[dict[str, Any]] = []
    with p.open("r", encoding="utf-8") as f:
        for lineno, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise TraceCostError(f"{p}:{lineno}: invalid JSON: {e.msg}") from e
            if not isinstance(obj, dict):
                raise TraceCostError(
                    f"{p}:{lineno}: expected JSON object, got {type(obj).__name__}"
                )
            events.append(obj)
    return events


def cost_report(events: Iterable[dict[str, Any]]) -> CostReport:
    """Compute a CostReport from an iterable of event dicts.

    Each event is inspected for cost, token, model, lane, and step fields.
    Events with no recognized cost field still count toward ``event_count``
    and ``zero_cost_events``.

    Args:
        events: iterable of dicts (e.g. from load_jsonl or filter_trace).

    Returns:
        CostReport with aggregated totals.
    """
    by_model: dict[str, float] = defaultdict(float)
    by_lane: dict[str, float] = defaultdict(float)
    by_step: dict[str, float] = defaultdict(float)
    total_usd = 0.0
    tokens_in = 0
    tokens_out = 0
    event_count = 0
    zero_cost_events = 0

    for ev in events:
        event_count += 1
        cost = _get_float(ev, _COST_KEYS)
        if cost is None:
            zero_cost_events += 1
            cost = 0.0
        total_usd += cost

        ti = _get_int(ev, _TOKENS_IN_KEYS)
        if ti is not None:
            tokens_in += ti
        to_ = _get_int(ev, _TOKENS_OUT_KEYS)
        if to_ is not None:
            tokens_out += to_

        model = _get_str(ev, _MODEL_KEYS)
        if model and cost:
            by_model[model] += cost

        lane = ev.get(_LANE_KEY)
        if isinstance(lane, str) and lane.strip() and cost:
            by_lane[lane.strip()] += cost

        step = _get_str(ev, _NAME_KEYS)
        if step and cost:
            by_step[step] += cost

    return CostReport(
        total_usd=total_usd,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        by_model=dict(by_model),
        by_lane=dict(by_lane),
        by_step=dict(by_step),
        event_count=event_count,
        zero_cost_events=zero_cost_events,
    )
