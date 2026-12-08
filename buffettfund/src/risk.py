"""
BUFFETTFUND - Risk Module
Deterministic risk metrics: volatility, drawdown, position sizing.
"""

import math
from typing import Optional
from dataclasses import dataclass


@dataclass
class RiskMetrics:
    """Container for risk metrics."""
    volatility_annualized: float      # Annualized standard deviation of returns
    max_drawdown: float               # Maximum peak-to-trough drawdown (0-1)
    max_drawdown_duration: int        # Days in longest drawdown period
    var_95: float                     # Value at Risk 95% (1-day)
    var_99: float                     # Value at Risk 99% (1-day)
    cvar_95: float                    # Conditional VaR (Expected Shortfall) 95%
    sharpe_ratio: float               # Risk-adjusted return (assuming 0% risk-free)
    sortino_ratio: float              # Downside risk-adjusted return
    calmar_ratio: float               # Return / Max Drawdown


def volatility(returns: list[float], periods_per_year: int = 252) -> float:
    """
    Calculate annualized volatility (standard deviation of returns).

    Args:
        returns: List of periodic returns (e.g., daily returns as decimals)
        periods_per_year: Number of periods in a year (252 for daily, 12 for monthly)

    Returns:
        Annualized volatility as decimal (e.g., 0.20 = 20%)
    """
    if len(returns) < 2:
        return 0.0

    mean_return = sum(returns) / len(returns)
    variance = sum((r - mean_return) ** 2 for r in returns) / (len(returns) - 1)
    std_dev = math.sqrt(variance)

    return std_dev * math.sqrt(periods_per_year)


def max_drawdown(equity_curve: list[float]) -> tuple[float, int]:
    """
    Calculate maximum drawdown and its duration.

    Args:
        equity_curve: List of portfolio values over time

    Returns:
        Tuple of (max_drawdown_pct, max_duration_days)
        max_drawdown_pct: Peak-to-trough decline as decimal (e.g., 0.25 = 25%)
        max_duration_days: Longest period from peak to recovery
    """
    if len(equity_curve) < 2:
        return 0.0, 0

    peak = equity_curve[0]
    max_dd = 0.0
    max_duration = 0
    current_duration = 0
    peak_index = 0

    for i, value in enumerate(equity_curve):
        if value > peak:
            peak = value
            peak_index = i
            current_duration = 0
        else:
            current_duration = i - peak_index
            dd = (peak - value) / peak if peak > 0 else 0.0
            if dd > max_dd:
                max_dd = dd
            if current_duration > max_duration:
                max_duration = current_duration

    return max_dd, max_duration


def value_at_risk(returns: list[float], confidence: float = 0.95) -> float:
    """
    Calculate parametric Value at Risk (VaR).

    Args:
        returns: List of periodic returns
        confidence: Confidence level (0.95 or 0.99)

    Returns:
        VaR as positive decimal (e.g., 0.02 = 2% loss at confidence level)
    """
    if len(returns) < 2:
        return 0.0

    mean = sum(returns) / len(returns)
    std = math.sqrt(sum((r - mean) ** 2 for r in returns) / (len(returns) - 1))

    # Z-scores for common confidence levels
    z_scores = {0.90: 1.282, 0.95: 1.645, 0.975: 1.960, 0.99: 2.326}
    z = z_scores.get(confidence, 1.645)

    # VaR = -(mean - z * std) for left tail
    var = -(mean - z * std)
    return max(0.0, var)


def conditional_var(returns: list[float], confidence: float = 0.95) -> float:
    """
    Calculate Conditional VaR (Expected Shortfall) - average loss beyond VaR.

    Args:
        returns: List of periodic returns
        confidence: Confidence level

    Returns:
        CVaR as positive decimal
    """
    if len(returns) < 2:
        return 0.0

    var = value_at_risk(returns, confidence)
    # Returns worse than -VaR (losses exceeding VaR)
    tail_losses = [-r for r in returns if -r > var]

    if not tail_losses:
        return var

    return sum(tail_losses) / len(tail_losses)


def sharpe_ratio(returns: list[float], risk_free_rate: float = 0.0,
                 periods_per_year: int = 252) -> float:
    """
    Calculate Sharpe ratio.

    Args:
        returns: List of periodic returns
        risk_free_rate: Annual risk-free rate (decimal)
        periods_per_year: Periods per year for annualization

    Returns:
        Annualized Sharpe ratio
    """
    if len(returns) < 2:
        return 0.0

    mean_return = sum(returns) / len(returns)
    ann_return = mean_return * periods_per_year
    ann_vol = volatility(returns, periods_per_year)

    if ann_vol == 0:
        return 0.0

    excess_return = ann_return - risk_free_rate
    return excess_return / ann_vol


