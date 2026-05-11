#!/usr/bin/env python3
"""
compare_memory_vs_baseline.py — Run baseline vs memory-enriched analysis comparison

Selects N matches and generates two analyses for each:
1. Baseline (no memory) — generic football analysis
2. With memory — analysis using team memory profiles

Usage:
    .venv/bin/python scripts/compare_memory_vs_baseline.py
    .venv/bin/python scripts/compare_memory_vs_baseline.py --dry-run
"""

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

try:
    import yaml
except ImportError:
    print("[ERROR] pyyaml required")
    sys.exit(1)

from openai import OpenAI

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILES_DIR = PROJECT_ROOT / "outputs" / "team_profiles"
MEMORY_CARDS_DIR = PROJECT_ROOT / "memory_cards"

DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# 3 test matches — all involve Everton
TEST_MATCHES = [
    {
        "id": "everton_vs_liverpool_derby",
        "description": "Everton vs Liverpool — Merseyside Derby (home)",
        "home": "everton",
        "away": "liverpool",
        "context": "Merseyside derby at Everton's ground. Late season. Everton fighting relegation.",
    },
    {
        "id": "everton_vs_arsenal_home",
        "description": "Everton vs Arsenal — Home match vs title challenger",
        "home": "everton",
        "away": "arsenal",
        "context": "Everton at home against a title-challenging Arsenal. Everton in mid-table, not safe but not in immediate danger.",
    },
    {
        "id": "everton_away_wolves",
        "description": "Wolves vs Everton — Away match vs fellow struggler",
        "home": "wolves",
        "away": "everton",
        "context": "Everton away to Wolves. Both teams in relegation zone. Early season. Desperate match.",
    },
]

BASELINE_SYSTEM = """You are a football match analyst. Provide a structured pre-match analysis for the following fixture.

Focus on:
1. Tactical expectations
2. Key factors that could influence the match
3. Risk flags for the analyst
4. Market bias considerations

You have NO prior team memory or profiles. Base your analysis only on:
- General knowledge of these teams
- The match context provided
- Common football patterns

Be honest about what you DON'T know. Mark confidence levels."""

MEMORY_SYSTEM = """You are a football match analyst with access to long-term team memory profiles.

You have been provided with:
- Team YAML profiles (machine-readable memory)
- Team memory cards (detailed evidence-based analysis)

Use these memory profiles to provide a STRUCTURED pre-match analysis. Focus on:
1. Tactical expectations — informed by both teams' documented tactical DNA
2. Key factors — especially long-term patterns that persist across matches
3. Risk flags — from the memory profiles
4. Market bias considerations — documented biases for both teams
5. Motivation asymmetry — based on documented motivation patterns

IMPORTANT:
- Distinguish what you KNOW from memory vs. what you're INFERRING
- Flag when memory confidence is low
- Do NOT fabricate information not in the profiles
- Mark confidence levels"""


def load_profile(team_key: str, league: str = "EPL") -> dict:
    path = PROFILES_DIR / league / f"{team_key.title()}.memory.yaml"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_memory_card(team_key: str, league: str = "EPL") -> str:
    path = MEMORY_CARDS_DIR / league / f"{team_key.title()}.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def call_llm(system: str, user: str, model: str = None) -> str:
    client = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_BASE_URL"),
    )
    model = model or DEFAULT_MODEL
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.3,
        max_tokens=4000,
    )
    return response.choices[0].message.content


def build_baseline_prompt(match: dict) -> str:
    return f"""Match: {match['description']}
Context: {match['context']}

Home Team: {match['home'].title()}
Away Team: {match['away'].title()}

Please provide your pre-match analysis."""


def build_memory_prompt(match: dict) -> str:
    parts = [
        f"Match: {match['description']}",
        f"Context: {match['context']}",
        "",
    ]

    for side, key in [("Home", match["home"]), ("Away", match["away"])]:
        profile = load_profile(key)
        card = load_memory_card(key)

        if profile:
            parts.append(f"## {side} Team: {key.title()} — YAML Profile")
            parts.append("```yaml")
            parts.append(yaml.dump(profile, default_flow_style=False, allow_unicode=True))
            parts.append("```")
            parts.append("")

        if card:
            truncated = card[:4000] + "\n\n[...truncated...]" if len(card) > 4000 else card
            parts.append(f"## {side} Team: {key.title()} — Memory Card (excerpt)")
            parts.append(truncated)
            parts.append("")

    parts.append("Please provide your pre-match analysis based on these memory profiles.")
    return "\n".join(parts)


