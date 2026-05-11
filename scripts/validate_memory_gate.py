#!/usr/bin/env python3
"""
validate_memory_gate.py — Check memory gate status for team profiles

Usage:
    .venv/bin/python scripts/validate_memory_gate.py --team Everton
    .venv/bin/python scripts/validate_memory_gate.py --all
    .venv/bin/python scripts/validate_memory_gate.py --team Everton --set-status usable
"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    print("[ERROR] pyyaml required")
    sys.exit(1)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILES_DIR = PROJECT_ROOT / "outputs" / "team_profiles"

VALID_STATUSES = {"usable", "weak", "placeholder", "stale", "conflict"}
BLOCKED_STATUSES = {"placeholder", "stale", "conflict"}


def load_profile(team_key: str, league: str = "EPL") -> dict:
    """Load a team's YAML profile."""
    path = PROFILES_DIR / league / f"{team_key.title()}.memory.yaml"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_profile(team_key: str, league: str, profile: dict):
    """Save a team's YAML profile."""
    path = PROFILES_DIR / league / f"{team_key.title()}.memory.yaml"
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(profile, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
    print(f"  [OK] Saved: {path}")


def check_team(team_key: str, league: str = "EPL") -> dict:
    """Check memory gate status for a single team."""
    profile = load_profile(team_key, league)
    if not profile:
        return {
            "team": team_key,
            "status": "missing",
            "passes": False,
            "reason": f"No profile found at {PROFILES_DIR / league / f'{team_key.title()}.memory.yaml'}",
        }

    gate = profile.get("memory_gate", {})
    status = gate.get("status", "unknown")
    reason = gate.get("reason", "No memory_gate field in profile")

    passes = status not in BLOCKED_STATUSES

    return {
        "team": team_key,
        "status": status,
        "passes": passes,
        "reason": reason,
        "source_doc_count": gate.get("source_doc_count"),
        "validated_at": gate.get("validated_at"),
    }


def check_all(league: str = "EPL") -> list:
    """Check all team profiles in a league."""
    league_dir = PROFILES_DIR / league
    if not league_dir.exists():
        return []

    results = []
    for f in sorted(league_dir.glob("*.memory.yaml")):
        team_key = f.stem.replace(".memory", "").lower()
        results.append(check_team(team_key, league))
    return results


def set_status(team_key: str, status: str, reason: str, league: str = "EPL"):
    """Set memory gate status for a team."""
    if status not in VALID_STATUSES:
        print(f"[ERROR] Invalid status: {status}. Valid: {', '.join(VALID_STATUSES)}")
        sys.exit(1)

    profile = load_profile(team_key, league)
    if not profile:
        print(f"[ERROR] No profile found for: {team_key}")
        sys.exit(1)

    if "memory_gate" not in profile:
        profile["memory_gate"] = {}

    profile["memory_gate"]["status"] = status
    profile["memory_gate"]["reason"] = reason
    profile["memory_gate"]["validated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    save_profile(team_key, league, profile)
    print(f"  [OK] {team_key}: gate status set to '{status}'")


def main():
    parser = argparse.ArgumentParser(description="Validate memory gate status")
    parser.add_argument("--team", type=str, help="Team key to check")
    parser.add_argument("--all", action="store_true", help="Check all teams")
    parser.add_argument("--league", default="EPL", help="League (default: EPL)")
    parser.add_argument("--set-status", type=str, help="Set gate status (usable/weak/placeholder/stale/conflict)")
    parser.add_argument("--reason", type=str, help="Reason for status change")
    args = parser.parse_args()

    if args.set_status:
        if not args.team:
            print("[ERROR] --team required with --set-status")
            sys.exit(1)
        reason = args.reason or f"Manually set to '{args.set_status}'"
        set_status(args.team, args.set_status, reason, args.league)
        return

    if args.all:
        results = check_all(args.league)
        if not results:
            print(f"[INFO] No profiles found in {PROFILES_DIR / args.league}")
            return

        print(f"\n{'Team':<15} {'Status':<14} {'Passes':<8} {'Docs':<6} {'Reason'}")
        print("-" * 90)
        for r in results:
            passes_str = "✅ YES" if r["passes"] else "❌ NO"
            docs_str = str(r.get("source_doc_count", "?"))
            print(f"{r['team']:<15} {r['status']:<14} {passes_str:<8} {docs_str:<6} {r['reason'][:50]}")

        blocked = [r for r in results if not r["passes"]]
        if blocked:
            print(f"\n⚠️  {len(blocked)} profile(s) BLOCKED from runtime injection:")
            for r in blocked:
                print(f"   - {r['team']}: {r['status']} — {r['reason']}")
        else:
            print(f"\n✅ All {len(results)} profiles pass memory gate.")
        return

    if args.team:
        result = check_team(args.team, args.league)
        print(f"\nTeam: {result['team']}")
        print(f"Status: {result['status']}")
        print(f"Passes Gate: {'✅ YES' if result['passes'] else '❌ NO'}")
        print(f"Reason: {result['reason']}")
        if result.get("source_doc_count"):
            print(f"Source Docs: {result['source_doc_count']}")
        if result.get("validated_at"):
            print(f"Validated At: {result['validated_at']}")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
