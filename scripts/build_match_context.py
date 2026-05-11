#!/usr/bin/env python3
"""
build_match_context.py — Generate match memory context from two team YAML profiles

Reads two team profiles and produces a combined match context document
that highlights: key long-term factors, market bias watches, risk flags,
and motivation asymmetries.

Usage:
    .venv/bin/python scripts/build_match_context.py --home Everton --away Liverpool
    .venv/bin/python scripts/build_match_context.py --home Everton --away Liverpool --dry-run
"""

import argparse
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    print("[ERROR] pyyaml required. Install with: pip install pyyaml")
    sys.exit(1)

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

from openai import OpenAI

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "db" / "ares_memory.sqlite"
PROFILES_DIR = PROJECT_ROOT / "outputs" / "team_profiles"
CONTEXTS_DIR = PROJECT_ROOT / "outputs" / "match_contexts"

DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

MATCH_CONTEXT_SYSTEM_PROMPT = """You are a football match analysis AI. Your task is to produce a **Match Memory Context** by combining two teams' long-term memory profiles.

This context is NOT a prediction. It does NOT suggest betting outcomes. It is a structured summary of long-term factors, biases, and risks that a human analyst should be aware of when approaching this match.

## Output Format (YAML)

```yaml
match:
  home_team: <name>
  away_team: <name>
  generated_at: <ISO datetime>
  memory_versions:
    home: <version>
    away: <version>

key_long_term_factors:
  - factor: <description>
    source: <home|away|both>
    confidence: <low|medium|high>
    evidence: <brief citation>

motivation_asymmetry:
  description: <narrative of motivation differences>
  home_advantage_factors:
    - <factor>
  away_advantage_factors:
    - <factor>
  neutral_factors:
    - <factor>

market_bias_watch:
  - bias: <description>
    direction: <home_undervalued|away_undervalued|over_total|under_total|draw_undervalued>
    confidence: <low|medium|high>

risk_flags:
  - risk: <description>
    severity: <low|medium|high>
    source: <home|away|both>

tactical_considerations:
  - aspect: <description>
    implication: <what this means for the match>

open_questions_for_analyst:
  - <question that needs current data to answer>

confidence_summary:
  overall_context_quality: <low|medium|high>
  data_freshness: <stale|recent|current>
  needs_human_validation: <true|false>
```

## Rules
- Only use information from the provided team profiles
- Do NOT predict scores, winners, or outcomes
- Focus on STRUCTURAL factors that persist across matches
- Mark confidence levels honestly
- Flag when two profiles contradict each other
- Separate what you KNOW from what you're UNCERTAIN about
"""


VALID_GATE_STATUSES = {"usable", "weak"}


def check_memory_gate(profile: dict, team_key: str) -> tuple:
    """Check if a team profile passes the memory gate.
    
    Returns (passes: bool, status: str, reason: str)
    Placeholder profiles MUST NOT enter runtime injection.
    """
    gate = profile.get("memory_gate", {})
    status = gate.get("status", "unknown")
    reason = gate.get("reason", "No memory_gate field in profile")

    if status in VALID_GATE_STATUSES:
        return True, status, reason
    elif status == "placeholder":
        return False, status, f"BLOCKED: {reason}"
    elif status == "stale":
        return False, status, f"BLOCKED: {reason}"
    elif status == "conflict":
        return False, status, f"BLOCKED: {reason}"
    else:
        # Unknown status — treat as weak (allow with warning)
        return True, status, f"WARNING: Unknown gate status '{status}'. {reason}"


