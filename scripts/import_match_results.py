#!/usr/bin/env python3
"""
import_match_results.py — Import match results from CSV into SQLite

Usage:
    .venv/bin/python scripts/import_match_results.py --csv data/manual/matches_epl_2024_25.csv
    .venv/bin/python scripts/import_match_results.py --csv data/manual/matches_epl_2024_25.csv --dry-run

CSV columns (required):
    match_key, league, season, match_date, home_team_key, away_team_key, home_score, away_score

CSV columns (optional):
    home_xg, away_xg, source
"""

import argparse
import csv
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "db" / "ares_memory.sqlite"


def get_db(db_path: Path = DB_PATH):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def safe_get(row: dict, key: str) -> str:
    """Get value from row, returning empty string for None/missing."""
    val = row.get(key)
    return val.strip() if isinstance(val, str) else ""


def validate_row(row: dict, line_num: int) -> list:
    """Validate a single CSV row. Returns list of error strings."""
    errors = []
    required = ["match_key", "league", "match_date", "home_team_key", "away_team_key",
                 "home_score", "away_score"]
    for field in required:
        if not safe_get(row, field):
            errors.append(f"Line {line_num}: Missing required field '{field}'")

    # Validate scores are integers
    for score_field in ["home_score", "away_score"]:
        val = safe_get(row, score_field)
        if val:
            try:
                int(val)
            except ValueError:
                errors.append(f"Line {line_num}: '{score_field}' must be integer, got '{val}'")

    # Validate xg if present
    for xg_field in ["home_xg", "away_xg"]:
        val = safe_get(row, xg_field)
        if val:
            try:
                float(val)
            except ValueError:
                errors.append(f"Line {line_num}: '{xg_field}' must be float, got '{val}'")

    return errors


def import_matches(csv_path: Path, db_path: Path, dry_run: bool = False):
    """Import match results from CSV."""
    if not csv_path.exists():
        print(f"[ERROR] CSV file not found: {csv_path}")
        sys.exit(1)

    print(f"[IMPORT] Match Results")
    print(f"[IMPORT] CSV: {csv_path}")
    print(f"[IMPORT] DB: {db_path}")
    print(f"[IMPORT] Dry run: {dry_run}")
    print()

    # Read CSV
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    print(f"  [OK] Read {len(rows)} rows from CSV")

    # Validate
    all_errors = []
    for i, row in enumerate(rows, 1):
        errors = validate_row(row, i)
        all_errors.extend(errors)

    if all_errors:
        print(f"\n[ERROR] Validation failed with {len(all_errors)} error(s):")
        for err in all_errors:
            print(f"  - {err}")
        sys.exit(1)

    print(f"  [OK] Validation passed")

    if dry_run:
        print(f"\n[DRY RUN] Would import {len(rows)} matches:")
        for row in rows:
            print(f"  {row['match_key']}: {row['home_team_key']} {row['home_score']}-{row['away_score']} {row['away_team_key']} ({row['match_date']})")
        return

    # Import
    conn = get_db(db_path)
    now = datetime.now(timezone.utc).isoformat()

    imported = 0
    skipped = 0
    updated = 0

    for row in rows:
        match_key = safe_get(row, "match_key")

        # Check if exists
        existing = conn.execute(
            "SELECT id, home_score, away_score FROM matches WHERE match_key = ?",
            (match_key,)
        ).fetchone()

        if existing:
            # Update if scores differ
            new_home = int(safe_get(row, "home_score"))
            new_away = int(safe_get(row, "away_score"))
            if existing["home_score"] != new_home or existing["away_score"] != new_away:
                xg_home = safe_get(row, "home_xg")
                xg_away = safe_get(row, "away_xg")
                conn.execute(
                    """UPDATE matches SET home_score=?, away_score=?, home_xg=?, away_xg=?,
                       source=? WHERE match_key=?""",
                    (new_home, new_away,
                     float(xg_home) if xg_home else None,
                     float(xg_away) if xg_away else None,
                     safe_get(row, "source") or None,
                     match_key)
                )
                updated += 1
                print(f"  [UPDATE] {match_key}")
            else:
                skipped += 1
                print(f"  [SKIP] {match_key} (unchanged)")
            continue

        # Insert new
        xg_home = safe_get(row, "home_xg")
        xg_away = safe_get(row, "away_xg")
        conn.execute(
            """INSERT INTO matches
               (match_key, league, season, match_date, home_team_key, away_team_key,
                home_score, away_score, home_xg, away_xg, source, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                match_key,
                safe_get(row, "league"),
                safe_get(row, "season") or None,
                safe_get(row, "match_date"),
                safe_get(row, "home_team_key").lower(),
                safe_get(row, "away_team_key").lower(),
                int(safe_get(row, "home_score")),
                int(safe_get(row, "away_score")),
                float(xg_home) if xg_home else None,
                float(xg_away) if xg_away else None,
                safe_get(row, "source") or None,
                now,
            )
        )
        imported += 1
        print(f"  [OK] {match_key}: {row['home_team_key']} {row['home_score']}-{row['away_score']} {row['away_team_key']}")

    conn.commit()
    conn.close()

    print(f"\n[SUMMARY] Imported: {imported}, Updated: {updated}, Skipped: {skipped}, Total: {len(rows)}")


def main():
    parser = argparse.ArgumentParser(description="Import match results from CSV")
    parser.add_argument("--csv", required=True, help="Path to CSV file")
    parser.add_argument("--db-path", type=str, default=str(DB_PATH))
    parser.add_argument("--dry-run", action="store_true", help="Validate only, don't import")
    args = parser.parse_args()

    import_matches(Path(args.csv), Path(args.db_path), args.dry_run)


if __name__ == "__main__":
    main()
