#!/usr/bin/env python3
"""
import_odds_snapshots.py — Import odds snapshots from CSV into SQLite

Usage:
    .venv/bin/python scripts/import_odds_snapshots.py --csv data/manual/odds_epl_2024_25.csv
    .venv/bin/python scripts/import_odds_snapshots.py --csv data/manual/odds_epl_2024_25.csv --dry-run

CSV columns (required):
    match_key, market_type, captured_at

CSV columns (optional, depending on market_type):
    home_odds, draw_odds, away_odds          # for 1x2
    handicap_line, home_odds, away_odds      # for asian_handicap
    over_under_line, over_odds, under_odds   # for over_under
    source, raw_path

market_type values: 1x2, asian_handicap, over_under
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
    required = ["match_key", "market_type", "captured_at"]
    for field in required:
        if not safe_get(row, field):
            errors.append(f"Line {line_num}: Missing required field '{field}'")

    market_type = safe_get(row, "market_type")
    valid_types = {"1x2", "asian_handicap", "over_under"}
    if market_type and market_type not in valid_types:
        errors.append(f"Line {line_num}: Invalid market_type '{market_type}'. Valid: {valid_types}")

    # Validate odds are floats where present
    for odds_field in ["home_odds", "draw_odds", "away_odds", "over_odds", "under_odds",
                       "handicap_line", "over_under_line"]:
        val = safe_get(row, odds_field)
        if val:
            try:
                float(val)
            except ValueError:
                errors.append(f"Line {line_num}: '{odds_field}' must be float, got '{val}'")

    return errors


def import_odds(csv_path: Path, db_path: Path, dry_run: bool = False):
    """Import odds snapshots from CSV."""
    if not csv_path.exists():
        print(f"[ERROR] CSV file not found: {csv_path}")
        sys.exit(1)

    print(f"[IMPORT] Odds Snapshots")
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
        print(f"\n[DRY RUN] Would import {len(rows)} odds snapshots:")
        for row in rows:
            mt = safe_get(row, "market_type")
            mk = safe_get(row, "match_key")
            if mt == "1x2":
                print(f"  {mk} [{mt}] {safe_get(row, 'home_odds')}/{safe_get(row, 'draw_odds')}/{safe_get(row, 'away_odds')}")
            elif mt == "asian_handicap":
                print(f"  {mk} [{mt}] line={safe_get(row, 'handicap_line')} {safe_get(row, 'home_odds')}/{safe_get(row, 'away_odds')}")
            elif mt == "over_under":
                print(f"  {mk} [{mt}] line={safe_get(row, 'over_under_line')} {safe_get(row, 'over_odds')}/{safe_get(row, 'under_odds')}")
        return

    # Import
    conn = get_db(db_path)
    now = datetime.now(timezone.utc).isoformat()

    imported = 0
    skipped = 0

    for row in rows:
        match_key = safe_get(row, "match_key")
        market_type = safe_get(row, "market_type")
        captured_at = safe_get(row, "captured_at")

        # Build odds values based on market type
        home_odds = None
        draw_odds = None
        away_odds = None
        handicap_line = None
        over_under_line = None

        if market_type == "1x2":
            home_odds = float(safe_get(row, "home_odds")) if safe_get(row, "home_odds") else None
            draw_odds = float(safe_get(row, "draw_odds")) if safe_get(row, "draw_odds") else None
            away_odds = float(safe_get(row, "away_odds")) if safe_get(row, "away_odds") else None
        elif market_type == "asian_handicap":
            handicap_line = float(safe_get(row, "handicap_line")) if safe_get(row, "handicap_line") else None
            home_odds = float(safe_get(row, "home_odds")) if safe_get(row, "home_odds") else None
            away_odds = float(safe_get(row, "away_odds")) if safe_get(row, "away_odds") else None
        elif market_type == "over_under":
            over_under_line = float(safe_get(row, "over_under_line")) if safe_get(row, "over_under_line") else None
            home_odds = float(safe_get(row, "over_odds")) if safe_get(row, "over_odds") else None
            away_odds = float(safe_get(row, "under_odds")) if safe_get(row, "under_odds") else None

        conn.execute(
            """INSERT INTO odds_snapshots
               (match_key, captured_at, market_type, home_odds, draw_odds, away_odds,
                handicap_line, over_under_line, source, raw_path)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                match_key,
                captured_at,
                market_type,
                home_odds,
                draw_odds,
                away_odds,
                handicap_line,
                over_under_line,
                safe_get(row, "source") or None,
                safe_get(row, "raw_path") or None,
            )
        )
        imported += 1
        print(f"  [OK] {match_key} [{market_type}]")

    conn.commit()
    conn.close()

    print(f"\n[SUMMARY] Imported: {imported}, Skipped: {skipped}, Total: {len(rows)}")


def main():
    parser = argparse.ArgumentParser(description="Import odds snapshots from CSV")
    parser.add_argument("--csv", required=True, help="Path to CSV file")
    parser.add_argument("--db-path", type=str, default=str(DB_PATH))
    parser.add_argument("--dry-run", action="store_true", help="Validate only, don't import")
    args = parser.parse_args()

    import_odds(Path(args.csv), Path(args.db_path), args.dry_run)


if __name__ == "__main__":
    main()
