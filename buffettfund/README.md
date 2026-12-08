# BUFFETTFUND — Educational Stock-Research & Paper-Trading Simulator

BUFFETTFUND is a local, educational **stock-research & paper-trading simulator** built with Python and Claude Code agent architectures. It simulates a committee of seven legendary investment styles analyzing a shared fundamental data snapshot, debating independently, voting, and executing paper trades with strict risk management and realistic transaction costs.

---

## Features

1. **7 Specialized Agent Roles**:
   - **Buffett-style**: Value investor (Free Cash Flow, ROE, low debt, margin of safety).
   - **Munger-style**: Quality investor (Wide economic moat, ROIC, management quality).
   - **Burry-style**: Contrarian deep-dive (accounting anomalies, cycle position, hidden risks).
   - **Wood-style**: Innovation & growth (disruptive tech, TAM, R&D intensity).
   - **Ackman-style**: Catalyst & activist (spin-offs, corporate change, undervaluation).
   - **Risk-Manager**: Portfolio protection (volatility, Beta, VaR, position sizing, veto).
   - **Portfolio-Manager**: Synthesis & final decision (majority tally, portfolio fit).

2. **Deterministic Python Engines**:
   - **DCF Valuation (`valuation.py`)**: Free Cash Flow projection, WACC discount, Gordon growth terminal value.
   - **Risk Analytics (`risk.py`)**: Annualized volatility, maximum drawdown, VaR, CVaR, Sharpe/Sortino/Calmar ratios, Kelly criterion and risk-based position sizing.
   - **Voting & Majority (`voting.py`)**: Structured schema validation, majority tally (≥ 4 matching directional votes).
   - **Paper Trading Ledger (`paper.py`)**: Trade lifecycle, risk approvals, commission (0.1%), slippage (0.05%), mark-to-market P&L.

3. **Strict Guardrails**:
   - One frozen snapshot per run (`data/snapshot_demo.jsonl`).
   - Filing-date discipline (no look-ahead bias).
   - Fully deterministic math in Python.
   - User-facing text in German.

---

## Installation

```bash
cd buffettfund
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

---

## Quick Start & Demo

Run the modular components to test valuation, risk analysis, voting, and paper trading:

```bash
# 1. Run deterministic DCF valuation on demo snapshot
python -m src.valuation

# 2. Run risk analysis & position sizing
python -m src.risk

# 3. Run all 7 agents and tally votes (Majority rule)
python -m src.voting

# 4. Run paper trading ledger demo (open, mark-to-market, close, summary)
python -m src.paper
```

---

## Custom Snapshots

Place your custom snapshot file (`snapshot_<TICKER>_<YYYYMMDD>.jsonl`) into the `snapshots/` directory and run:

```bash
python -m src.voting --snapshot snapshots/snapshot_AAPL_20240315.jsonl
```

---

## Project Structure

```
buffettfund/
├── CLAUDE.md                  # Project instructions & specifications
├── requirements.txt           # Python dependencies
├── README.md                  # This file
├── data/
│   └── snapshot_demo.jsonl    # Demo financial snapshot (AAPL)
├── snapshots/                 # Custom frozen snapshots
├── src/
│   ├── __init__.py
│   ├── valuation.py           # DCF valuation engine
│   ├── risk.py                # Risk metrics & position sizing
│   ├── voting.py              # Agent voting & majority tally
│   └── paper.py               # Paper trading ledger
└── .claude/
    └── agents/                # 7 Sub-agent YAML definitions
        ├── buffett-style.yaml
        ├── munger-style.yaml
        ├── burry-style.yaml
        ├── wood-style.yaml
        ├── ackman-style.yaml
        ├── risk-manager.yaml
        └── portfolio-manager.yaml
```

---

## License

MIT License
