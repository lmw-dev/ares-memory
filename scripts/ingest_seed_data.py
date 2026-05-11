#!/usr/bin/env python3
"""
ingest_seed_data.py — Import seed source documents into Ares Memory DB

Usage:
    .venv/bin/python scripts/ingest_seed_data.py
    .venv/bin/python scripts/ingest_seed_data.py --team Everton
    .venv/bin/python scripts/ingest_seed_data.py --from-file data/raw/seed_everton.yaml
"""

import argparse
import hashlib
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "db" / "ares_memory.sqlite"


def get_db(db_path: Path = DB_PATH):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def register_team(conn, team_key: str, name: str, league: str, country: str = None, url: str = None):
    """Register a team in the teams table (upsert)."""
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO teams (team_key, name, league, country, official_url, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(team_key) DO UPDATE SET
             name=excluded.name, league=excluded.league, country=excluded.country,
             official_url=excluded.official_url, updated_at=excluded.updated_at""",
        (team_key, name, league, country, url, now, now),
    )
    conn.commit()
    print(f"  [OK] Team registered: {team_key} ({name})")


def ingest_source_document(conn, doc: dict):
    """Ingest a single source document."""
    now = datetime.now(timezone.utc).isoformat()

    # Compute text hash for dedup
    content = doc.get("content", "")
    text_hash = hashlib.sha256(content.encode()).hexdigest()[:16]

    # Check for existing
    existing = conn.execute(
        "SELECT id FROM source_documents WHERE doc_key = ?", (doc["doc_key"],)
    ).fetchone()
    if existing:
        print(f"  [SKIP] Already exists: {doc['doc_key']}")
        return False

    # Save raw content to file
    raw_dir = PROJECT_ROOT / "data" / "raw" / doc.get("doc_type", "misc")
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_path = raw_dir / f"{doc['doc_key']}.md"
    raw_path.write_text(content, encoding="utf-8")

    # Estimate tokens (rough: 1 token ≈ 4 chars for English)
    token_estimate = len(content) // 4

    conn.execute(
        """INSERT INTO source_documents
           (doc_key, team_key, doc_type, title, url, source, published_at,
            captured_at, language, raw_path, text_hash, token_estimate, quality_score, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            doc["doc_key"],
            doc.get("team_key"),
            doc.get("doc_type", "unknown"),
            doc.get("title"),
            doc.get("url"),
            doc.get("source"),
            doc.get("published_at"),
            now,
            doc.get("language", "en"),
            str(raw_path),
            text_hash,
            token_estimate,
            doc.get("quality_score", 0.5),
            "imported",
        ),
    )
    print(f"  [OK] Ingested: {doc['doc_key']} ({token_estimate} est. tokens)")
    return True


