"""
BUFFETTFUND - Voting Module
Vote counting, majority logic, and agent orchestration.
"""

import json
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional
from enum import Enum


class VoteDirection(Enum):
    BUY = "BUY"
    HOLD = "HOLD"
    SELL = "SELL"
    ABSTAIN = "ABSTAIN"


@dataclass
class AgentVote:
    """Agent vote matching the output schema."""
    agent_id: str
    snapshot_id: str
    vote: str  # BUY|HOLD|SELL|ABSTAIN
    rationale: str
    evidence_refs: list[str]
    counterargument: str
    assumptions: dict
    missing_data: list[str]
    invalidation_conditions: list[str]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'AgentVote':
        return cls(**data)


@dataclass
class VoteTally:
    """Result of vote counting."""
    majority: bool
    direction: str  # "BUY" | "SELL" | "NONE"
    counts: dict[str, int]
    votes: list[AgentVote]
    required_for_majority: int = 4

    def to_dict(self) -> dict:
        return {
            "majority": self.majority,
            "direction": self.direction,
            "counts": self.counts,
            "required_for_majority": self.required_for_majority,
            "votes": [v.to_dict() for v in self.votes]
        }


def tally(votes: list[AgentVote], required: int = 4) -> VoteTally:
    """
    Count votes and determine majority.

    Majority rule: ≥ 4 matching directional votes (BUY or SELL only).
    HOLD and ABSTAIN never count toward majority.

    Args:
        votes: List of AgentVote objects
        required: Minimum matching votes for majority (default 4)

    Returns:
        VoteTally with majority decision
    """
    counts = {
        "BUY": 0,
        "HOLD": 0,
        "SELL": 0,
        "ABSTAIN": 0
    }

    for vote in votes:
        if vote.vote in counts:
            counts[vote.vote] += 1

    majority = False
    direction = "NONE"

    if counts["BUY"] >= required:
        majority = True
        direction = "BUY"
    elif counts["SELL"] >= required:
        majority = True
        direction = "SELL"

    return VoteTally(
        majority=majority,
        direction=direction,
        counts=counts,
        votes=votes,
        required_for_majority=required
    )


def validate_vote(vote: AgentVote) -> tuple[bool, list[str]]:
    """
    Validate a vote object for completeness.

    Returns:
        (is_valid, list_of_errors)
    """
    errors = []

    required_fields = [
        "agent_id", "snapshot_id", "vote", "rationale",
        "evidence_refs", "counterargument", "assumptions",
        "missing_data", "invalidation_conditions"
    ]

    for field in required_fields:
        if not hasattr(vote, field) or getattr(vote, field) is None:
            errors.append(f"Missing required field: {field}")

    if vote.vote not in [v.value for v in VoteDirection]:
        errors.append(f"Invalid vote: {vote.vote}. Must be BUY/HOLD/SELL/ABSTAIN")

    if not isinstance(vote.evidence_refs, list):
        errors.append("evidence_refs must be a list")

    if not isinstance(vote.assumptions, dict):
        errors.append("assumptions must be a dict")

    if not isinstance(vote.missing_data, list):
        errors.append("missing_data must be a list")

    if not isinstance(vote.invalidation_conditions, list):
        errors.append("invalidation_conditions must be a list")

    return len(errors) == 0, errors


# Agent IDs in order
AGENT_IDS = [
    "buffett-style",
    "munger-style",
    "burry-style",
    "wood-style",
    "ackman-style",
    "risk-manager",
    "portfolio-manager"
]

AGENT_ROLES = {
    "buffett-style": "Value Investor - sucht unterbewertete Qualitätsunternehmen mit Burggraben",
    "munger-style": "Quality Investor - fokussiert auf Business-Moat und Management-Qualität",
    "burry-style": "Contrarian Deep-Dive - sucht übersehene Risiken und Fehlbewertungen",
    "wood-style": "Innovation/Growth - investiert in disruptive Technologien und Wandel",
    "ackman-style": "Catalyst/Activist - sucht Katalysatoren für Wertfreisetzung",
    "risk-manager": "Risk Manager - Portfolio-Schutz, Drawdown-Begrenzung, Korrelationen",
    "portfolio-manager": "Portfolio Manager - Synthese, Entscheidungsfindung, Positionssizing"
}


