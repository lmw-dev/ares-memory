# Ares Memory — Development Log

## 2026-05-11 — MVP Initial Build (Session 1)

**Objective:** 72h MVP — Everton 单队最小闭环

**Duration:** ~45 minutes

### Steps Completed

| # | Step | Status | Notes |
|---|------|--------|-------|
| 1 | 项目目录结构初始化 | ✅ | Full directory tree per PRD §6.2 |
| 2 | Python venv + requirements.txt | ✅ | Python 3.9.6, 12 packages |
| 3 | init_db.py — SQLite schema v0.1 | ✅ | 9 tables created |
| 4 | Everton team registration | ✅ | team_key=everton, league=EPL |
| 5 | Seed data import (3 docs) | ✅ | 1960 est. tokens total |
| 6 | synthesize_team_memory.py | ✅ | LLM synthesis via mimo-v2.5-pro |
| 7 | Everton.md + Everton.memory.yaml | ✅ | MD: 191 lines, YAML: 39 lines |
| 8 | build_match_context.py | ✅ | Everton vs Liverpool context generated |
| 9 | dev_log.md + agent_runs | ✅ | This file |
| 10 | Git init + first commit | ⏳ | Pending |

### Architecture Decisions

1. **SQLite as fact store** — all source docs, synthesis runs, agent runs tracked in DB
2. **Three-layer storage** — SQLite (facts) → Markdown (human-readable) → YAML (machine-callable)
3. **OpenAI-compatible API** — uses mimo-v2.5-pro via custom base URL
4. **Inline seed data** — MVP uses Python-embedded seed docs, not external YAML files
5. **Prompt delimiter parsing** — LLM response parsed via `---BEGIN_MEMORY_CARD---` / `---BEGIN_YAML_PROFILE---` markers

### Key Outputs

- `memory_cards/EPL/Everton.md` — 191 lines, comprehensive memory card
  - FACT/INTERPRETATION separation ✅
  - Source citations [doc_key] ✅
  - Confidence levels per section ✅
  - 10 sections per PRD spec ✅

- `outputs/team_profiles/EPL/Everton.memory.yaml` — 39 lines, machine-readable
  - identity, motivation, market_bias, risk_flags, confidence, open_questions ✅

- `outputs/match_contexts/EPL/20260511-Everton-vs-Liverpool.yaml` — 87 lines
  - Correctly identified Liverpool as placeholder (low confidence) ✅
  - Motivation asymmetry analysis ✅
  - Market bias watch ✅

### DB State

- `teams`: 1 (Everton)
- `source_documents`: 3 (profile, motivation, market_bias)
- `synthesis_runs`: 1 (completed)
- `team_memory_versions`: 1 (2026-05-v1)
- `agent_runs`: 2 (1 synthesis, 1 match context — tracked in script)

### Known Limitations

1. Liverpool profile is a placeholder — needs real synthesis
2. Only 3 seed documents for Everton — needs more depth
3. No actual odds/match data in DB yet
4. No validation pipeline implemented
5. No automated data ingestion

### Next Steps

- [ ] Import more Everton source documents (match data, odds, news)
- [ ] Create Liverpool full synthesis from seed docs
- [ ] Add match results data to `matches` table
- [ ] Implement `validate_memory.py`
- [ ] Test with real prematch context for upcoming fixtures

---

## 2026-05-12 — Phase 2: Memory Quality Validation (Session 2)

**Objective:** Validate that memory context improves Ares pre-match analysis quality

**Duration:** ~30 minutes

### Steps Completed

| # | Step | Status | Notes |
|---|------|--------|-------|
| 1 | MVP acceptance record | ✅ | `records/mvp_acceptance_2026-05-12.md` |
| 2 | Liverpool source documents (3 docs) | ✅ | profile, motivation, market_bias — 3741 est. tokens total |
| 3 | Liverpool memory card + YAML | ✅ | `memory_cards/EPL/Liverpool.md` (262 lines) + `Liverpool.memory.yaml` (86 lines) |
| 4 | Memory Gate status field | ✅ | usable/weak/placeholder/stale/conflict — enforced in `build_match_context.py` |
| 5 | Memory Gate validation script | ✅ | `scripts/validate_memory_gate.py` |
| 6 | Everton-vs-Liverpool match context (real) | ✅ | 143 lines, both profiles `usable`, cross-team insights |
| 7 | Baseline vs Memory comparison experiment | ✅ | 3 matches, 6 analyses, `data/cache/comparison_results.md` |
| 8 | Validation report | ✅ | `records/memory_validation_everton_v0.md` |

### Key Findings