def load_seed_file(seed_path: Path):
    """Load seed documents from a YAML file."""
    if yaml is None:
        raise ImportError("pyyaml is required for --from-file. Install with: pip install pyyaml")
    with open(seed_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_everton_seed():
    """Build default Everton seed documents (inline)."""
    return {
        "team": {
            "team_key": "everton",
            "name": "Everton",
            "league": "EPL",
            "country": "England",
            "url": "https://www.evertonfc.com",
        },
        "documents": [
            {
                "doc_key": "everton_profile_2025",
                "team_key": "everton",
                "doc_type": "profile",
                "title": "Everton FC — Club Profile & Recent History (2023-2025)",
                "source": "manual_research",
                "language": "en",
                "quality_score": 0.7,
                "content": """# Everton FC — Club Profile & Recent History

## Club Identity
- Founded: 1878
- Stadium: Goodison Park (moving to Everton Stadium at Bramley-Moore Dock)
- Nickname: The Toffees
- League: English Premier League
- Traditional standing: Historic "Big Four/Six" member, recent decline

## Recent Season Summary (2023-2025)

### 2023-24 Season
- Manager: Sean Dyche (appointed January 2023)
- Final position: 15th (survived relegation)
- Points: 40 (after points deduction — started with -10 for FFP breach, reduced to -8 on appeal)
- Style: Defensive, low-block, set-piece reliant, physical
- Key issue: Financial instability, ownership uncertainty (Farhad Moshiri era ending)
- Notable: Despite points deduction, showed strong survival mentality

### 2024-25 Season
- Manager: Sean Dyche → David Moyes (appointed January 2025)
- Ownership: The Friedkin Group completed takeover (December 2024)
- Final position: 14th (survived, but continued mid-to-low table struggles)
- Style under Dyche: Same defensive low-block, limited attacking output
- Style under Moyes: Slight shift to more possession-based, still pragmatic
- Key issue: Transition period — new ownership, new manager, squad rebuild needed
- Stadium: Final season at Goodison Park before Bramley-Moore Dock move

## Tactical DNA (Recent Seasons)
- Formation: Primarily 4-4-1-1 or 4-5-1 under Dyche; 4-2-3-1 under Moyes
- Defensive approach: Deep block, compact shape, concede territory
- Attacking approach: Direct, set-piece focused, limited build-up play
- xG profile: Consistently underperforming xG in attack; xGA often lower than goals conceded (good GK saves)
- Set pieces: Major goal source — often 30-40% of goals from dead balls
- Pressing: Low intensity press (PPDA often >12), sit deep and absorb

## Motivation Patterns
- Relegation battle mode: Very high intensity when threatened — historical survival streaks
- Derby intensity: Liverpool derbies are emotionally charged; often overperform in derbies relative to form
- Post-deduction resilience: 2023-24 showed strong "us against the world" mentality after points deduction
- Low motivation in mid-table dead rubbers: Tendency to drop points when safe

## Market Bias Indicators
- Public tends to underestimate Everton in survival-pressure home matches
- Home underdog resilience: Often undervalued at Goodison Park (historically strong home record)
- Away form: Consistently poor — market often correctly prices this
- Derby bias: Public may overreact to Liverpool's superiority; Everton derbies are closer than odds suggest

## Home/Away Personality
- Home: Aggressive, physical, crowd-driven, better defensive record
- Away: Passive, deeper block, significantly worse results
- Goodison Park factor: Historically a difficult ground; crowd is a measurable factor

## Pressure Behavior
- High pressure (relegation zone): Tend to respond with improved effort and results
- Low pressure (safe mid-table): Often switch off, drop unexpected points
- Manager under pressure: Dyche's tenure showed the team can rally when stakes are highest

## Key Personnel Notes
- Jordan Pickford: England #1, crucial shot-stopper, high save percentage
- Defensive organization: Generally well-organized under Dyche; set-piece vulnerability still exists
- Attacking limitations: Lack of consistent goal threat from open play
- Squad depth: Thin — injuries to key players have outsized impact

## Financial & Ownership Context
- FFP issues led to points deductions in 2023-24
- Farhad Moshiri ownership era (2016-2024): High spending, poor recruitment, financial instability
- The Friedkin Group takeover (Dec 2024): Stabilizing ownership, but long-term rebuild needed
- Bramley-Moore Dock stadium: Major capital project, revenue implications

## Confidence Notes
- Tactical and motivation patterns: Medium-high confidence (based on 2+ seasons of consistent behavior)
- Market bias claims: Medium confidence (requires further validation with odds data)
- Post-takeover trajectory: Low confidence (only ~6 months under new ownership + Moyes)
- Need more data: 2025-26 season results, new signings impact, stadium move effect
""",
            },
            {
                "doc_key": "everton_motivation_2024_25",
                "team_key": "everton",
                "doc_type": "analysis",
                "title": "Everton Motivation & Pressure Analysis 2024-25",
                "source": "manual_research",
                "language": "en",
                "quality_score": 0.6,
                "content": """# Everton Motivation & Pressure Analysis — 2024-25 Season

## Survival Pressure Dynamics

### Key Observation
Everton's 2024-25 season followed a familiar pattern: poor run of form → survival pressure mounts → improved results in final weeks.

### Evidence
- Mid-season (Oct-Dec 2024): Poor form under Dyche, goals drying up, defensive but conceding late
- Manager change (Jan 2025): Moyes brought in as "safe hands" — immediate bounce
- Late season: Enough quality to survive, but never truly comfortable
- Pattern repeats from 2023-24: Team performs better when stakes are existential

### Implication for Future Matches
- When Everton are in or near the relegation zone, motivation is measurably higher
- Home matches under survival pressure: Expect defensive intensity, set-piece threat, low-scoring games
- When safe: Motivation drops, particularly in away fixtures

## Derby Motivation

### Merseyside Derby
- Always a high-motivation fixture regardless of league position
- Everton tend to overperform their baseline in derbies
- Historical record is poor but individual match performances are often closer than form suggests
- Crowd factor at Goodison is significant

## Post-Points-Deduction Mentality (2023-24)
- The -8 points deduction created an "us against the world" narrative
- Players and fans united — measurable improvement in effort and results post-deduction
- This is a specific historical context, not a repeatable pattern

## David Moyes Factor
- Moyes brings stability and pragmatism
- Known for organizing defensively compact teams
- Not a high-pressing or attacking innovator
- His Everton return carries emotional weight (previous successful tenure 2002-2013)
- May extract slightly higher motivation from players due to legacy status

## Confidence Assessment
- Survival pressure pattern: Medium-high (consistent across multiple seasons)
- Derby overperformance: Medium (sample size limited)
- Moyes motivation effect: Low (insufficient data since Jan 2025 appointment)
""",
            },
            {
                "doc_key": "everton_market_bias_notes",
                "team_key": "everton",
                "doc_type": "market_analysis",
                "title": "Everton — Market Bias & Odds Behavior Notes",
                "source": "manual_research",
                "language": "en",
                "quality_score": 0.5,
                "content": """# Everton — Market Bias & Odds Behavior Notes

## Public Perception Bias

### Brand Discount
- Everton are historically a "big club" but recent results don't match
- Public may still give them some brand credit in odds pricing
- This creates a potential overvaluation in some fixtures

### Survival Undervaluation
- When Everton are deep in a relegation fight, the market sometimes underestimates their home form
- Goodison Park under survival pressure is a different proposition than Everton in a mid-table dead rubber
- This is a specific market mispricing opportunity

### Away Form Discount
- Market correctly prices Everton's poor away form
- Less likely to find value against Everton away — market is generally efficient here

## Set-Piece Dependency
- Everton score a disproportionate number of goals from set pieces
- This is relevant for over/under markets and both-teams-to-score
- Set-piece goals can be "lumpy" — may create false signals about attacking improvement

## Manager Change Effects
- Post-Dyche (defensive) to Moyes (pragmatic): Not a dramatic style shift
- Market may initially misprice the "new manager bounce" — needs to be tracked
- Moyes is a known quantity — less likely for dramatic mispricing vs. an unknown manager

## Open Questions
- How will the market react to Everton at Bramley-Moore Dock? (new stadium effect unknown)
- Will Friedkin Group investment change squad quality enough to shift market pricing?
- Need actual odds data to validate these hypotheses

## Confidence Assessment
- Brand discount: Medium
- Survival undervaluation: Medium (needs odds data validation)
- Away form discount: High (consistent pattern)
- Set-piece dependency: Medium-high (statistically observable)
""",
            },
        ],
    }


def build_liverpool_seed():
    """Build Liverpool seed documents by reading from raw files."""
    raw_dir = PROJECT_ROOT / "data" / "raw"

    def read_raw(subdir, filename):
        path = raw_dir / subdir / filename
        if path.exists():
            return path.read_text(encoding="utf-8")
        return ""

    return {
        "team": {
            "team_key": "liverpool",
            "name": "Liverpool",
            "league": "EPL",
            "country": "England",
            "url": "https://www.liverpoolfc.com",
        },
        "documents": [
            {
                "doc_key": "liverpool_profile_2025",
                "team_key": "liverpool",
                "doc_type": "profile",
                "title": "Liverpool FC — Club Profile & Recent History (2023-2025)",
                "source": "manual_research",
                "language": "en",
                "quality_score": 0.7,
                "content": read_raw("profile", "liverpool_profile_2025.md"),
            },
            {
                "doc_key": "liverpool_motivation_2024_25",
                "team_key": "liverpool",
                "doc_type": "analysis",
                "title": "Liverpool Motivation & Pressure Analysis 2024-25",
                "source": "manual_research",
                "language": "en",
                "quality_score": 0.6,
                "content": read_raw("analysis", "liverpool_motivation_2024_25.md"),
            },
            {
                "doc_key": "liverpool_market_bias_notes",
                "team_key": "liverpool",
                "doc_type": "market_analysis",
                "title": "Liverpool — Market Bias & Odds Behavior Notes",
                "source": "manual_research",
                "language": "en",
                "quality_score": 0.5,
                "content": read_raw("market_analysis", "liverpool_market_bias_notes.md"),
            },
        ],
    }


SEED_BUILDERS = {
    "everton": build_everton_seed,
    "liverpool": build_liverpool_seed,
}


def main():
    parser = argparse.ArgumentParser(description="Import seed data into Ares Memory")
    parser.add_argument("--team", type=str, default="Everton", help="Team to seed")
    parser.add_argument("--from-file", type=str, help="Path to seed YAML file")
    parser.add_argument("--db-path", type=str, default=str(DB_PATH))
    args = parser.parse_args()

    db_path = Path(args.db_path)
    print(f"[INGEST] Seed Data Import")
    print(f"[INGEST] DB: {db_path}")

    conn = get_db(db_path)

    if args.from_file:
        seed = load_seed_file(Path(args.from_file))
    else:
        team_key = args.team.lower()
        builder = SEED_BUILDERS.get(team_key)
        if not builder:
            print(f"[ERROR] No built-in seed for team: {args.team}")
            print(f"  Available: {', '.join(SEED_BUILDERS.keys())}")
            conn.close()
            sys.exit(1)
        seed = builder()

    # Register team
    t = seed["team"]
    register_team(conn, t["team_key"], t["name"], t["league"], t.get("country"), t.get("url"))

    # Ingest documents
    imported = 0
    skipped = 0
    for doc in seed["documents"]:
        if ingest_source_document(conn, doc):
            imported += 1
        else:
            skipped += 1

    conn.commit()
    conn.close()

    print(f"\n[SUMMARY] Imported: {imported}, Skipped: {skipped}, Total docs: {len(seed['documents'])}")


if __name__ == "__main__":
    main()