def create_agent_vote(agent_id: str, snapshot_id: str, vote: str,
                      rationale: str, evidence_refs: list[str],
                      counterargument: str, assumptions: dict,
                      missing_data: list[str], invalidation_conditions: list[str]) -> AgentVote:
    """Factory function to create a validated AgentVote."""
    return AgentVote(
        agent_id=agent_id,
        snapshot_id=snapshot_id,
        vote=vote,
        rationale=rationale,
        evidence_refs=evidence_refs,
        counterargument=counterargument,
        assumptions=assumptions,
        missing_data=missing_data,
        invalidation_conditions=invalidation_conditions
    )


def load_snapshot(path: str) -> list[dict]:
    """Load snapshot from JSONL file."""
    snapshot = []
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                snapshot.append(json.loads(line))
    return snapshot


def get_snapshot_id(snapshot: list[dict]) -> str:
    """Extract snapshot ID from first item."""
    if snapshot:
        ticker = snapshot[0].get("ticker", "UNKNOWN")
        filing_date = snapshot[0].get("filing_date", "").replace("-", "")
        return f"{ticker}_{filing_date}"
    return "UNKNOWN_00000000"


# --- Agent Simulation Functions (for demo/testing) ---
# In production, these would be replaced by actual sub-agent calls

def simulate_buffett_vote(snapshot: list[dict], snapshot_id: str) -> AgentVote:
    """Simulate Buffett-style value vote."""
    # Extract key metrics from snapshot
    fcf = None
    roe = None
    debt_to_equity = None

    for item in snapshot:
        if item.get("line_item") == "Free Cash Flow":
            fcf = item.get("value")
        elif item.get("line_item") == "ROE":
            roe = item.get("value")
        elif item.get("line_item") == "Debt to Equity":
            debt_to_equity = item.get("value")

    # Simple heuristic: BUY if FCF > 0, ROE > 15%, D/E < 0.5
    vote = "HOLD"
    rationale_parts = []

    if fcf and fcf > 0:
        rationale_parts.append(f"Positiver FCF ({fcf:,.0f})")
    else:
        rationale_parts.append("Kein/negativer FCF")

    if roe and roe > 0.15:
        rationale_parts.append(f"Hohe ROE ({roe*100:.1f}%)")
    elif roe is not None:
        rationale_parts.append(f"ROE ({roe*100:.1f}%) unter 15%")

    if debt_to_equity and debt_to_equity < 0.5:
        rationale_parts.append(f"Niedrige Verschuldung (D/E: {debt_to_equity:.2f})")
    elif debt_to_equity is not None:
        rationale_parts.append(f"Hohe Verschuldung (D/E: {debt_to_equity:.2f})")

    if fcf and fcf > 0 and roe and roe > 0.15 and debt_to_equity and debt_to_equity < 0.5:
        vote = "BUY"
    elif (fcf is not None and fcf <= 0) or (debt_to_equity is not None and debt_to_equity > 1.0):
        vote = "SELL"

    return create_agent_vote(
        agent_id="buffett-style",
        snapshot_id=snapshot_id,
        vote=vote,
        rationale="; ".join(rationale_parts) + ". Kauf mit Sicherheitsmarge wenn intrinsischer Wert > Kurs.",
        evidence_refs=[f"10-K:{item.get('filing_date')}:{item.get('statement')}" for item in snapshot[:3]],
        counterargument="Markt könnte Qualitätsunternehmen dauerhaft höher bewerten; Zinsänderungsrisiko bei DCF.",
        assumptions={"fcf_growth": "8%", "discount_rate": "10%", "terminal_growth": "2.5%"},
        missing_data=[k for k, v in {"FCF": fcf, "ROE": roe, "D/E": debt_to_equity}.items() if v is None],
        invalidation_conditions=["FCF wird negativ", "ROE fällt unter 10%", "D/E steigt über 1.0"]
    )


