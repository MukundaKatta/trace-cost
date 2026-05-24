# trace-cost

Compute cost totals from agent JSONL traces — by model, lane, and step name. Zero runtime dependencies.

```bash
pip install trace-cost
```

## Why

After a long Hermes agent run you want to know: what did it cost? Which model was the most expensive? Which steps drove the most spend? trace-cost reads any JSONL trace and answers those questions in one command.

## CLI

```bash
python3 -m trace_cost run.jsonl

# total:     $0.034200
# events:    47 (12 without cost)
# tokens in: 48,200
# tokens out:8,400

python3 -m trace_cost run.jsonl --by model
# by model:
#   hermes-3                       $0.028000  (81.9%)
#   gemini-flash                   $0.006200  (18.1%)

python3 -m trace_cost merged.jsonl --by lane
# by lane:
#   supervisor                     $0.008000  (23.4%)
#   worker1                        $0.014000  (40.9%)
#   worker2                        $0.012200  (35.7%)
```

## Python API

```python
from trace_cost import cost_report, load_jsonl

events = load_jsonl("run.jsonl")
report = cost_report(events)

print(f"Total: ${report.total_usd:.4f}")
print(f"By model: {report.by_model}")
print(f"By lane: {report.by_lane}")
print(f"By step: {report.by_step}")
print(f"Tokens: in={report.tokens_in:,}, out={report.tokens_out:,}")
```

## Recognized field names

trace-cost tries several common field names so it works with agenttrace, agentleash, agent-step-log, and hand-rolled JSONL without configuration:

| What | Keys tried |
|---|---|
| Cost | `cost_usd`, `cost`, `price_usd`, `usd` |
| Input tokens | `tokens_in`, `input_tokens`, `prompt_tokens` |
| Output tokens | `tokens_out`, `output_tokens`, `completion_tokens` |
| Model | `model`, `model_id`, `model_name` |
| Step name | `name`, `step`, `kind`, `event_type`, `type` |
| Lane | `lane` (added by trace-merge) |

## CostReport fields

```python
@dataclass
class CostReport:
    total_usd: float
    tokens_in: int
    tokens_out: int
    by_model: dict[str, float]
    by_lane: dict[str, float]
    by_step: dict[str, float]
    event_count: int
    zero_cost_events: int
```

## Works with filter output

Pipe trace-filter output into trace-cost to get the cost of a subset of events:

```python
from trace_filter import filter_trace, load_jsonl as filter_load
from trace_cost import cost_report

events = filter_load("merged.jsonl")
worker1_events = filter_trace(events, lane="worker1")
report = cost_report(worker1_events)
print(f"Worker1 cost: ${report.total_usd:.4f}")
```

## Part of the agent trace toolchain

- [agent-step-log](https://github.com/MukundaKatta/agent-step-log) — write JSONL logs
- [trace-merge](https://github.com/MukundaKatta/trace-merge) — stitch N logs into one stream
- [trace-filter](https://github.com/MukundaKatta/trace-filter) — filter events
- **trace-cost** — compute cost totals
- [trace-tree](https://github.com/MukundaKatta/trace-tree) — render ASCII call tree

## Testing

```bash
PYTHONPATH=src python3 -m pytest tests/ -q
# 22 passed
```

Zero runtime dependencies. Python 3.10+. MIT license.