def sortino_ratio(returns: list[float], risk_free_rate: float = 0.0,
                  periods_per_year: int = 252) -> float:
    """
    Calculate Sortino ratio (uses downside deviation only).

    Args:
        returns: List of periodic returns
        risk_free_rate: Annual risk-free rate (decimal)
        periods_per_year: Periods per year for annualization

    Returns:
        Annualized Sortino ratio
    """
    if len(returns) < 2:
        return 0.0

    mean_return = sum(returns) / len(returns)
    ann_return = mean_return * periods_per_year

    # Downside deviation: only negative excess returns
    excess_returns = [r - risk_free_rate / periods_per_year for r in returns]
    downside_returns = [r for r in excess_returns if r < 0]

    if not downside_returns:
        return float('inf') if ann_return > risk_free_rate else 0.0

    downside_variance = sum(r ** 2 for r in downside_returns) / len(downside_returns)
    downside_dev = math.sqrt(downside_variance) * math.sqrt(periods_per_year)

    if downside_dev == 0:
        return 0.0

    excess_return = ann_return - risk_free_rate
    return excess_return / downside_dev


def calmar_ratio(returns: list[float], equity_curve: list[float],
                 periods_per_year: int = 252) -> float:
    """
    Calculate Calmar ratio (annualized return / max drawdown).

    Args:
        returns: List of periodic returns
        equity_curve: List of portfolio values over time
        periods_per_year: Periods per year for annualization

    Returns:
        Calmar ratio
    """
    if len(returns) < 2 or len(equity_curve) < 2:
        return 0.0

    mean_return = sum(returns) / len(returns)
    ann_return = mean_return * periods_per_year

    max_dd, _ = max_drawdown(equity_curve)

    if max_dd == 0:
        return float('inf') if ann_return > 0 else 0.0

    return ann_return / max_dd


def calculate_all_metrics(returns: list[float], equity_curve: list[float],
                          periods_per_year: int = 252) -> RiskMetrics:
    """
    Calculate all risk metrics at once.

    Args:
        returns: List of periodic returns
        equity_curve: List of portfolio values over time
        periods_per_year: Periods per year for annualization

    Returns:
        RiskMetrics dataclass with all metrics
    """
    vol = volatility(returns, periods_per_year)
    max_dd, max_dd_dur = max_drawdown(equity_curve)
    var_95 = value_at_risk(returns, 0.95)
    var_99 = value_at_risk(returns, 0.99)
    cvar_95 = conditional_var(returns, 0.95)
    sharpe = sharpe_ratio(returns, 0.0, periods_per_year)
    sortino = sortino_ratio(returns, 0.0, periods_per_year)
    calmar = calmar_ratio(returns, equity_curve, periods_per_year)

    return RiskMetrics(
        volatility_annualized=vol,
        max_drawdown=max_dd,
        max_drawdown_duration=max_dd_dur,
        var_95=var_95,
        var_99=var_99,
        cvar_95=cvar_95,
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        calmar_ratio=calmar
    )


@dataclass
class PositionSize:
    """Position sizing result."""
    shares: float
    position_value: float
    portfolio_pct: float
    risk_amount: float
    stop_price: float


def position_limit(portfolio_value: float,
                   risk_pct: float,
                   entry_price: float,
                   stop_price: float,
                   max_position_pct: float = 0.20,
                   commission_pct: float = 0.001,
                   slippage_pct: float = 0.0005) -> PositionSize:
    """
    Calculate position size based on risk management rules.

    Args:
        portfolio_value: Total portfolio value
        risk_pct: Max risk per trade as decimal (e.g., 0.02 = 2%)
        entry_price: Planned entry price per share
        stop_price: Stop loss price per share
        max_position_pct: Maximum position size as % of portfolio (default 20%)
        commission_pct: Commission rate per side (default 0.1%)
        slippage_pct: Slippage rate per side (default 0.05%)

    Returns:
        PositionSize with shares, value, and risk details
    """
    if entry_price <= 0 or stop_price <= 0:
        raise ValueError("Entry and stop prices must be positive")

    if entry_price == stop_price:
        raise ValueError("Entry price cannot equal stop price")

    # Risk per share (including costs)
    risk_per_share = abs(entry_price - stop_price)
    cost_per_share = entry_price * (commission_pct + slippage_pct) * 2  # Round trip
    effective_risk_per_share = risk_per_share + cost_per_share

    # Max risk amount in currency
    max_risk_amount = portfolio_value * risk_pct

    # Shares based on risk
    shares_by_risk = max_risk_amount / effective_risk_per_share if effective_risk_per_share > 0 else 0

    # Max shares by position limit
    max_position_value = portfolio_value * max_position_pct
    max_shares_by_limit = max_position_value / entry_price

    # Take the smaller
    shares = min(shares_by_risk, max_shares_by_limit)
    shares = max(0, math.floor(shares))  # Whole shares only

    position_value = shares * entry_price
    portfolio_pct = position_value / portfolio_value if portfolio_value > 0 else 0
    risk_amount = shares * effective_risk_per_share

    return PositionSize(
        shares=shares,
        position_value=position_value,
        portfolio_pct=portfolio_pct,
        risk_amount=risk_amount,
        stop_price=stop_price
    )