def simulate_munger_vote(snapshot: list[dict], snapshot_id: str) -> AgentVote:
    """Simulate Munger-style quality vote."""
    moat = None
    management_quality = None
    roic = None

    for item in snapshot:
        if item.get("line_item") == "Economic Moat":
            moat = item.get("value")
        elif item.get("line_item") == "Management Quality":
            management_quality = item.get("value")
        elif item.get("line_item") == "ROIC":
            roic = item.get("value")

    vote = "HOLD"
    rationale_parts = []

    if moat and moat in ["wide", "Wide"]:
        rationale_parts.append("Breiter Burggraben (Wide Moat)")
        vote = "BUY"
    elif moat and moat in ["narrow", "Narrow"]:
        rationale_parts.append("Schmaler Burggraben (Narrow Moat)")
    else:
        rationale_parts.append("Kein klarer Burggraben identifiziert")

    if roic and roic > 0.20:
        rationale_parts.append(f"Exzellentes ROIC ({roic*100:.1f}%)")
    elif roic is not None:
        rationale_parts.append(f"ROIC ({roic*100:.1f}%)")

    if management_quality and management_quality in ["excellent", "Exzellent"]:
        rationale_parts.append("Exzellentes Management")
    elif management_quality:
        rationale_parts.append(f"Management: {management_quality}")

    if vote != "BUY" and (moat is None or moat not in ["wide", "Wide"]):
        vote = "HOLD"

    return create_agent_vote(
        agent_id="munger-style",
        snapshot_id=snapshot_id,
        vote=vote,
        rationale="; ".join(rationale_parts) + ". Qualität über Quantität; langfristiger Besitzer.",
        evidence_refs=[f"10-K:{item.get('filing_date')}:{item.get('statement')}" for item in snapshot[:3]],
        counterargument="Qualitätsprämie kann überbezahlt sein; disruptive Bedrohung für Moat.",
        assumptions={"moat_duration": "10+ Jahre", "reinvestment_rate": "70%"},
        missing_data=[k for k, v in {"Moat": moat, "ROIC": roic, "Management": management_quality}.items() if v is None],
        invalidation_conditions=["Moat verschlechtert sich auf 'none'", "ROIC fällt unter WACC", "Management-Wechsel"]
    )


def simulate_burry_vote(snapshot: list[dict], snapshot_id: str) -> AgentVote:
    """Simulate Burry-style contrarian deep-dive vote."""
    # Look for red flags: accounting anomalies, hidden liabilities, cycle peaks
    red_flags = []
    green_flags = []

    for item in snapshot:
        li = item.get("line_item", "").lower()
        val = item.get("value")

        if "receivable" in li and "revenue" in li and val and val > 1.5:
            red_flags.append(f"Hohe Forderungen/Umsatz ({val:.2f})")
        if "inventory" in li and val and val > 1.0:
            red_flags.append(f"Hohe Lagerbestände")
        if "goodwill" in li and "asset" in li and val and val > 0.3:
            red_flags.append(f"Hoher Goodwill/Asset-Ratio ({val:.2f})")
        if "cash conversion" in li and val and val < 0.8:
            red_flags.append(f"Niedrige Cash Conversion ({val:.2f})")

        if "fcf" in li and "margin" in li and val and val > 0.15:
            green_flags.append(f"Hohe FCF-Marge ({val*100:.1f}%)")

    vote = "HOLD"
    if len(red_flags) >= 2:
        vote = "SELL"
    elif len(green_flags) >= 1 and len(red_flags) == 0:
        vote = "BUY"

    rationale_parts = red_flags + green_flags
    if not rationale_parts:
        rationale_parts.append("Keine auffälligen Anomalien in den Bilanzdaten")

    return create_agent_vote(
        agent_id="burry-style",
        snapshot_id=snapshot_id,
        vote=vote,
        rationale="; ".join(rationale_parts) + ". Tiefenanalyse der Bilanzqualität und Zyklus-Position.",
        evidence_refs=[f"10-K:{item.get('filing_date')}:{item.get('statement')}" for item in snapshot[:3]],
        counterargument="Bilanzanomalien können temporär sein; Markt preist bekannte Risiken ein.",
        assumptions={"accounting_quality": "normal", "cycle_position": "mid"},
        missing_data=[item.get("line_item") for item in snapshot if item.get("value") is None],
        invalidation_conditions=["Bilanzqualität verbessert sich", "Zyklus dreht positiv", "Katalysator für Re-Rating"]
    )