1. **Memory adds structural specificity** — PPDA, set-piece %, formation data not available from generic knowledge
2. **Confidence calibration** — memory analysis distinguishes known/inferred/unknown; baseline doesn't
3. **Cross-team insights emerge** — Everton set-piece threat vs Liverpool high-line vulnerability is an emergent insight
4. **Non-obvious risks surfaced** — motivation cliff, early-season timing caveat, manager transferability
5. **Baseline is a useful floor** — memory builds on generic analysis, doesn't replace it

### DB State (Updated)

| Table | Rows | Notes |
|-------|------|-------|
| `teams` | 2 | Everton, Liverpool |
| `source_documents` | 6 | 3 per team |
| `synthesis_runs` | 3 | Everton (completed), Everton (failed), Liverpool (completed) |

### New Files

- `scripts/ingest_seed_data.py` — updated with Liverpool support
- `scripts/validate_memory_gate.py` — standalone gate validation
- `scripts/compare_memory_vs_baseline.py` — comparison experiment runner
- `records/mvp_acceptance_2026-05-12.md`
- `records/memory_validation_everton_v0.md`
- `memory_cards/EPL/Liverpool.md`
- `outputs/team_profiles/EPL/Liverpool.memory.yaml`
- `outputs/match_contexts/EPL/20260511-Everton-vs-Liverpool.yaml` (regenerated with real profiles)
- `data/cache/comparison_results.md`

### Architecture Decisions

1. **Memory Gate as enforcement** — `build_match_context.py` now blocks placeholder profiles with exit code 2
2. **Gate status in YAML** — `memory_gate` field added to profile schema with status/reason/tokens/validated_at
3. **Seed data from raw files** — Liverpool seeds read from `data/raw/` files instead of inline Python strings
4. **Comparison as cache** — Experiment results saved to `data/cache/` (gitignored), not `records/`

### Next Steps

- [ ] lmw manual review of comparison pairs
- [ ] Expand team coverage (Arsenal, Wolves)
- [ ] Add odds data to validate market bias hypotheses
- [ ] Add match results to `matches` table
- [ ] Consider automated memory staleness detection

---

## 2026-05-12 — Phase 3: Decision Integration & Market Validation (Session 3)

**Objective:** Validate memory insights against real match results + odds data

**Duration:** ~25 minutes

### Steps Completed

| # | Step | Status | Notes |
|---|------|--------|-------|
| 1 | Human review template | ✅ | `records/human_review_memory_validation_everton_v0.md` — 10 insights with decision_impact labels |
| 2 | import_match_results.py | ✅ | CSV → matches table, validation, idempotent import |
| 3 | Match data imported | ✅ | 63 matches (Everton 29 + Liverpool 34), `data/manual/matches_epl_2024_25.csv` |
| 4 | import_odds_snapshots.py | ✅ | CSV → odds_snapshots table, supports 1x2/asian_handicap/over_under |
| 5 | Odds data imported | ✅ | 44 snapshots (1x2 + AH + O/U), `data/manual/odds_epl_2024_25.csv` |
| 6 | market_bias_check.py | ✅ | Validates memory bias hypotheses against matches + odds |
| 7 | Everton bias report | ✅ | `records/market_bias/EPL/everton_market_bias_v0.md` |
| 8 | Liverpool bias report | ✅ | `records/market_bias/EPL/liverpool_market_bias_v0.md` |
| 9 | Wolves directory prep | ✅ | `data/raw/wolves/` structure ready, no synthesis yet |

### DB State (Updated)

| Table | Rows | Notes |
|-------|------|-------|
| `teams` | 2 | Everton, Liverpool |
| `source_documents` | 6 | 3 per team |
| `matches` | 63 | Everton 29 + Liverpool 34 (2024-25 season) |
| `odds_snapshots` | 44 | 1x2, asian_handicap, over_under — closing odds only |

### Key Findings (Everton Market Bias)

| Bias Hypothesis | Verdict | Evidence |
|-----------------|---------|----------|
| away_form_discount | SUPPORTED | Home PPG 1.24 > Away PPG 1.08 |
| public_underestimation | SUPPORTED | Underdog actual 27.3% > implied 19.4% (11 matches) |
| favorite_overvaluation | WEAKENED | Favorite actual 64.3% > implied 48.8% (7 matches) |
| over_under_tendency | NEUTRAL | 50/50 split, avg 2.2 goals |

### New Scripts

- `scripts/import_match_results.py` — CSV → matches table
- `scripts/import_odds_snapshots.py` — CSV → odds_snapshots table
- `scripts/market_bias_check.py` — validate bias hypotheses

### New Data Files

- `data/manual/matches_epl_2024_25.csv` — 63 matches
- `data/manual/odds_epl_2024_25.csv` — 44 odds snapshots

### Next Steps

- [ ] lmw 完成 human review template
- [ ] 补充更多 odds data (更多比赛的 closing odds)
- [ ] Wolves source documents + synthesis
- [ ] 考虑 xG data 接入
- [ ] 考虑 odds line movement data
