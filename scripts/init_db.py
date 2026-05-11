#!/usr/bin/env python3
"""
init_db.py — Initialize Ares Memory SQLite database (schema v0.1)

Usage:
    .venv/bin/python scripts/init_db.py
    .venv/bin/python scripts/init_db.py --reset   # Drop and recreate all tables
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "db" / "ares_memory.sqlite"

SCHEMA_VERSION = "0.1"

TABLES = {
    "teams": """
        CREATE TABLE IF NOT EXISTS teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team_key TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            league TEXT NOT NULL,
            country TEXT,
            official_url TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """,

    "matches": """
        CREATE TABLE IF NOT EXISTS matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_key TEXT UNIQUE NOT NULL,
            league TEXT NOT NULL,
            season TEXT,
            match_date TEXT,
            home_team_key TEXT,
            away_team_key TEXT,
            home_score INTEGER,
            away_score INTEGER,
            home_xg REAL,
            away_xg REAL,
            source TEXT,
            created_at TEXT NOT NULL
        )
    """,

    "odds_snapshots": """
        CREATE TABLE IF NOT EXISTS odds_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_key TEXT NOT NULL,
            captured_at TEXT NOT NULL,
            market_type TEXT NOT NULL,
            home_odds REAL,
            draw_odds REAL,
            away_odds REAL,
            handicap_line REAL,
            over_under_line REAL,
            source TEXT,
            raw_path TEXT
        )
    """,

    "source_documents": """
        CREATE TABLE IF NOT EXISTS source_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_key TEXT UNIQUE NOT NULL,
            team_key TEXT,
            doc_type TEXT NOT NULL,
            title TEXT,
            url TEXT,
            source TEXT,
            published_at TEXT,
            captured_at TEXT NOT NULL,
            language TEXT,
            raw_path TEXT,
            text_hash TEXT,
            token_estimate INTEGER,
            quality_score REAL,
            status TEXT DEFAULT 'new'
        )
    """,

    "synthesis_runs": """
        CREATE TABLE IF NOT EXISTS synthesis_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_key TEXT UNIQUE NOT NULL,
            team_key TEXT NOT NULL,
            run_type TEXT NOT NULL,
            model TEXT,
            input_doc_count INTEGER,
            input_token_estimate INTEGER,
            output_token_estimate INTEGER,
            status TEXT NOT NULL,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            output_md_path TEXT,
            output_yaml_path TEXT,
            error_message TEXT
        )
    """,

    "team_memory_versions": """
        CREATE TABLE IF NOT EXISTS team_memory_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team_key TEXT NOT NULL,
            version TEXT NOT NULL,
            md_path TEXT NOT NULL,
            yaml_path TEXT,
            source_run_key TEXT,
            confidence_overall TEXT,
            evidence_depth TEXT,
            needs_review INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            UNIQUE(team_key, version)
        )
    """,

    "validation_runs": """
        CREATE TABLE IF NOT EXISTS validation_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            validation_key TEXT UNIQUE NOT NULL,
            team_key TEXT,
            match_key TEXT,
            validation_type TEXT NOT NULL,
            hypothesis TEXT,
            result TEXT,
            score REAL,
            notes TEXT,
            created_at TEXT NOT NULL
        )
    """,

    "agent_runs": """
        CREATE TABLE IF NOT EXISTS agent_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_key TEXT UNIQUE NOT NULL,
            agent_name TEXT NOT NULL,
            job_type TEXT NOT NULL,
            status TEXT NOT NULL,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            input_count INTEGER,
            output_count INTEGER,
            error_count INTEGER DEFAULT 0,
            report_path TEXT,
            error_message TEXT
        )
    """,

    "schema_meta": """
        CREATE TABLE IF NOT EXISTS schema_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """,
}


def init_db(db_path: Path, reset: bool = False):
    """Create or reset the SQLite database."""
    db_path.parent.mkdir(parents=True, exist_ok=True)

    if reset and db_path.exists():
        print(f"[RESET] Dropping existing database: {db_path}")
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    now = datetime.now(timezone.utc).isoformat()

    for table_name, ddl in TABLES.items():
        cursor.execute(ddl)
        print(f"  [OK] Table: {table_name}")

    # Write schema metadata
    cursor.execute(
        "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)",
        ("schema_version", SCHEMA_VERSION),
    )
    cursor.execute(
        "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)",
        ("created_at", now),
    )
    cursor.execute(
        "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)",
        ("last_init", now),
    )

    conn.commit()
    conn.close()

    print(f"\n[SUCCESS] Database initialized at: {db_path}")
    print(f"[INFO] Schema version: {SCHEMA_VERSION}")
    print(f"[INFO] Tables created: {len(TABLES)}")


def main():
    parser = argparse.ArgumentParser(description="Initialize Ares Memory SQLite DB")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate all tables")
    parser.add_argument("--db-path", type=str, default=str(DB_PATH), help="Custom DB path")
    args = parser.parse_args()

    db_path = Path(args.db_path)
    print(f"[INIT] Ares Memory Database v{SCHEMA_VERSION}")
    print(f"[INIT] Target: {db_path}")

    init_db(db_path, reset=args.reset)


if __name__ == "__main__":
    main()
