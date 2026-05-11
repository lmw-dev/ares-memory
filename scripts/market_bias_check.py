#!/usr/bin/env python3
"""
market_bias_check.py — Validate memory market bias hypotheses against match results + odds

Usage:
    .venv/bin/python scripts/market_bias_check.py --team Everton
    .venv/bin/python scripts/market_bias_check.py --team Everton --league EPL
    .venv/bin/python scripts/market_bias_check.py --team Everton --dry-run

Reads:
    - Team YAML profile (market_bias section)
    - matches table (team's match results)
    - odds_snapshots table (closing odds)
Outputs:
    - records/market_bias/EPL/{team}_market_bias_v0.md
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    print("[ERROR] pyyaml required")
    sys.exit(1)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "db" / "ares_memory.sqlite"
PROFILES_DIR = PROJECT_ROOT / "outputs" / "team_profiles"
OUTPUT_DIR = PROJECT_ROOT / "records" / "market_bias"


def get_db(db_path: Path = DB_PATH):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def load_profile(team_key: str, league: str = "EPL") -> dict:
    path = PROFILES_DIR / league / f"{team_key.title()}.memory.yaml"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_team_matches(conn, team_key: str) -> list:
    """Get all matches involving this team."""
    rows = conn.execute("""
        SELECT * FROM matches
        WHERE home_team_key = ? OR away_team_key = ?
        ORDER BY match_date
    """, (team_key, team_key)).fetchall()
    return [dict(r) for r in rows]


def get_team_odds(conn, team_key: str, market_type: str = None) -> list:
    """Get all odds snapshots for matches involving this team."""
    if market_type:
        rows = conn.execute("""
            SELECT o.* FROM odds_snapshots o
            JOIN matches m ON o.match_key = m.match_key
            WHERE (m.home_team_key = ? OR m.away_team_key = ?)
            AND o.market_type = ?
            ORDER BY m.match_date
        """, (team_key, team_key, market_type)).fetchall()
    else:
        rows = conn.execute("""
            SELECT o.* FROM odds_snapshots o
            JOIN matches m ON o.match_key = m.match_key
            WHERE (m.home_team_key = ? OR m.away_team_key = ?)
            ORDER BY m.match_date
        """, (team_key, team_key)).fetchall()
    return [dict(r) for r in rows]


def implied_prob(odds: float) -> float:
    """Convert decimal odds to implied probability."""
    if odds and odds > 0:
        return 1.0 / odds
    return 0.0


def analyze_home_record(matches: list, team_key: str) -> dict:
    """Analyze home match record."""
    home_matches = [m for m in matches if m["home_team_key"] == team_key]
    if not home_matches:
        return {"count": 0}

    wins = sum(1 for m in home_matches if m["home_score"] > m["away_score"])
    draws = sum(1 for m in home_matches if m["home_score"] == m["away_score"])
    losses = sum(1 for m in home_matches if m["home_score"] < m["away_score"])
    goals_for = sum(m["home_score"] for m in home_matches)
    goals_against = sum(m["away_score"] for m in home_matches)

    return {
        "count": len(home_matches),
        "wins": wins, "draws": draws, "losses": losses,
        "win_rate": wins / len(home_matches) if home_matches else 0,
        "points": wins * 3 + draws,
        "ppg": (wins * 3 + draws) / len(home_matches) if home_matches else 0,
        "goals_for": goals_for, "goals_against": goals_against,
        "gd": goals_for - goals_against,
    }


def analyze_away_record(matches: list, team_key: str) -> dict:
    """Analyze away match record."""
    away_matches = [m for m in matches if m["away_team_key"] == team_key]
    if not away_matches:
        return {"count": 0}

    wins = sum(1 for m in away_matches if m["away_score"] > m["home_score"])
    draws = sum(1 for m in away_matches if m["away_score"] == m["home_score"])
    losses = sum(1 for m in away_matches if m["away_score"] < m["home_score"])
    goals_for = sum(m["away_score"] for m in away_matches)
    goals_against = sum(m["home_score"] for m in away_matches)

    return {
        "count": len(away_matches),
        "wins": wins, "draws": draws, "losses": losses,
        "win_rate": wins / len(away_matches) if away_matches else 0,
        "points": wins * 3 + draws,
        "ppg": (wins * 3 + draws) / len(away_matches) if away_matches else 0,
        "goals_for": goals_for, "goals_against": goals_against,
        "gd": goals_for - goals_against,
    }


def analyze_underdog_performance(matches: list, odds_list: list, team_key: str) -> dict:
    """Analyze performance when team was the underdog (higher odds than opponent)."""
    underdog_matches = []

    for match in matches:
        match_key = match["match_key"]
        match_odds = [o for o in odds_list if o["match_key"] == match_key and o["market_type"] == "1x2"]
        if not match_odds:
            continue

        odds = match_odds[0]
        is_home = match["home_team_key"] == team_key

        if is_home:
            team_odds = odds["home_odds"]
            opp_odds = odds["away_odds"]
        else:
            team_odds = odds["away_odds"]
            opp_odds = odds["home_odds"]

        if not team_odds or not opp_odds:
            continue

        # Team is underdog if their odds are higher
        if team_odds > opp_odds:
            if is_home:
                won = match["home_score"] > match["away_score"]
                drew = match["home_score"] == match["away_score"]
            else:
                won = match["away_score"] > match["home_score"]
                drew = match["away_score"] == match["home_score"]

            underdog_matches.append({
                "match_key": match_key,
                "team_odds": team_odds,
                "opp_odds": opp_odds,
                "implied_prob": implied_prob(team_odds),
                "won": won,
                "drew": drew,
                "result": "W" if won else ("D" if drew else "L"),
            })

    if not underdog_matches:
        return {"count": 0}

    wins = sum(1 for m in underdog_matches if m["won"])
    draws = sum(1 for m in underdog_matches if m["drew"])
    avg_implied = sum(m["implied_prob"] for m in underdog_matches) / len(underdog_matches)
    actual_rate = (wins + draws * 0.5) / len(underdog_matches)

    return {
        "count": len(underdog_matches),
        "wins": wins, "draws": draws,
        "losses": len(underdog_matches) - wins - draws,
        "avg_implied_prob": avg_implied,
        "actual_positive_result_rate": actual_rate,
        "beats_market": actual_rate > avg_implied,
        "matches": underdog_matches,
    }


def analyze_favorite_performance(matches: list, odds_list: list, team_key: str) -> dict:
    """Analyze performance when team was the favorite."""
    favorite_matches = []

    for match in matches:
        match_key = match["match_key"]
        match_odds = [o for o in odds_list if o["match_key"] == match_key and o["market_type"] == "1x2"]
        if not match_odds:
            continue

        odds = match_odds[0]
        is_home = match["home_team_key"] == team_key

        if is_home:
            team_odds = odds["home_odds"]
            opp_odds = odds["away_odds"]
        else:
            team_odds = odds["away_odds"]
            opp_odds = odds["home_odds"]

        if not team_odds or not opp_odds:
            continue

        # Team is favorite if their odds are lower
        if team_odds < opp_odds:
            if is_home:
                won = match["home_score"] > match["away_score"]
                drew = match["home_score"] == match["away_score"]
            else:
                won = match["away_score"] > match["home_score"]
                drew = match["away_score"] == match["home_score"]

            favorite_matches.append({
                "match_key": match_key,
                "team_odds": team_odds,
                "opp_odds": opp_odds,
                "implied_prob": implied_prob(team_odds),
                "won": won,
                "drew": drew,
                "result": "W" if won else ("D" if drew else "L"),
            })

    if not favorite_matches:
        return {"count": 0}

    wins = sum(1 for m in favorite_matches if m["won"])
    draws = sum(1 for m in favorite_matches if m["drew"])
    avg_implied = sum(m["implied_prob"] for m in favorite_matches) / len(favorite_matches)
    actual_rate = (wins + draws * 0.5) / len(favorite_matches)

    return {
        "count": len(favorite_matches),
        "wins": wins, "draws": draws,
        "losses": len(favorite_matches) - wins - draws,
        "avg_implied_prob": avg_implied,
        "actual_win_rate": actual_rate,
        "underperforms_market": actual_rate < avg_implied,
        "matches": favorite_matches,
    }


def analyze_over_under(matches: list, odds_list: list, team_key: str) -> dict:
    """Analyze over/under performance."""
    ou_matches = []

    for match in matches:
        match_key = match["match_key"]
        match_odds = [o for o in odds_list if o["match_key"] == match_key and o["market_type"] == "over_under"]
        if not match_odds:
            continue

        odds = match_odds[0]
        line = odds["over_under_line"]
        if not line:
            continue

        total_goals = match["home_score"] + match["away_score"]
        ou_matches.append({
            "match_key": match_key,
            "line": line,
            "total_goals": total_goals,
            "over": total_goals > line,
            "under": total_goals < line,
            "push": total_goals == line,
        })

    if not ou_matches:
        return {"count": 0}

    overs = sum(1 for m in ou_matches if m["over"])
    unders = sum(1 for m in ou_matches if m["under"])
    pushes = sum(1 for m in ou_matches if m["push"])

    return {
        "count": len(ou_matches),
        "overs": overs, "unders": unders, "pushes": pushes,
        "over_rate": overs / len(ou_matches) if ou_matches else 0,
        "avg_goals": sum(m["total_goals"] for m in ou_matches) / len(ou_matches) if ou_matches else 0,
        "matches": ou_matches,
    }


def generate_report(team_key: str, league: str, profile: dict,
                    home: dict, away: dict, underdog: dict, favorite: dict,
                    ou: dict) -> str:
    """Generate the market bias validation report."""
    bias = profile.get("market_bias", {})
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        f"# Market Bias Validation — {team_key.title()}",
        "",
        f"**Generated:** {now}",
        f"**League:** {league}",
        f"**Profile Version:** {profile.get('memory_version', '?')}",
        f"**Data Source:** matches + odds_snapshots tables",
        "",
        "---",
        "",
        "## 1. Documented Biases (from Memory Profile)",
        "",
    ]

    for key, val in bias.items():
        lines.append(f"- **{key}:** {val}")

    lines.extend(["", "---", ""])

    # Home/Away Record
    lines.extend([
        "## 2. Home/Away Record",
        "",
        "### Home",
        "",
    ])
    if home["count"] > 0:
        lines.extend([
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Matches | {home['count']} |",
            f"| W-D-L | {home['wins']}-{home['draws']}-{home['losses']} |",
            f"| Win Rate | {home['win_rate']:.1%} |",
            f"| Points/Game | {home['ppg']:.2f} |",
            f"| Goals For-Against | {home['goals_for']}-{home['goals_against']} (GD: {home['gd']:+d}) |",
            "",
        ])
    else:
        lines.append("No home match data available.\n")

    lines.append("### Away\n")
    if away["count"] > 0:
        lines.extend([
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Matches | {away['count']} |",
            f"| W-D-L | {away['wins']}-{away['draws']}-{away['losses']} |",
            f"| Win Rate | {away['win_rate']:.1%} |",
            f"| Points/Game | {away['ppg']:.2f} |",
            f"| Goals For-Against | {away['goals_for']}-{away['goals_against']} (GD: {away['gd']:+d}) |",
            "",
        ])
    else:
        lines.append("No away match data available.\n")

    # Home/Away verdict
    if home["count"] > 0 and away["count"] > 0:
        home_better = home["ppg"] > away["ppg"]
        bias_claim = bias.get("away_form_discount", False)
        if bias_claim and home_better:
            verdict = "**SUPPORTED** — Home PPG significantly higher than Away PPG."
        elif bias_claim and not home_better:
            verdict = "**WEAKENED** — Away PPG not significantly worse than Home PPG."
        else:
            verdict = f"Home PPG: {home['ppg']:.2f} vs Away PPG: {away['ppg']:.2f}"
        lines.extend([f"**Verdict (away_form_discount):** {verdict}", ""])

    lines.extend(["---", ""])

    # Underdog Performance
    lines.extend(["## 3. Underdog Performance", ""])
    if underdog["count"] > 0:
        lines.extend([
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Matches as underdog | {underdog['count']} |",
            f"| W-D-L | {underdog['wins']}-{underdog['draws']}-{underdog['losses']} |",
            f"| Avg implied probability | {underdog['avg_implied_prob']:.1%} |",
            f"| Actual positive result rate | {underdog['actual_positive_result_rate']:.1%} |",
            f"| Beats market? | {'YES' if underdog['beats_market'] else 'NO'} |",
            "",
            "| Match | Team Odds | Opp Odds | Implied | Result |",
            "|-------|-----------|----------|---------|--------|",
        ])
        for m in underdog["matches"]:
            lines.append(
                f"| {m['match_key']} | {m['team_odds']:.2f} | {m['opp_odds']:.2f} | "
                f"{m['implied_prob']:.1%} | {m['result']} |"
            )
        lines.append("")

        bias_claim = bias.get("public_underestimation_in_survival_games", False) or \
                     bias.get("home_underdog_resilience", "")
        if underdog["beats_market"]:
            verdict = "**SUPPORTED** — Team performs better than market expects as underdog."
        else:
            verdict = "**WEAKENED** — Team does not beat market expectations as underdog."
        lines.extend([f"**Verdict:** {verdict}", ""])
    else:
        lines.append("No underdog match data with odds available.\n")

    lines.extend(["---", ""])

    # Favorite Performance
    lines.extend(["## 4. Favorite Performance", ""])
    if favorite["count"] > 0:
        lines.extend([
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Matches as favorite | {favorite['count']} |",
            f"| W-D-L | {favorite['wins']}-{favorite['draws']}-{favorite['losses']} |",
            f"| Avg implied probability | {favorite['avg_implied_prob']:.1%} |",
            f"| Actual win rate | {favorite['actual_win_rate']:.1%} |",
            f"| Underperforms market? | {'YES' if favorite['underperforms_market'] else 'NO'} |",
            "",
        ])
        if favorite["underperforms_market"]:
            verdict = "**SUPPORTED** — Team underperforms market expectations as favorite (overvalued)."
        else:
            verdict = "**WEAKENED** — Team meets or exceeds market expectations as favorite."
        lines.extend([f"**Verdict:** {verdict}", ""])
    else:
        lines.append("No favorite match data with odds available.\n")

    lines.extend(["---", ""])

    # Over/Under
    lines.extend(["## 5. Over/Under Analysis", ""])
    if ou["count"] > 0:
        lines.extend([
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Matches with O/U odds | {ou['count']} |",
            f"| Over / Under / Push | {ou['overs']} / {ou['unders']} / {ou['pushes']} |",
            f"| Over rate | {ou['over_rate']:.1%} |",
            f"| Avg total goals | {ou['avg_goals']:.2f} |",
            "",
        ])
        if ou["over_rate"] > 0.55:
            lines.append("Tendency: **Over** — more matches exceed the line than under it.")
        elif ou["over_rate"] < 0.45:
            lines.append("Tendency: **Under** — more matches fall below the line than over it.")
        else:
            lines.append("Tendency: **Neutral** — roughly balanced over/under.")
        lines.append("")
    else:
        lines.append("No over/under match data available.\n")

    lines.extend(["---", ""])

    # Summary
    lines.extend([
        "## 6. Summary",
        "",
        "| Bias Hypothesis | Data Available | Verdict |",
        "|-----------------|---------------|---------|",
    ])

    # Check each bias
    if home["count"] > 0 and away["count"] > 0:
        lines.append(f"| away_form_discount | ✅ | {'SUPPORTED' if home['ppg'] > away['ppg'] + 0.5 else 'WEAKENED/INCONCLUSIVE'} |")

    if underdog["count"] > 0:
        lines.append(f"| public_underestimation | ✅ | {'SUPPORTED' if underdog['beats_market'] else 'WEAKENED'} |")

    if favorite["count"] > 0:
        lines.append(f"| favorite_overvaluation | ✅ | {'SUPPORTED' if favorite['underperforms_market'] else 'WEAKENED'} |")

    if ou["count"] > 0:
        lines.append(f"| over_under_tendency | ✅ | {'OVER' if ou['over_rate'] > 0.55 else ('UNDER' if ou['over_rate'] < 0.45 else 'NEUTRAL')} |")

    lines.extend([
        "",
        "## 7. Limitations",
        "",
        "- Sample size is small — conclusions are indicative, not definitive",
        "- Odds data is closing odds only — no line movement analysis",
        "- No xG data available — can't separate luck from quality",
        "- Contextual factors (relegation status, injuries, motivation) not controlled for",
        "- Market bias hypotheses may be time-dependent (season phase, manager tenure)",
        "",
        "---",
        "",
        f"*Report generated by market_bias_check.py on {now}*",
    ])

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Validate market bias hypotheses")
    parser.add_argument("--team", required=True, help="Team key (e.g. Everton)")
    parser.add_argument("--league", default="EPL", help="League (default: EPL)")
    parser.add_argument("--db-path", type=str, default=str(DB_PATH))
    parser.add_argument("--dry-run", action="store_true", help="Analyze but don't write output")
    args = parser.parse_args()

    team_key = args.team.lower()
    league = args.league

    print(f"[BIAS CHECK] Team: {team_key.title()}")
    print(f"[BIAS CHECK] League: {league}")

    # Load profile
    profile = load_profile(team_key, league)
    if not profile:
        print(f"[ERROR] No profile found for {team_key}")
        sys.exit(1)

    bias = profile.get("market_bias", {})
    print(f"  [OK] Profile loaded — {len(bias)} bias hypotheses")
    for k, v in bias.items():
        print(f"    - {k}: {v}")

    # Connect DB
    conn = get_db(Path(args.db_path))

    # Get matches
    matches = get_team_matches(conn, team_key)
    print(f"  [OK] Matches found: {len(matches)}")

    # Get odds
    odds_1x2 = get_team_odds(conn, team_key, "1x2")
    odds_ou = get_team_odds(conn, team_key, "over_under")
    print(f"  [OK] Odds: {len(odds_1x2)} (1x2), {len(odds_ou)} (over/under)")

    # Analyze
    home = analyze_home_record(matches, team_key)
    away = analyze_away_record(matches, team_key)
    underdog = analyze_underdog_performance(matches, odds_1x2, team_key)
    favorite = analyze_favorite_performance(matches, odds_1x2, team_key)
    ou = analyze_over_under(matches, odds_1x2 + odds_ou, team_key)

    print(f"\n  [RESULTS]")
    if home["count"] > 0:
        print(f"    Home: {home['wins']}W-{home['draws']}D-{home['losses']}L ({home['ppg']:.2f} PPG)")
    if away["count"] > 0:
        print(f"    Away: {away['wins']}W-{away['draws']}D-{away['losses']}L ({away['ppg']:.2f} PPG)")
    if underdog["count"] > 0:
        print(f"    Underdog: {underdog['count']} matches, beats_market={underdog['beats_market']}")
    if favorite["count"] > 0:
        print(f"    Favorite: {favorite['count']} matches, underperforms={favorite['underperforms_market']}")
    if ou["count"] > 0:
        print(f"    O/U: {ou['overs']}O-{ou['unders']}U-{ou['pushes']}P (avg {ou['avg_goals']:.1f} goals)")

    # Generate report
    report = generate_report(team_key, league, profile, home, away, underdog, favorite, ou)

    if args.dry_run:
        print(f"\n[DRY RUN] Report would be written to: records/market_bias/{league}/{team_key}_market_bias_v0.md")
        print(f"  Report length: {len(report)} chars")
    else:
        out_dir = OUTPUT_DIR / league
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{team_key}_market_bias_v0.md"
        out_path.write_text(report, encoding="utf-8")
        print(f"\n[OUTPUT] {out_path}")

    conn.close()


if __name__ == "__main__":
    main()
