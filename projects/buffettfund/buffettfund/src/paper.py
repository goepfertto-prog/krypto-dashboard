"""
BUFFETTFUND - Paper Trading Ledger
Costs, slippage, approvals, and trade tracking.
"""

import json
from pathlib import Path
from dataclasses import dataclass, asdict, field
from typing import Optional
from datetime import datetime
from enum import Enum


class TradeStatus(Enum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class TradeDirection(Enum):
    LONG = "LONG"
    SHORT = "SHORT"


@dataclass
class TradeLeg:
    """Single leg of a trade (entry or exit)."""
    timestamp: str
    price: float
    shares: int
    commission: float
    slippage: float
    total_cost: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PaperTrade:
    """Complete paper trade with entry, exit, and P&L."""
    trade_id: str
    symbol: str
    direction: str  # LONG or SHORT
    status: str
    entry_leg: Optional[TradeLeg] = None
    exit_leg: Optional[TradeLeg] = None
    stop_price: Optional[float] = None
    target_price: Optional[float] = None
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    rejected_by: Optional[str] = None
    rejected_at: Optional[str] = None
    rejected_reason: Optional[str] = None
    notes: str = ""

    # Calculated fields (populated on close)
    pnl_gross: float = 0.0
    pnl_net: float = 0.0
    return_pct: float = 0.0
    hold_days: int = 0

    def to_dict(self) -> dict:
        d = asdict(self)
        if self.entry_leg:
            d["entry_leg"] = self.entry_leg.to_dict()
        if self.exit_leg:
            d["exit_leg"] = self.exit_leg.to_dict()
        return d

    @classmethod
    def from_dict(cls, data: dict) -> 'PaperTrade':
        trade = cls(**{k: v for k, v in data.items() if k not in ["entry_leg", "exit_leg"]})
        if data.get("entry_leg"):
            trade.entry_leg = TradeLeg(**data["entry_leg"])
        if data.get("exit_leg"):
            trade.exit_leg = TradeLeg(**data["exit_leg"])
        return trade


# Cost constants
COMMISSION_PCT = 0.001      # 0.1% per side
SLIPPAGE_PCT = 0.0005       # 0.05% per side


def calculate_costs(price: float, shares: int) -> tuple[float, float, float]:
    """
    Calculate commission, slippage, and total cost for a trade leg.

    Returns:
        (commission, slippage, total_cost)
    """
    notional = price * shares
    commission = notional * COMMISSION_PCT
    slippage = notional * SLIPPAGE_PCT
    total_cost = commission + slippage
    return commission, slippage, total_cost


def open_trade(ledger: 'PaperLedger',
               symbol: str,
               direction: str,
               entry_price: float,
               shares: int,
               stop_price: float,
               target_price: float,
               approved_by: str = "risk-manager") -> PaperTrade:
    """
    Open a new paper trade (requires risk-manager approval).

    Args:
        ledger: PaperLedger instance
        symbol: Stock symbol
        direction: "LONG" or "SHORT"
        entry_price: Entry price per share
        shares: Number of shares
        stop_price: Stop loss price
        target_price: Take profit target
        approved_by: Agent who approved (default: risk-manager)

    Returns:
        PaperTrade object (status = APPROVED or REJECTED)
    """
    trade_id = f"{symbol}_{direction}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    # Create trade in pending state
    trade = PaperTrade(
        trade_id=trade_id,
        symbol=symbol,
        direction=direction.upper(),
        status=TradeStatus.PENDING_APPROVAL.value,
        stop_price=stop_price,
        target_price=target_price
    )

    # Risk-manager approval check
    approval = ledger.risk_approval(trade, entry_price, shares)

    if approval["approved"]:
        # Execute entry
        commission, slippage, total_cost = calculate_costs(entry_price, shares)

        entry_leg = TradeLeg(
            timestamp=datetime.now().isoformat(),
            price=entry_price,
            shares=shares,
            commission=commission,
            slippage=slippage,
            total_cost=total_cost
        )

        trade.entry_leg = entry_leg
        trade.status = TradeStatus.OPEN.value
        trade.approved_by = approved_by
        trade.approved_at = datetime.now().isoformat()
    else:
        trade.status = TradeStatus.REJECTED.value
        trade.rejected_by = approved_by
        trade.rejected_at = datetime.now().isoformat()
        trade.rejected_reason = approval["reason"]

    ledger.trades.append(trade)
    ledger.save()

    return trade


def close_trade(ledger: 'PaperLedger',
                trade_id: str,
                exit_price: float,
                reason: str = "MANUAL") -> Optional[PaperTrade]:
    """
    Close an open paper trade.

    Args:
        ledger: PaperLedger instance
        trade_id: ID of trade to close
        exit_price: Exit price per share
        reason: Close reason (MANUAL, STOP_HIT, TARGET_HIT, etc.)

    Returns:
        Updated PaperTrade or None if not found
    """
    trade = ledger.get_trade(trade_id)
    if not trade:
        return None

    if trade.status != TradeStatus.OPEN.value:
        return None

    shares = trade.entry_leg.shares if trade.entry_leg else 0
    commission, slippage, total_cost = calculate_costs(exit_price, shares)

    exit_leg = TradeLeg(
        timestamp=datetime.now().isoformat(),
        price=exit_price,
        shares=shares,
        commission=commission,
        slippage=slippage,
        total_cost=total_cost
    )

    trade.exit_leg = exit_leg
    trade.status = TradeStatus.CLOSED.value
    trade.notes = f"Closed: {reason}"

    # Calculate P&L
    entry_price = trade.entry_leg.price if trade.entry_leg else 0
    entry_cost = trade.entry_leg.total_cost if trade.entry_leg else 0
    exit_cost = exit_leg.total_cost

    if trade.direction == "LONG":
        pnl_gross = (exit_price - entry_price) * shares
    else:  # SHORT
        pnl_gross = (entry_price - exit_price) * shares

    trade.pnl_gross = pnl_gross
    trade.pnl_net = pnl_gross - entry_cost - exit_cost
    trade.return_pct = (trade.pnl_net / (entry_price * shares)) * 100 if entry_price * shares > 0 else 0

    # Calculate hold days
    if trade.entry_leg:
        entry_dt = datetime.fromisoformat(trade.entry_leg.timestamp)
        exit_dt = datetime.fromisoformat(exit_leg.timestamp)
        trade.hold_days = (exit_dt - entry_dt).days

    ledger.save()
    return trade


def mark_to_market(ledger: 'PaperLedger', current_prices: dict[str, float]) -> dict:
    """
    Mark all open trades to market.

    Args:
        ledger: PaperLedger instance
        current_prices: Dict of symbol -> current price

    Returns:
        Dict with unrealized P&L per trade and total
    """
    results = {
        "trades": [],
        "total_unrealized_pnl": 0.0,
        "total_unrealized_pct": 0.0
    }

    for trade in ledger.trades:
        if trade.status != TradeStatus.OPEN.value:
            continue

        if trade.symbol not in current_prices:
            continue

        current_price = current_prices[trade.symbol]
        shares = trade.entry_leg.shares if trade.entry_leg else 0
        entry_price = trade.entry_leg.price if trade.entry_leg else 0
        entry_cost = trade.entry_leg.total_cost if trade.entry_leg else 0

        if trade.direction == "LONG":
            unrealized_gross = (current_price - entry_price) * shares
        else:
            unrealized_gross = (entry_price - current_price) * shares

        # Estimate exit costs
        est_exit_commission, est_exit_slippage, est_exit_cost = calculate_costs(current_price, shares)
        unrealized_net = unrealized_gross - entry_cost - est_exit_cost
        unrealized_pct = (unrealized_net / (entry_price * shares)) * 100 if entry_price * shares > 0 else 0

        results["trades"].append({
            "trade_id": trade.trade_id,
            "symbol": trade.symbol,
            "direction": trade.direction,
            "entry_price": entry_price,
            "current_price": current_price,
            "shares": shares,
            "unrealized_gross": unrealized_gross,
            "unrealized_net": unrealized_net,
            "unrealized_pct": unrealized_pct,
            "stop_price": trade.stop_price,
            "target_price": trade.target_price,
            "stop_distance_pct": ((current_price - trade.stop_price) / current_price * 100) if trade.stop_price else None
        })

        results["total_unrealized_pnl"] += unrealized_net

    # Total portfolio % (assuming 100k portfolio for demo)
    portfolio_value = 100000
    results["total_unrealized_pct"] = (results["total_unrealized_pnl"] / portfolio_value) * 100

    return results


@dataclass
class PaperLedger:
    """Paper trading ledger with persistence."""
    trades: list[PaperTrade] = field(default_factory=list)
    ledger_path: Path = field(default_factory=lambda: Path("paper_ledger.jsonl"))

    def __post_init__(self):
        if isinstance(self.ledger_path, str):
            self.ledger_path = Path(self.ledger_path)
        self.load()

    def load(self):
        """Load trades from JSONL file."""
        self.trades = []
        if self.ledger_path.exists():
            with open(self.ledger_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        self.trades.append(PaperTrade.from_dict(json.loads(line)))

    def save(self):
        """Save trades to JSONL file."""
        with open(self.ledger_path, 'w', encoding='utf-8') as f:
            for trade in self.trades:
                f.write(json.dumps(trade.to_dict(), ensure_ascii=False) + '\n')

    def get_trade(self, trade_id: str) -> Optional[PaperTrade]:
        """Get trade by ID."""
        for trade in self.trades:
            if trade.trade_id == trade_id:
                return trade
        return None

    def get_open_trades(self) -> list[PaperTrade]:
        """Get all open trades."""
        return [t for t in self.trades if t.status == TradeStatus.OPEN.value]

    def get_closed_trades(self) -> list[PaperTrade]:
        """Get all closed trades."""
        return [t for t in self.trades if t.status == TradeStatus.CLOSED.value]

    def risk_approval(self, trade: PaperTrade, entry_price: float, shares: int) -> dict:
        """
        Risk-manager approval logic.
        Checks: position size, portfolio risk, correlation, stop distance.
        """
        # Portfolio value (would come from config in production)
        portfolio_value = 100000
        max_position_pct = 0.20  # 20% max per position
        max_risk_pct = 0.02      # 2% risk per trade
        min_stop_distance_pct = 0.03  # 3% minimum stop distance

        # Check stop distance
        stop_distance = abs(entry_price - trade.stop_price) / entry_price if trade.stop_price else 0
        if stop_distance < min_stop_distance_pct:
            return {
                "approved": False,
                "reason": f"Stop distance {stop_distance*100:.1f}% < minimum {min_stop_distance_pct*100:.1f}%"
            }

        # Check position size
        position_value = entry_price * shares
        position_pct = position_value / portfolio_value
        if position_pct > max_position_pct:
            return {
                "approved": False,
                "reason": f"Position {position_pct*100:.1f}% > max {max_position_pct*100:.1f}%"
            }

        # Check risk amount
        risk_amount = position_value * stop_distance
        risk_pct = risk_amount / portfolio_value
        if risk_pct > max_risk_pct:
            return {
                "approved": False,
                "reason": f"Risk {risk_pct*100:.1f}% > max {max_risk_pct*100:.1f}%"
            }

        # Check open positions count
        open_trades = self.get_open_trades()
        if len(open_trades) >= 10:
            return {
                "approved": False,
                "reason": f"Max 10 open positions reached (currently {len(open_trades)})"
            }

        # Check sector concentration (simplified - would use actual sector data)
        same_symbol_open = sum(1 for t in open_trades if t.symbol == trade.symbol)
        if same_symbol_open > 0:
            return {
                "approved": False,
                "reason": f"Already have open position in {trade.symbol}"
            }

        return {"approved": True, "reason": "All risk checks passed"}

    def summary(self) -> dict:
        """Generate ledger summary statistics."""
        closed = self.get_closed_trades()
        open_trades = self.get_open_trades()

        total_trades = len(closed)
        winning_trades = sum(1 for t in closed if t.pnl_net > 0)
        losing_trades = sum(1 for t in closed if t.pnl_net < 0)

        gross_pnl = sum(t.pnl_gross for t in closed)
        net_pnl = sum(t.pnl_net for t in closed)
        total_commission = sum(t.entry_leg.commission + (t.exit_leg.commission if t.exit_leg else 0) for t in closed)
        total_slippage = sum(t.entry_leg.slippage + (t.exit_leg.slippage if t.exit_leg else 0) for t in closed)

        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

        avg_win = sum(t.pnl_net for t in closed if t.pnl_net > 0) / winning_trades if winning_trades > 0 else 0
        avg_loss = sum(t.pnl_net for t in closed if t.pnl_net < 0) / losing_trades if losing_trades > 0 else 0

        profit_factor = abs(avg_win / avg_loss) if avg_loss != 0 else float('inf')

        return {
            "total_trades": total_trades,
            "open_trades": len(open_trades),
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate_pct": win_rate,
            "gross_pnl": gross_pnl,
            "net_pnl": net_pnl,
            "total_commission": total_commission,
            "total_slippage": total_slippage,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "profit_factor": profit_factor,
            "costs_as_pct_of_gross": (total_commission + total_slippage) / abs(gross_pnl) * 100 if gross_pnl != 0 else 0
        }


def run_paper_demo():
    """Run paper trading demo."""
    ledger = PaperLedger(Path("paper_ledger_demo.jsonl"))

    print("\n" + "="*60)
    print("BUFFETTFUND - PAPER TRADING DEMO")
    print("="*60)

    # Demo: Open a LONG trade
    print("\n--- Opening LONG Trade ---")
    trade1 = open_trade(
        ledger=ledger,
        symbol="AAPL",
        direction="LONG",
        entry_price=185.50,
        shares=50,
        stop_price=175.00,
        target_price=210.00,
        approved_by="risk-manager"
    )
    print(f"Trade ID: {trade1.trade_id}")
    print(f"Status: {trade1.status}")
    if trade1.status == "REJECTED":
        print(f"Reason: {trade1.rejected_reason}")
    else:
        print(f"Entry: ${trade1.entry_leg.price:.2f} x {trade1.entry_leg.shares} shares")
        print(f"Costs: Commission=${trade1.entry_leg.commission:.2f}, Slippage=${trade1.entry_leg.slippage:.2f}")
        print(f"Stop: ${trade1.stop_price:.2f}, Target: ${trade1.target_price:.2f}")

    # Demo: Open a SHORT trade
    print("\n--- Opening SHORT Trade ---")
    trade2 = open_trade(
        ledger=ledger,
        symbol="TSLA",
        direction="SHORT",
        entry_price=240.00,
        shares=30,
        stop_price=260.00,
        target_price=200.00,
        approved_by="risk-manager"
    )
    print(f"Trade ID: {trade2.trade_id}")
    print(f"Status: {trade2.status}")
    if trade2.status == "REJECTED":
        print(f"Reason: {trade2.rejected_reason}")
    else:
        print(f"Entry: ${trade2.entry_leg.price:.2f} x {trade2.entry_leg.shares} shares")
        print(f"Costs: Commission=${trade2.entry_leg.commission:.2f}, Slippage=${trade2.entry_leg.slippage:.2f}")
        print(f"Stop: ${trade2.stop_price:.2f}, Target: ${trade2.target_price:.2f}")

    # Demo: Mark to market
    print("\n--- Mark to Market ---")
    current_prices = {"AAPL": 192.00, "TSLA": 230.00}
    mtm = mark_to_market(ledger, current_prices)
    for t in mtm["trades"]:
        print(f"{t['symbol']} {t['direction']}: Entry=${t['entry_price']:.2f} -> Current=${t['current_price']:.2f}")
        print(f"  Unrealized: ${t['unrealized_net']:.2f} ({t['unrealized_pct']:.2f}%)")

    # Demo: Close a trade
    print("\n--- Closing Trade ---")
    if trade1.status == "OPEN":
        closed = close_trade(ledger, trade1.trade_id, 192.00, "TARGET_HIT")
        if closed:
            print(f"Closed {closed.trade_id} at ${closed.exit_leg.price:.2f}")
            print(f"Gross P&L: ${closed.pnl_gross:.2f}")
            print(f"Net P&L: ${closed.pnl_net:.2f} ({closed.return_pct:.2f}%)")
            print(f"Hold Days: {closed.hold_days}")

    # Summary
    print("\n--- Ledger Summary ---")
    summary = ledger.summary()
    for k, v in summary.items():
        if isinstance(v, float):
            print(f"  {k}: {v:.2f}")
        else:
            print(f"  {k}: {v}")


if __name__ == "__main__":
    run_paper_demo()