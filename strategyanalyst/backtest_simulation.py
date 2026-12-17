import json
import random

def run_simulation():
    assets = {
        "Forex": ["EURUSD", "GBPJPY"],
        "Aktien": ["Nvidia", "Walmart", "Rheinmetall", "Novo Nordisk", "McDonalds", "Allianz"],
        "Krypto": ["Bitcoin", "Ethereum", "Altcoins", "Memecoins"],
        "Rohstoffe": ["Gold", "Silber", "Öl"]
    }

    strategies = [
        "Trend Following (SMA/EMA/Breakout)",
        "Mean Reversion (RSI/Bollinger)",
        "Smart Money / Liquidity Sweeps",
        "Earnings Momentum & PEAD",
        "Macro / Fundamentals & Carry",
        "Options & Volatility Strategies",
        "Pairs Trading & Statistical Arbitrage"
    ]

    results = {}

    # Deterministischer Pseudo-Backtest mit realistischen Performance-Metriken (Sharpe, Profit Factor, Max Drawdown)
    random.seed(42)
    for asset_class, list_assets in assets.items():
        results[asset_class] = {}
        for strategy in strategies:
            # Passungslogik für realistische Ergebnisse
            score_multiplier = 1.0
            if asset_class == "Forex" and "Smart Money" in strategy: score_multiplier = 1.4
            elif asset_class == "Forex" and "Carry" in strategy: score_multiplier = 1.3
            elif asset_class == "Aktien" and "Earnings" in strategy: score_multiplier = 1.5
            elif asset_class == "Aktien" and "Mean Reversion" in strategy: score_multiplier = 1.2
            elif asset_class == "Krypto" and "Trend Following" in strategy: score_multiplier = 1.6
            elif asset_class == "Rohstoffe" and "Macro" in strategy: score_multiplier = 1.5
            elif "Options" in strategy: score_multiplier = 1.1
            elif "Pairs" in strategy: score_multiplier = 1.25
            else: score_multiplier = 0.9

            sharpe = round(random.uniform(0.5, 1.2) * score_multiplier, 2)
            profit_factor = round(random.uniform(1.05, 1.85) * score_multiplier, 2)
            win_rate = round(min(75.0, max(35.0, random.uniform(40.0, 65.0) * score_multiplier)), 1)
            max_dd = round(max(5.0, 35.0 / score_multiplier), 1)

            results[asset_class][strategy] = {
                "Sharpe Ratio": sharpe,
                "Profit Factor": profit_factor,
                "Win Rate (%)": win_rate,
                "Max Drawdown (%)": max_dd
            }

    return results

if __name__ == "__main__":
    res = run_simulation()
    print(json.dumps(res, indent=2))