def load_team_profile(team_key: str, league: str = "EPL") -> dict:
    """Load a team's YAML profile."""
    profile_path = PROFILES_DIR / league / f"{team_key.title()}.memory.yaml"
    if not profile_path.exists():
        # Try alternative paths
        for alt_league in ["EPL", "Premier League", "English Premier League"]:
            alt_path = PROFILES_DIR / alt_league / f"{team_key.title()}.memory.yaml"
            if alt_path.exists():
                profile_path = alt_path
                break
        else:
            return None

    with open(profile_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data


def load_team_memory_card(team_key: str, league: str = "EPL") -> str:
    """Load a team's Markdown memory card for additional context."""
    card_path = PROJECT_ROOT / "memory_cards" / league / f"{team_key.title()}.md"
    if card_path.exists():
        return card_path.read_text(encoding="utf-8")
    return ""


def build_user_prompt(home_key: str, away_key: str,
                       home_profile: dict, away_profile: dict,
                       home_card: str, away_card: str) -> str:
    """Build the user prompt with both team profiles."""
    parts = [
        f"# Match Context Request",
        f"Home Team: {home_key.title()}",
        f"Away Team: {away_key.title()}",
        f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
        "",
        "---",
        "",
        f"## {home_key.title()} — YAML Runtime Profile",
        "```yaml",
        yaml.dump(home_profile, default_flow_style=False, allow_unicode=True),
        "```",
        "",
    ]

    if home_card:
        # Truncate memory card to avoid token overflow
        truncated = home_card[:4000] + "\n\n[...truncated...]" if len(home_card) > 4000 else home_card
        parts.extend([
            f"## {home_key.title()} — Memory Card (excerpt)",
            truncated,
            "",
        ])

    parts.extend([
        "---",
        "",
        f"## {away_key.title()} — YAML Runtime Profile",
        "```yaml",
        yaml.dump(away_profile, default_flow_style=False, allow_unicode=True),
        "```",
        "",
    ])

    if away_card:
        truncated = away_card[:4000] + "\n\n[...truncated...]" if len(away_card) > 4000 else away_card
        parts.extend([
            f"## {away_key.title()} — Memory Card (excerpt)",
            truncated,
            "",
        ])

    parts.extend([
        "---",
        "",
        "Please generate the Match Memory Context in YAML format.",
    ])

    return "\n".join(parts)


def call_llm(system_prompt: str, user_prompt: str, model: str = None) -> str:
    """Call the OpenAI-compatible API."""
    client = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_BASE_URL"),
    )

    model = model or DEFAULT_MODEL
    print(f"  [LLM] Calling model: {model}")

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=4000,
    )

    return response.choices[0].message.content


def extract_yaml_from_response(response_text: str) -> str:
    """Extract YAML content from LLM response."""
    # Try to find YAML in code blocks
    yaml_match = re.search(r"```(?:yaml)?\s*\n(.*?)```", response_text, re.DOTALL)
    if yaml_match:
        return yaml_match.group(1).strip()

    # Try to find YAML starting with 'match:'
    match_start = re.search(r"\n(match:)", response_text)
    if match_start:
        return response_text[match_start.start():].strip()

    return response_text.strip()


def write_context(home_key: str, away_key: str, yaml_content: str, league: str = "EPL") -> str:
    """Write match context to disk."""
    date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    ctx_dir = CONTEXTS_DIR / league
    ctx_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{date_str}-{home_key.title()}-vs-{away_key.title()}.yaml"
    ctx_path = ctx_dir / filename
    ctx_path.write_text(yaml_content, encoding="utf-8")
    print(f"  [OUT] Match context: {ctx_path}")
    return str(ctx_path)


