#!/usr/bin/env python3
"""
synthesize_team_memory.py — Generate team memory card + YAML profile from source documents

Usage:
    .venv/bin/python scripts/synthesize_team_memory.py --team Everton
    .venv/bin/python scripts/synthesize_team_memory.py --team Everton --dry-run
    .venv/bin/python scripts/synthesize_team_memory.py --team Everton --model gpt-4o
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Load .env if available
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

from openai import OpenAI

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "db" / "ares_memory.sqlite"
MEMORY_CARDS_DIR = PROJECT_ROOT / "memory_cards"
PROFILES_DIR = PROJECT_ROOT / "outputs" / "team_profiles"

# Default model — can be overridden with --model or OPENAI_MODEL env var
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

SYNTHESIS_SYSTEM_PROMPT = """You are a football analysis AI specializing in building long-term team memory profiles.

Your task: Given source documents about a football team, produce TWO outputs:

1. **Markdown Memory Card** — A comprehensive, evidence-based team profile for long-term reference.
2. **YAML Runtime Profile** — A machine-readable compressed profile for match-day analysis.

## Memory Card Structure (Markdown)
The memory card MUST include these sections:
1. Core Identity
2. Tactical DNA
3. Motivation Pattern
4. Market Bias
5. Home/Away Personality
6. Pressure Behavior
7. Coach/Management Influence
8. Evidence Index
9. Confidence & Open Questions
10. Change Log

## Rules
- Every claim must reference a source document (use [doc_key] citations)
- Distinguish long-term patterns from short-term fluctuations
- Mark confidence levels: high / medium / low
- Do NOT fabricate information not present in the source documents
- Separate FACT from INTERPRETATION explicitly
- If evidence is insufficient for a section, say so explicitly

## YAML Profile Format
The YAML profile must include:
```yaml
team: <team_name>
league: <league>
memory_version: <YYYY-MM-vN>
last_updated: <YYYY-MM-DD>
memory_gate:
  status: <usable|weak|placeholder|stale|conflict>
  reason: <why this status was assigned>
  source_doc_count: <number>
  total_token_estimate: <number>
identity:
  pressure_resilience: <low|medium|high|very_high>
  emotional_volatility: <low|medium|medium_high|high>
  attacking_ceiling: <low|medium|high>
  defensive_organization: <low|medium|high>
motivation:
  relegation_battle: <low|medium|high|very_high>
  meaningless_match: <low|medium|high>
  derby_intensity: <low|medium|high|very_high>
  european_competition: <low|medium|high|very_high>
market_bias:
  public_underestimation_in_survival_games: <true|false>
  home_underdog_resilience: <low|medium|medium_high|high>
  away_form_discount: <true|false>
  set_piece_dependency: <low|medium|high>
risk_flags:
  - <flag1>
  - <flag2>
confidence:
  overall: <low|medium|high>
  factual_accuracy: <low|medium|high>
  inference_strength: <low|medium|high>
  evidence_depth: <low|medium|high>
  needs_review: <true|false>
open_questions:
  - <question1>
  - <question2>
```

## Output Format
Return your response in EXACTLY this format (use these exact delimiters):

---BEGIN_MEMORY_CARD---
<Markdown content here>
---END_MEMORY_CARD---