def simulate_wood_vote(snapshot: list[dict], snapshot_id: str) -> AgentVote:
    """Simulate Wood-style innovation/growth vote."""
    revenue_growth = None
    tam = None
    r_and_d = None

    for item in snapshot:
        if item.get("line_item") == "Revenue Growth":
            revenue_growth = item.get("value")
        elif item.get("line_item") == "TAM":
            tam = item.get("value")
        elif item.get("line_item") == "R&D to Revenue":
            r_and_d = item.get("value")

    vote = "HOLD"
    rationale_parts = []

    if revenue_growth and revenue_growth > 0.20:
        rationale_parts.append(f"Hohes Umsatzwachstum ({revenue_growth*100:.1f}%)")
        vote = "BUY"
    elif revenue_growth is not None:
        rationale_parts.append(f"Umsatzwachstum ({revenue_growth*100:.1f}%)")

    if tam and tam > 1e11:
        rationale_parts.append(f"Riesiger TAM (${tam/1e9:.0f}B)")
    elif tam is not None:
        rationale_parts.append(f"TAM (${tam/1e9:.0f}B)")

    if r_and_d and r_and_d > 0.15:
        rationale_parts.append(f"Hohe F&E-Quote ({r_and_d*100:.1f}%)")
    elif r_and_d is not None:
        rationale_parts.append(f"F&E-Quote ({r_and_d*100:.1f}%)")

    if vote != "BUY" and (revenue_growth is None or revenue_growth < 0.15):
        vote = "HOLD"

    return create_agent_vote(
        agent_id="wood-style",
        snapshot_id=snapshot_id,
        vote=vote,
        rationale="; ".join(rationale_parts) + ". Investition in disruptive Innovation und exponentielles Wachstum.",
        evidence_refs=[f"10-K:{item.get('filing_date')}:{item.get('statement')}" for item in snapshot[:3]],
        counterargument="Wachstum kann überbewertet sein; Wettbewerb und Regulierung als Risiken.",
        assumptions={"growth_duration": "5+ Jahre", "margin_expansion": "yes"},
        missing_data=[k for k, v in {"Revenue Growth": revenue_growth, "TAM": tam, "R&D%": r_and_d}.items() if v is None],
        invalidation_conditions=["Wachstum bricht unter 15% ein", "TAM schrumpft", "Konkurrenz erobert Marktanteile"]
    )


def simulate_ackman_vote(snapshot: list[dict], snapshot_id: str) -> AgentVote:
    """Simulate Ackman-style catalyst/activist vote."""
    catalyst = None
    undervaluation = None
    activist_potential = None

    for item in snapshot:
        if item.get("line_item") == "Catalyst":
            catalyst = item.get("value")
        elif item.get("line_item") == "Undervaluation":
            undervaluation = item.get("value")
        elif item.get("line_item") == "Activist Potential":
            activist_potential = item.get("value")

    vote = "HOLD"
    rationale_parts = []

    if catalyst:
        rationale_parts.append(f"Katalysator identifiziert: {catalyst}")
        vote = "BUY"
    else:
        rationale_parts.append("Kein klarer Katalysator sichtbar")

    if undervaluation and undervaluation > 0.30:
        rationale_parts.append(f"Starke Unterbewertung ({undervaluation*100:.0f}%)")
        vote = "BUY"
    elif undervaluation is not None:
        rationale_parts.append(f"Unterbewertung ({undervaluation*100:.0f}%)")

    if activist_potential and activist_potential in ["high", "Hoch"]:
        rationale_parts.append("Hohes Aktivisten-Potenzial")
    elif activist_potential:
        rationale_parts.append(f"Aktivisten-Potenzial: {activist_potential}")

    return create_agent_vote(
        agent_id="ackman-style",
        snapshot_id=snapshot_id,
        vote=vote,
        rationale="; ".join(rationale_parts) + ". Konzentrierte Wette auf Wertfreisetzung durch Katalysator.",
        evidence_refs=[f"10-K:{item.get('filing_date')}:{item.get('statement')}" for item in snapshot[:3]],
        counterargument="Katalysator materialisiert sich nicht; Markt bleibt irrational lange.",
        assumptions={"catalyst_timeline": "12-18 Monate", "success_probability": "60%"},
        missing_data=[k for k, v in {"Catalyst": catalyst, "Undervaluation": undervaluation, "Activist Potential": activist_potential}.items() if v is None],
        invalidation_conditions=["Katalysator verzögert/entfällt", "Aktienkurs steigt vor Realisierung", "Gegenangebot scheitert"]
    )