def kelly_criterion(win_rate: float, avg_win: float, avg_loss: float,
                    max_kelly: float = 0.25) -> float:
    """
    Calculate Kelly criterion position size fraction.

    Args:
        win_rate: Probability of winning (0-1)
        avg_win: Average win as decimal (e.g., 0.10 = 10%)
        avg_loss: Average loss as decimal (positive, e.g., 0.05 = 5%)
        max_kelly: Cap on Kelly fraction (default 25%)

    Returns:
        Optimal fraction of bankroll to bet (capped at max_kelly)
    """
    if avg_loss <= 0 or win_rate <= 0 or win_rate >= 1:
        return 0.0

    b = avg_win / avg_loss  # Win/loss ratio
    p = win_rate
    q = 1 - p

    kelly = (b * p - q) / b
    kelly = max(0.0, min(kelly, max_kelly))

    return kelly


def run_risk_analysis(returns: list[float], equity_curve: list[float],
                      portfolio_value: float = 100000,
                      risk_pct: float = 0.02,
                      entry_price: float = 100,
                      stop_price: float = 95) -> dict:
    """
    Run complete risk analysis and position sizing.

    Args:
        returns: Historical returns for the asset/strategy
        equity_curve: Historical equity curve
        portfolio_value: Current portfolio value
        risk_pct: Risk per trade
        entry_price: Current/planned entry price
        stop_price: Stop loss price

    Returns:
        Dict with all risk metrics and position sizing
    """
    metrics = calculate_all_metrics(returns, equity_curve)
    position = position_limit(portfolio_value, risk_pct, entry_price, stop_price)
    kelly = kelly_criterion(0.55, 0.10, 0.05)  # Example: 55% win, 10% avg win, 5% avg loss

    return {
        "risk_metrics": {
            "volatility_annualized": metrics.volatility_annualized,
            "max_drawdown": metrics.max_drawdown,
            "max_drawdown_duration_days": metrics.max_drawdown_duration,
            "var_95": metrics.var_95,
            "var_99": metrics.var_99,
            "cvar_95": metrics.cvar_95,
            "sharpe_ratio": metrics.sharpe_ratio,
            "sortino_ratio": metrics.sortino_ratio,
            "calmar_ratio": metrics.calmar_ratio
        },
        "position_sizing": {
            "shares": position.shares,
            "position_value": position.position_value,
            "portfolio_pct": position.portfolio_pct,
            "risk_amount": position.risk_amount,
            "stop_price": position.stop_price,
            "kelly_fraction": kelly,
            "kelly_position_value": portfolio_value * kelly
        },
        "inputs": {
            "portfolio_value": portfolio_value,
            "risk_pct": risk_pct,
            "entry_price": entry_price,
            "stop_price": stop_price,
            "num_observations": len(returns)
        }
    }


if __name__ == "__main__":
    import sys
    import json
    from pathlib import Path

    # Demo with synthetic data
    import random
    random.seed(42)

    # Generate synthetic daily returns (slightly positive drift)
    returns = [random.gauss(0.0005, 0.015) for _ in range(252)]

    # Build equity curve
    equity = [100000]
    for r in returns:
        equity.append(equity[-1] * (1 + r))

    result = run_risk_analysis(returns, equity)

    print("\n" + "="*60)
    print("BUFFETTFUND - RISK ANALYSIS")
    print("="*60)

    rm = result["risk_metrics"]
    print(f"\nAnnualized Volatility:     {rm['volatility_annualized']*100:.2f}%")
    print(f"Max Drawdown:              {rm['max_drawdown']*100:.2f}%")
    print(f"Max DD Duration:           {rm['max_drawdown_duration_days']} days")
    print(f"VaR (95%):                 {rm['var_95']*100:.2f}%")
    print(f"VaR (99%):                 {rm['var_99']*100:.2f}%")
    print(f"CVaR (95%):                {rm['cvar_95']*100:.2f}%")
    print(f"Sharpe Ratio:              {rm['sharpe_ratio']:.2f}")
    print(f"Sortino Ratio:             {rm['sortino_ratio']:.2f}")
    print(f"Calmar Ratio:              {rm['calmar_ratio']:.2f}")

    ps = result["position_sizing"]
    print(f"\n--- Position Sizing ---")
    print(f"Portfolio Value:           ${result['inputs']['portfolio_value']:,.0f}")
    print(f"Risk per Trade:            {result['inputs']['risk_pct']*100:.1f}%")
    print(f"Entry Price:               ${result['inputs']['entry_price']:.2f}")
    print(f"Stop Price:                ${result['inputs']['stop_price']:.2f}")
    print(f"Shares to Buy:             {ps['shares']:.0f}")
    print(f"Position Value:            ${ps['position_value']:,.2f}")
    print(f"Portfolio %:               {ps['portfolio_pct']*100:.1f}%")
    print(f"Risk Amount:               ${ps['risk_amount']:,.2f}")
    print(f"Kelly Fraction:            {ps['kelly_fraction']*100:.1f}%")
    print(f"Kelly Position Value:      ${ps['kelly_position_value']:,.2f}")