---BEGIN_YAML_PROFILE---
<YAML content here>
---END_YAML_PROFILE---
"""


def get_db(db_path: Path = DB_PATH):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def fetch_team_docs(conn, team_key: str) -> list:
    """Fetch all imported source documents for a team."""
    rows = conn.execute(
        "SELECT * FROM source_documents WHERE team_key = ? AND status IN ('imported', 'new') ORDER BY doc_key",
        (team_key,),
    ).fetchall()
    return [dict(r) for r in rows]


def fetch_team_info(conn, team_key: str) -> dict:
    """Fetch team metadata."""
    row = conn.execute("SELECT * FROM teams WHERE team_key = ?", (team_key,)).fetchone()
    return dict(row) if row else None


def read_raw_content(raw_path: str) -> str:
    """Read raw document content from file."""
    p = Path(raw_path)
    if p.exists():
        return p.read_text(encoding="utf-8")
    return ""


def build_user_prompt(team_info: dict, docs: list) -> str:
    """Build the user prompt with all source documents."""
    parts = [
        f"# Team: {team_info['name']} ({team_info['league']})",
        f"# Country: {team_info.get('country', 'Unknown')}",
        "",
        "## Source Documents",
        "",
    ]

    for doc in docs:
        content = read_raw_content(doc["raw_path"])
        parts.append(f"### Document: {doc['doc_key']}")
        parts.append(f"- Type: {doc['doc_type']}")
        parts.append(f"- Title: {doc.get('title', 'N/A')}")
        parts.append(f"- Source: {doc.get('source', 'N/A')}")
        parts.append(f"- Quality Score: {doc.get('quality_score', 'N/A')}")
        parts.append(f"- Content:")
        parts.append(content)
        parts.append("")

    parts.append("---")
    parts.append("Please generate the Memory Card and YAML Profile based on these documents.")
    parts.append(f"Current date: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}")
    parts.append(f"Memory version: {datetime.now(timezone.utc).strftime('%Y-%m')}-v1")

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
        max_tokens=8000,
    )

    return response.choices[0].message.content


def parse_response(response_text: str) -> tuple:
    """Parse LLM response into memory card (md) and YAML profile."""
    # Extract memory card
    md_match = re.search(
        r"---BEGIN_MEMORY_CARD---\s*\n(.*?)\n\s*---END_MEMORY_CARD---",
        response_text,
        re.DOTALL,
    )
    # Extract YAML profile
    yaml_match = re.search(
        r"---BEGIN_YAML_PROFILE---\s*\n(.*?)\n\s*---END_YAML_PROFILE---",
        response_text,
        re.DOTALL,
    )

    md_content = md_match.group(1).strip() if md_match else None
    yaml_content = yaml_match.group(1).strip() if yaml_match else None

    # Fallback: if delimiters not found, try to split by YAML header
    if not md_content and not yaml_content:
        # Try to find YAML block starting with 'team:'
        yaml_start = re.search(r"\n(team:)", response_text)
        if yaml_start:
            md_content = response_text[: yaml_start.start()].strip()
            yaml_content = response_text[yaml_start.start() :].strip()
        else:
            md_content = response_text.strip()

    return md_content, yaml_content


def write_outputs(team_key: str, league: str, md_content: str, yaml_content: str) -> tuple:
    """Write memory card and YAML profile to disk."""
    # Memory card
    md_dir = MEMORY_CARDS_DIR / league
    md_dir.mkdir(parents=True, exist_ok=True)
    md_path = md_dir / f"{team_key.title()}.md"
    md_path.write_text(md_content, encoding="utf-8")
    print(f"  [OUT] Memory card: {md_path}")

    # YAML profile
    yaml_dir = PROFILES_DIR / league
    yaml_dir.mkdir(parents=True, exist_ok=True)
    yaml_path = yaml_dir / f"{team_key.title()}.memory.yaml"

    if yaml_content:
        yaml_path.write_text(yaml_content, encoding="utf-8")
        print(f"  [OUT] YAML profile: {yaml_path}")
    else:
        print(f"  [WARN] No YAML profile extracted")
        yaml_path = None

    return str(md_path), str(yaml_path) if yaml_path else None


def record_synthesis_run(conn, team_key: str, doc_count: int, model: str,
                          md_path: str, yaml_path: str, status: str,
                          error_msg: str = None) -> str:
    """Record synthesis run in DB."""
    run_key = f"synth_{team_key}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """INSERT INTO synthesis_runs
           (run_key, team_key, run_type, model, input_doc_count, status,
            started_at, finished_at, output_md_path, output_yaml_path, error_message)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (run_key, team_key, "initial_synthesis", model, doc_count, status,
         now, now if status in ("completed", "failed") else None,
         md_path, yaml_path, error_msg),
    )

    if status == "completed":
        # Record memory version
        version = datetime.now(timezone.utc).strftime("%Y-%m") + "-v1"
        conn.execute(
            """INSERT OR REPLACE INTO team_memory_versions
               (team_key, version, md_path, yaml_path, source_run_key,
                confidence_overall, evidence_depth, needs_review, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (team_key, version, md_path, yaml_path, run_key,
             "medium", "medium", 1, now),
        )

    conn.commit()
    return run_key


def record_agent_run(conn, status: str, error_msg: str = None) -> str:
    """Record top-level agent run."""
    run_key = f"agent_synth_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO agent_runs
           (run_key, agent_name, job_type, status, started_at, finished_at,
            input_count, output_count, error_count, error_message)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (run_key, "synthesize_team_memory", "synthesis", status, now,
         now if status in ("completed", "failed") else None,
         1, 1 if status == "completed" else 0, 1 if status == "failed" else 0,
         error_msg),
    )
    conn.commit()
    return run_key


def main():
    parser = argparse.ArgumentParser(description="Synthesize team memory card + YAML profile")
    parser.add_argument("--team", required=True, help="Team key (e.g. Everton)")
    parser.add_argument("--model", default=None, help=f"LLM model (default: {DEFAULT_MODEL})")
    parser.add_argument("--dry-run", action="store_true", help="Build prompt but don't call LLM")
    parser.add_argument("--db-path", type=str, default=str(DB_PATH))
    args = parser.parse_args()

    team_key = args.team.lower()
    model = args.model or DEFAULT_MODEL

    print(f"[SYNTHESIZE] Team: {team_key}")
    print(f"[SYNTHESIZE] Model: {model}")
    print(f"[SYNTHESIZE] DB: {args.db_path}")

    conn = get_db(Path(args.db_path))

    # Fetch team info
    team_info = fetch_team_info(conn, team_key)
    if not team_info:
        print(f"[ERROR] Team not found: {team_key}")
        sys.exit(1)
    print(f"  [OK] Team: {team_info['name']} ({team_info['league']})")

    # Fetch source documents
    docs = fetch_team_docs(conn, team_key)
    if not docs:
        print(f"[ERROR] No source documents found for: {team_key}")
        sys.exit(1)
    print(f"  [OK] Source documents: {len(docs)}")

    total_tokens = sum(d.get("token_estimate", 0) for d in docs)
    print(f"  [OK] Total est. input tokens: {total_tokens}")

    # Build prompt
    user_prompt = build_user_prompt(team_info, docs)
    print(f"  [OK] Prompt built ({len(user_prompt)} chars)")

    if args.dry_run:
        dry_path = PROJECT_ROOT / "data" / "cache" / f"prompt_{team_key}_dry.md"
        dry_path.parent.mkdir(parents=True, exist_ok=True)
        dry_path.write_text(f"## System Prompt\n\n{SYNTHESIS_SYSTEM_PROMPT}\n\n## User Prompt\n\n{user_prompt}", encoding="utf-8")
        print(f"\n[DRY RUN] Prompt saved to: {dry_path}")
        conn.close()
        return

    # Record agent run start
    agent_run_key = record_agent_run(conn, "running")

    try:
        # Call LLM
        response_text = call_llm(SYNTHESIS_SYSTEM_PROMPT, user_prompt, model)
        print(f"  [OK] LLM response received ({len(response_text)} chars)")

        # Parse response
        md_content, yaml_content = parse_response(response_text)
        if not md_content:
            raise ValueError("Failed to extract memory card from LLM response")
        print(f"  [OK] Parsed: MD={len(md_content)} chars, YAML={len(yaml_content) if yaml_content else 0} chars")

        # Write outputs
        league = team_info["league"]
        md_path, yaml_path = write_outputs(team_key, league, md_content, yaml_content)

        # Record synthesis run
        run_key = record_synthesis_run(
            conn, team_key, len(docs), model, md_path, yaml_path, "completed"
        )
        print(f"  [OK] Synthesis run recorded: {run_key}")

        # Update agent run
        conn.execute(
            "UPDATE agent_runs SET status='completed', finished_at=?, output_count=1 WHERE run_key=?",
            (datetime.now(timezone.utc).isoformat(), agent_run_key),
        )
        conn.commit()

        print(f"\n[SUCCESS] Team memory synthesized for {team_info['name']}")
        print(f"  Memory Card: {md_path}")
        print(f"  YAML Profile: {yaml_path}")

    except Exception as e:
        error_msg = str(e)
        print(f"\n[ERROR] Synthesis failed: {error_msg}")

        record_synthesis_run(
            conn, team_key, len(docs), model, None, None, "failed", error_msg
        )
        conn.execute(
            "UPDATE agent_runs SET status='failed', finished_at=?, error_count=1, error_message=? WHERE run_key=?",
            (datetime.now(timezone.utc).isoformat(), error_msg, agent_run_key),
        )
        conn.commit()
        sys.exit(1)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
