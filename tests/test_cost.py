"""Tests for trace_cost."""

import json
import sys
import os
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

import pytest
from trace_cost import CostReport, TraceCostError, cost_report, load_jsonl


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def events(*dicts):
    """Return a list of dicts for use as events."""
    return list(dicts)


def make_jsonl(rows: list[dict]) -> Path:
    tmp = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False, mode="w")
    for r in rows:
        tmp.write(json.dumps(r) + "\n")
    tmp.close()
    return Path(tmp.name)


# ---------------------------------------------------------------------------
# load_jsonl
# ---------------------------------------------------------------------------

def test_load_jsonl_basic():
    p = make_jsonl([{"cost_usd": 0.01}, {"cost_usd": 0.02}])
    try:
        loaded = load_jsonl(p)
        assert len(loaded) == 2
    finally:
        p.unlink()


def test_load_jsonl_missing_file():
    with pytest.raises(TraceCostError, match="does not exist"):
        load_jsonl("/tmp/__trace_cost_no_such_file__.jsonl")


def test_load_jsonl_skips_blank_lines():
    tmp = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False, mode="w")
    tmp.write('{"cost_usd": 0.01}\n\n{"cost_usd": 0.02}\n')
    tmp.close()
    p = Path(tmp.name)
    try:
        loaded = load_jsonl(p)
        assert len(loaded) == 2
    finally:
        p.unlink()


def test_load_jsonl_bad_json():
    tmp = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False, mode="w")
    tmp.write("not json\n")
    tmp.close()
    p = Path(tmp.name)
    try:
        with pytest.raises(TraceCostError, match="invalid JSON"):
            load_jsonl(p)
    finally:
        p.unlink()


def test_load_jsonl_non_dict():
    tmp = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False, mode="w")
    tmp.write("[1,2,3]\n")
    tmp.close()
    p = Path(tmp.name)
    try:
        with pytest.raises(TraceCostError, match="expected JSON object"):
            load_jsonl(p)
    finally:
        p.unlink()


# ---------------------------------------------------------------------------
# cost_report — total cost
# ---------------------------------------------------------------------------

def test_cost_report_empty():
    r = cost_report([])
    assert r.total_usd == 0.0
    assert r.event_count == 0


def test_cost_report_basic_sum():
    ev = events(
        {"cost_usd": 0.001, "name": "plan"},
        {"cost_usd": 0.002, "name": "tool_call"},
        {"cost_usd": 0.003, "name": "plan"},
    )
    r = cost_report(ev)
    assert abs(r.total_usd - 0.006) < 1e-9
    assert r.event_count == 3
    assert r.zero_cost_events == 0


def test_cost_report_alternative_cost_key():
    ev = events({"cost": 0.005, "name": "step"})
    r = cost_report(ev)
    assert abs(r.total_usd - 0.005) < 1e-9


def test_cost_report_price_usd_key():
    ev = events({"price_usd": 0.007, "name": "step"})
    r = cost_report(ev)
    assert abs(r.total_usd - 0.007) < 1e-9


def test_cost_report_string_cost_parsed():
    ev = events({"cost_usd": "0.0045"})
    r = cost_report(ev)
    assert abs(r.total_usd - 0.0045) < 1e-9


def test_cost_report_zero_cost_counted():
    ev = events({"name": "session_open"}, {"cost_usd": 0.001, "name": "plan"})
    r = cost_report(ev)
    assert r.zero_cost_events == 1
    assert r.event_count == 2


def test_cost_report_bool_cost_ignored():
    ev = events({"cost_usd": True, "name": "step"})
    r = cost_report(ev)
    # bool costs are ignored; event counted as zero-cost
    assert r.total_usd == 0.0
    assert r.zero_cost_events == 1


# ---------------------------------------------------------------------------
# token counts
# ---------------------------------------------------------------------------

def test_tokens_summed():
    ev = events(
        {"cost_usd": 0.001, "tokens_in": 100, "tokens_out": 50},
        {"cost_usd": 0.002, "tokens_in": 200, "tokens_out": 80},
    )
    r = cost_report(ev)
    assert r.tokens_in == 300
    assert r.tokens_out == 130


def test_tokens_alt_keys():
    ev = events({"input_tokens": 150, "output_tokens": 60})
    r = cost_report(ev)
    assert r.tokens_in == 150
    assert r.tokens_out == 60


def test_tokens_prompt_completion_keys():
    ev = events({"prompt_tokens": 75, "completion_tokens": 30})
    r = cost_report(ev)
    assert r.tokens_in == 75
    assert r.tokens_out == 30


# ---------------------------------------------------------------------------
# by_model
# ---------------------------------------------------------------------------

def test_by_model_breakdown():
    ev = events(
        {"cost_usd": 0.01, "model": "claude-sonnet-4.6"},
        {"cost_usd": 0.02, "model": "claude-sonnet-4.6"},
        {"cost_usd": 0.005, "model": "gemini-flash"},
    )
    r = cost_report(ev)
    assert abs(r.by_model["claude-sonnet-4.6"] - 0.03) < 1e-9
    assert abs(r.by_model["gemini-flash"] - 0.005) < 1e-9


def test_by_model_alt_key():
    ev = events({"cost_usd": 0.01, "model_id": "hermes-3"})
    r = cost_report(ev)
    assert "hermes-3" in r.by_model


def test_by_model_zero_cost_not_included():
    ev = events({"model": "claude-sonnet-4.6"})  # no cost
    r = cost_report(ev)
    assert "claude-sonnet-4.6" not in r.by_model


# ---------------------------------------------------------------------------
# by_lane
# ---------------------------------------------------------------------------

def test_by_lane_breakdown():
    ev = events(
        {"cost_usd": 0.01, "lane": "sup"},
        {"cost_usd": 0.02, "lane": "worker1"},
        {"cost_usd": 0.03, "lane": "worker1"},
    )
    r = cost_report(ev)
    assert abs(r.by_lane["sup"] - 0.01) < 1e-9
    assert abs(r.by_lane["worker1"] - 0.05) < 1e-9


# ---------------------------------------------------------------------------
# by_step
# ---------------------------------------------------------------------------

def test_by_step_breakdown():
    ev = events(
        {"cost_usd": 0.01, "name": "plan"},
        {"cost_usd": 0.02, "name": "tool_call"},
        {"cost_usd": 0.015, "name": "plan"},
    )
    r = cost_report(ev)
    assert abs(r.by_step["plan"] - 0.025) < 1e-9
    assert abs(r.by_step["tool_call"] - 0.02) < 1e-9


def test_by_step_kind_key_used():
    ev = events({"cost_usd": 0.01, "kind": "tool_call"})
    r = cost_report(ev)
    assert "tool_call" in r.by_step


def test_combined_report_shape():
    ev = events(
        {"cost_usd": 0.01, "model": "hermes-3", "lane": "sup", "name": "plan",
         "tokens_in": 300, "tokens_out": 50},
        {"cost_usd": 0.02, "model": "hermes-3", "lane": "w1", "name": "tool_call",
         "tokens_in": 200, "tokens_out": 80},
    )
    r = cost_report(ev)
    assert abs(r.total_usd - 0.03) < 1e-9
    assert r.tokens_in == 500
    assert r.tokens_out == 130
    assert abs(r.by_model["hermes-3"] - 0.03) < 1e-9
    assert abs(r.by_lane["sup"] - 0.01) < 1e-9
    assert abs(r.by_lane["w1"] - 0.02) < 1e-9
    assert abs(r.by_step["plan"] - 0.01) < 1e-9
    assert abs(r.by_step["tool_call"] - 0.02) < 1e-9