def run_comparison(matches: list, model: str = None, dry_run: bool = False):
    """Run the comparison experiment."""
    results = []

    for i, match in enumerate(matches):
        print(f"\n{'='*60}")
        print(f"Match {i+1}/{len(matches)}: {match['description']}")
        print(f"{'='*60}")

        # Baseline
        print(f"\n  [BASELINE] Building prompt...")
        baseline_prompt = build_baseline_prompt(match)
        print(f"  [BASELINE] Prompt: {len(baseline_prompt)} chars")

        if dry_run:
            print(f"  [BASELINE] DRY RUN — would call LLM")
            baseline_response = "[DRY RUN — no LLM call]"
        else:
            print(f"  [BASELINE] Calling LLM...")
            baseline_response = call_llm(BASELINE_SYSTEM, baseline_prompt, model)
            print(f"  [BASELINE] Response: {len(baseline_response)} chars")

        # Memory
        print(f"\n  [MEMORY] Building prompt...")
        memory_prompt = build_memory_prompt(match)
        print(f"  [MEMORY] Prompt: {len(memory_prompt)} chars")

        if dry_run:
            print(f"  [MEMORY] DRY RUN — would call LLM")
            memory_response = "[DRY RUN — no LLM call]"
        else:
            print(f"  [MEMORY] Calling LLM...")
            memory_response = call_llm(MEMORY_SYSTEM, memory_prompt, model)
            print(f"  [MEMORY] Response: {len(memory_response)} chars")

        results.append({
            "match": match,
            "baseline": {
                "prompt_chars": len(baseline_prompt),
                "response": baseline_response,
                "response_chars": len(baseline_response),
            },
            "memory": {
                "prompt_chars": len(memory_prompt),
                "response": memory_response,
                "response_chars": len(memory_response),
            },
        })

    return results


def save_results(results: list, output_path: Path):
    """Save comparison results to a structured file."""
    lines = [
        "# Baseline vs Memory — Comparison Results",
        "",
        f"**Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"**Model:** {os.getenv('OPENAI_MODEL', DEFAULT_MODEL)}",
        f"**Matches:** {len(results)}",
        "",
        "---",
        "",
    ]

    for i, r in enumerate(results):
        match = r["match"]
        lines.extend([
            f"## Match {i+1}: {match['description']}",
            "",
            f"**Context:** {match['context']}",
            "",
            "### Baseline Analysis (No Memory)",
            "",
            f"*Prompt size: {r['baseline']['prompt_chars']} chars | Response: {r['baseline']['response_chars']} chars*",
            "",
            r["baseline"]["response"],
            "",
            "---",
            "",
            "### Memory-Enriched Analysis",
            "",
            f"*Prompt size: {r['memory']['prompt_chars']} chars | Response: {r['memory']['response_chars']} chars*",
            "",
            r["memory"]["response"],
            "",
            "---",
            "",
        ])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[OUTPUT] Results saved to: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Baseline vs Memory comparison experiment")
    parser.add_argument("--model", default=None, help=f"LLM model (default: {DEFAULT_MODEL})")
    parser.add_argument("--dry-run", action="store_true", help="Build prompts but don't call LLM")
    parser.add_argument("--output", default=None, help="Output file path")
    args = parser.parse_args()

    output_path = Path(args.output) if args.output else (
        PROJECT_ROOT / "data" / "cache" / "comparison_results.md"
    )

    print(f"[EXPERIMENT] Baseline vs Memory Comparison")
    print(f"[EXPERIMENT] Matches: {len(TEST_MATCHES)}")
    print(f"[EXPERIMENT] Model: {args.model or DEFAULT_MODEL}")
    print(f"[EXPERIMENT] Dry run: {args.dry_run}")

    results = run_comparison(TEST_MATCHES, args.model, args.dry_run)
    save_results(results, output_path)

    print(f"\n[SUCCESS] Comparison experiment complete")


if __name__ == "__main__":
    main()