def simulate_risk_manager_vote(snapshot: list[dict], snapshot_id: str) -> AgentVote:
    """Simulate Risk Manager vote - portfolio protection focus."""
    volatility = None
    beta = None
    correlation = None
    var = None

    for item in snapshot:
        if item.get("line_item") == "Volatility":
            volatility = item.get("value")
        elif item.get("line_item") == "Beta":
            beta = item.get("value")
        elif item.get("line_item") == "Portfolio Correlation":
            correlation = item.get("value")
        elif item.get("line_item") == "VaR 95%":
            var = item.get("value")

    vote = "HOLD"
    rationale_parts = []

    risk_flags = 0
    if volatility and volatility > 0.30:
        rationale_parts.append(f"Hohe Volatilität ({volatility*100:.1f}%)")
        risk_flags += 1
    elif volatility is not None:
        rationale_parts.append(f"Volatilität ({volatility*100:.1f}%)")

    if beta and beta > 1.3:
        rationale_parts.append(f"Hohes Beta ({beta:.2f}) - verstärkt Marktrisiko")
        risk_flags += 1
    elif beta is not None:
        rationale_parts.append(f"Beta ({beta:.2f})")

    if correlation and correlation > 0.7:
        rationale_parts.append(f"Hohe Korrelation zum Portfolio ({correlation:.2f})")
        risk_flags += 1
    elif correlation is not None:
        rationale_parts.append(f"Portfolio-Korrelation ({correlation:.2f})")

    if var and var > 0.05:
        rationale_parts.append(f"Hoher VaR 95% ({var*100:.1f}%)")
        risk_flags += 1

    if risk_flags >= 2:
        vote = "SELL"
    elif risk_flags == 0:
        vote = "BUY"

    rationale = "; ".join(rationale_parts) + ". Risikobudgetierung und Portfolio-Schutz im Fokus."

    return create_agent_vote(
        agent_id="risk-manager",
        snapshot_id=snapshot_id,
        vote=vote,
        rationale=rationale,
        evidence_refs=[f"Risk Model:{item.get('filing_date')}:{item.get('statement')}" for item in snapshot[:3]],
        counterargument="Risikometrken sind rückwärtsgerichtet; Diversifikation kann Einzelrisiken mildern.",
        assumptions={"portfolio_var_limit": "5%", "max_position": "20%", "max_correlation": "0.7"},
        missing_data=[k for k, v in {"Volatility": volatility, "Beta": beta, "Correlation": correlation, "VaR": var}.items() if v is None],
        invalidation_conditions=["Volatilität normalisiert sich", "Korrelation sinkt", "Portfolio-Diversifikation verbessert"]
    )