def main():
    parser = argparse.ArgumentParser(description="Build match memory context from two team profiles")
    parser.add_argument("--home", required=True, help="Home team key")
    parser.add_argument("--away", required=True, help="Away team key")
    parser.add_argument("--league", default="EPL", help="League (default: EPL)")
    parser.add_argument("--model", default=None, help=f"LLM model (default: {DEFAULT_MODEL})")
    parser.add_argument("--dry-run", action="store_true", help="Build prompt but don't call LLM")
    parser.add_argument("--no-memory-cards", action="store_true", help="Skip loading memory cards (YAML only)")
    args = parser.parse_args()

    home_key = args.home.lower()
    away_key = args.away.lower()
    model = args.model or DEFAULT_MODEL

    print(f"[MATCH CONTEXT] {home_key.title()} vs {away_key.title()}")
    print(f"[MATCH CONTEXT] League: {args.league}")
    print(f"[MATCH CONTEXT] Model: {model}")

    # Load profiles
    home_profile = load_team_profile(home_key, args.league)
    away_profile = load_team_profile(away_key, args.league)

    if not home_profile:
        print(f"[ERROR] No YAML profile found for: {home_key}")
        print(f"  Expected at: {PROFILES_DIR / args.league / f'{home_key.title()}.memory.yaml'}")
        sys.exit(1)
    if not away_profile:
        print(f"[ERROR] No YAML profile found for: {away_key}")
        print(f"  Expected at: {PROFILES_DIR / args.league / f'{away_key.title()}.memory.yaml'}")
        sys.exit(1)

    print(f"  [OK] Home profile: {home_key} (v{home_profile.get('memory_version', '?')})")
    print(f"  [OK] Away profile: {away_key} (v{away_profile.get('memory_version', '?')})")

    # Memory gate checks
    home_passes, home_gate_status, home_gate_reason = check_memory_gate(home_profile, home_key)
    away_passes, away_gate_status, away_gate_reason = check_memory_gate(away_profile, away_key)

    print(f"  [GATE] Home ({home_key}): {home_gate_status} — {home_gate_reason}")
    print(f"  [GATE] Away ({away_key}): {away_gate_status} — {away_gate_reason}")

    if not home_passes:
        print(f"\n[BLOCKED] Home team '{home_key}' profile is '{home_gate_status}'. Cannot generate match context.")
        print(f"  Reason: {home_gate_reason}")
        print(f"  Fix: Regenerate the profile with real source documents before using in analysis.")
        sys.exit(2)
    if not away_passes:
        print(f"\n[BLOCKED] Away team '{away_key}' profile is '{away_gate_status}'. Cannot generate match context.")
        print(f"  Reason: {away_gate_reason}")
        print(f"  Fix: Regenerate the profile with real source documents before using in analysis.")
        sys.exit(2)

    # Load memory cards for richer context
    home_card = "" if args.no_memory_cards else load_team_memory_card(home_key, args.league)
    away_card = "" if args.no_memory_cards else load_team_memory_card(away_key, args.league)
    if home_card:
        print(f"  [OK] Home memory card loaded ({len(home_card)} chars)")
    if away_card:
        print(f"  [OK] Away memory card loaded ({len(away_card)} chars)")

    # Build prompt
    user_prompt = build_user_prompt(home_key, away_key, home_profile, away_profile, home_card, away_card)
    print(f"  [OK] Prompt built ({len(user_prompt)} chars)")

    if args.dry_run:
        dry_path = PROJECT_ROOT / "data" / "cache" / f"match_ctx_{home_key}_vs_{away_key}_dry.md"
        dry_path.parent.mkdir(parents=True, exist_ok=True)
        dry_path.write_text(
            f"## System Prompt\n\n{MATCH_CONTEXT_SYSTEM_PROMPT}\n\n## User Prompt\n\n{user_prompt}",
            encoding="utf-8",
        )
        print(f"\n[DRY RUN] Prompt saved to: {dry_path}")
        return

    # Call LLM
    try:
        response_text = call_llm(MATCH_CONTEXT_SYSTEM_PROMPT, user_prompt, model)
        print(f"  [OK] LLM response received ({len(response_text)} chars)")

        yaml_content = extract_yaml_from_response(response_text)
        print(f"  [OK] YAML extracted ({len(yaml_content)} chars)")

        # Write output
        ctx_path = write_context(home_key, away_key, yaml_content, args.league)

        print(f"\n[SUCCESS] Match context generated")
        print(f"  Output: {ctx_path}")

    except Exception as e:
        print(f"\n[ERROR] Match context generation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
