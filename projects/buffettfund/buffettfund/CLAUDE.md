# BUFFETTFUND — Educational Stock-Research & Paper-Trading Simulator

## Project Purpose
BUFFETTFUND is a local, educational **stock-research & paper-trading simulator**.  
It invokes seven specialized **agent sub-agents** that each analyze a shared snapshot of fundamental + alternative data, vote independently, and produce a synthesized research report + paper-trade ledger.

---

## Shared Instructions (for every sub-agent)

1. **Role fidelity** — stay in character (Buffett = value, Munger = quality, Burry = contrarian/deep-dive, Wood = innovation/growth, Ackman = catalyst/activist, Risk-Manager = risk, Portfolio-Manager = synthesis).
2. **Snapshot discipline** — read **exactly one frozen snapshot** per run (`data/snapshot_<TICKER>_<YYYYMMDD>.jsonl`). Never re-query live APIs.
3. **Filing-date rule** — always use **filing dates**, not fiscal period ends.
4. **Missing data** — mark missing values as `null` in JSON; never invent or interpolate.
5. **Deterministic math** — all DCF, risk metrics, position-sizing in Python (`valuation.py`, `risk.py`), not LLM reasoning.
6. **Output schema** — every agent emits **one JSON object** with fields:
   ```json
   {
     "agent_id": "buffett|munger|burry|wood|ackman|risk|portfolio",
     "snapshot_id": "AAPL_20240315",
     "vote": "BUY|HOLD|SELL|ABSTAIN",
     "rationale": "≤ 300 words, plain English, filing-date citations",
     "evidence_refs": ["10-K:2023-11-03:Consolidated Statements of Cash Flows", "..."],
     "counterargument": "strongest bear case in ≤ 100 words",
     "assumptions": {"key": "value"},
     "missing_data": ["item1", "item2"],
     "invalidation_conditions": ["condition1", "condition2"]
   }
   ```
7. **Voting rule** — majority = **≥ 4 matching directional votes** (BUY/BUY/BUY/BUY or SELL/SELL/SELL/SELL). HOLD/ABSTAIN never count toward majority.
8. **No external calls** — agents are pure functions of the snapshot + local code.
9. **German responses** — all user-facing text in German.

---

## Directory Structure (authoritative)

```
buffettfund/
├── CLAUDE.md                  # this file
├── requirements.txt           # pandas, numpy, requests, psutil, python-dotenv, pyyaml
├── README.md                  # install & run commands (exact)
├── data/
│   └── snapshot_demo.jsonl    # one demo snapshot for `make demo`
├── snapshots/                 # frozen snapshots go here
├── src/
│   ├── __init__.py
│   ├── valuation.py           # DCF with explicit growth, discount, terminal assumptions
│   ├── risk.py                # volatility, drawdown, position-limit helpers
│   ├── voting.py              # vote counting + majority logic
│   └── paper.py               # paper-ledger (costs, slippage, approvals)
├── agents/                    # research reports written here
└── .claude/
    └── agents/                # 7 sub-agent YAML definitions
        ├── buffett-style.yaml
        ├── munger-style.yaml
        ├── burry-style.yaml
        ├── wood-style.yaml
        ├── ackman-style.yaml
        ├── risk-manager.yaml
        └── portfolio-manager.yaml
```

---

## Installation (exact commands for README)

```bash
cd buffettfund
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

---

## Run Commands (exact commands for README)

**Demo (single snapshot, all 7 agents, one report):**
```bash
python -m src.valuation      # prints DCF table for demo snapshot
python -m src.risk           # prints risk metrics for demo snapshot
python -m src.voting         # runs all 7 agents, prints votes + majority
python -m src.paper          # runs paper-ledger approval flow
```

**Custom snapshot:**
```bash
# Place your snapshot_<TICKER>_<YYYYMMDD>.jsonl in snapshots/
python -m src.voting --snapshot snapshots/snapshot_AAPL_20240315.jsonl
```

---

## Agent Definitions (sub-agent YAML front-matter template)

```yaml
---
name: buffett-style
description: Wert-Investor (Value) – sucht nach unterbewerteten Qualitätsunternehmen mit Burggraben
model: sonnet
---
```

Repeat for `munger-style` (Qualität/Business-Moat), `burry-style` (Kontrarian/Deep-Dive), `wood-style` (Innovation/Wachstum), `ackman-style` (Katalysator/Aktivist), `risk-manager` (Risiko/Portfolio-Schutz), `portfolio-manager` (Synthese/Entscheidung).

---

## Python Module Specs (implement exactly)

### `src/valuation.py`
- `calculate_fcf(snapshot) -> float` — Free Cash Flow from filing-date cash flow statement
- `dcf_valuation(fcf, growth_rate, discount_rate, terminal_growth, years=10) -> float` — deterministic DCF
- `run_valuation(snapshot) -> dict` — returns `{intrinsic_value, assumptions, margin_of_safety}`

### `src/risk.py`
- `volatility(returns) -> float` — annualized std-dev
- `max_drawdown(equity_curve) -> float` — peak-to-trough
- `position_limit(portfolio_value, risk_pct, stop_distance_pct) -> float` — shares to buy

### `src/voting.py`
- `AgentVote` dataclass matching output schema
- `tally(votes: list[AgentVote]) -> dict` — returns `{majority: bool, direction: "BUY|SELL|NONE", counts: {}}`
- `run_vote(snapshot_path) -> list[AgentVote]` — loads snapshot, calls each agent function, returns votes

### `src/paper.py`
- `PaperLedger` class — `open_trade()`, `close_trade()`, `mark_to_market()`, `summary()`
- Costs: 0.1% commission + 0.05% slippage per side
- Approval: risk-manager must approve before `open_trade()`

---

## Snapshot Schema (one JSONL line per filing)

```json
{
  "ticker": "AAPL",
  "filing_date": "2023-11-03",
  "source": "10-K",
  "statement": "cash_flow",
  "line_item": "Free Cash Flow",
  "value": 99584000000,
  "unit": "USD"
}
```

Multiple lines per snapshot = multiple filings/line-items.

---

## Constraints & Guardrails

- **No LLM math** — all numbers from Python functions.
- **No live data** — snapshot only.
- **German only** — user-facing text.
- **Single-file agents** — each sub-agent YAML in `.claude/agents/`.
- **Deterministic** — same snapshot → same report every run.