def simulate_portfolio_manager_vote(snapshot: list[dict], snapshot_id: str,
                                     other_votes: list[AgentVote]) -> AgentVote:
    """Simulate Portfolio Manager synthesis vote."""
    # Count other votes
    buy_count = sum(1 for v in other_votes if v.vote == "BUY")
    sell_count = sum(1 for v in other_votes if v.vote == "SELL")
    hold_count = sum(1 for v in other_votes if v.vote == "HOLD")

    # Portfolio manager follows majority but can override for sizing/portfolio fit
    if buy_count >= 4:
        vote = "BUY"
        rationale = f"Klare Kauf-Mehrheit ({buy_count}/6). Portfolio-Fit geprüft, Positionssizing genehmigt."
    elif sell_count >= 4:
        vote = "SELL"
        rationale = f"Klare Verkaufs-Mehrheit ({sell_count}/6). Risiko zu hoch, Position reduzieren/vermeiden."
    elif buy_count > sell_count:
        vote = "BUY"
        rationale = f"Leichte Kauf-Tendenz ({buy_count} vs {sell_count}). Kleine Starter-Position."
    elif sell_count > buy_count:
        vote = "SELL"
        rationale = f"Leichte Verkaufs-Tendenz ({sell_count} vs {buy_count}). Keine Neupositionierung."
    else:
        vote = "HOLD"
        rationale = f"Pattsituation ({buy_count} BUY, {sell_count} SELL, {hold_count} HOLD). Abwarten."

    return create_agent_vote(
        agent_id="portfolio-manager",
        snapshot_id=snapshot_id,
        vote=vote,
        rationale=rationale,
        evidence_refs=[f"Synthesis: {v.agent_id}={v.vote}" for v in other_votes],
        counterargument="Synthese kann Einzelmeinungen überlagern; Minderheitsmeinung kann richtig sein.",
        assumptions={"portfolio_weight_max": "10%", "entry_staggering": "3 Tranchen"},
        missing_data=["Endgültige Positionsgröße nach Risk-Manager-Freigabe"],
        invalidation_conditions=["Marktregime-Wechsel", "Liquiditätsbedarf im Portfolio", "Bessere Opportunitätskosten"]
    )


def run_all_agents(snapshot: list[dict]) -> list[AgentVote]:
    """
    Run all 7 agents on a snapshot and return their votes.
    In production, each agent would be a separate sub-agent call.
    """
    snapshot_id = get_snapshot_id(snapshot)

    # Run first 6 agents independently
    votes = [
        simulate_buffett_vote(snapshot, snapshot_id),
        simulate_munger_vote(snapshot, snapshot_id),
        simulate_burry_vote(snapshot, snapshot_id),
        simulate_wood_vote(snapshot, snapshot_id),
        simulate_ackman_vote(snapshot, snapshot_id),
        simulate_risk_manager_vote(snapshot, snapshot_id),
    ]

    # Portfolio manager sees other votes
    pm_vote = simulate_portfolio_manager_vote(snapshot, snapshot_id, votes)
    votes.append(pm_vote)

    return votes


def run_vote(snapshot_path: str) -> VoteTally:
    """
    Main entry point: load snapshot, run all agents, tally votes.
    """
    snapshot = load_snapshot(snapshot_path)
    votes = run_all_agents(snapshot)
    return tally(votes)


if __name__ == "__main__":
    import sys
    from pathlib import Path

    if len(sys.argv) > 1 and sys.argv[1] == "--snapshot":
        snapshot_path = sys.argv[2]
    else:
        snapshot_path = Path(__file__).parent.parent / "data" / "snapshot_demo.jsonl"

    if not Path(snapshot_path).exists():
        print(f"Snapshot not found: {snapshot_path}")
        sys.exit(1)

    result = run_vote(str(snapshot_path))

    print("\n" + "="*70)
    print("BUFFETTFUND - VOTING RESULTS")
    print("="*70)
    print(f"\nSnapshot: {result.votes[0].snapshot_id if result.votes else 'N/A'}")
    print(f"Required for Majority: {result.required_for_majority}")
    print("-"*70)

    for vote in result.votes:
        role = AGENT_ROLES.get(vote.agent_id, vote.agent_id)
        print(f"\n{vote.agent_id:20s} | {vote.vote:6s} | {role}")
        print(f"  Rationale: {vote.rationale[:120]}...")
        print(f"  Counter:   {vote.counterargument[:100]}...")

    print("\n" + "-"*70)
    print(f"TALLY: BUY={result.counts['BUY']}  HOLD={result.counts['HOLD']}  SELL={result.counts['SELL']}  ABSTAIN={result.counts['ABSTAIN']}")
    print(f"MAJORITY: {'YES' if result.majority else 'NO'}  ->  {result.direction}")
    print("="*70)