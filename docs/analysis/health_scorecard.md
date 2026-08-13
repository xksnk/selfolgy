# Health Scorecard

Last Updated: 2026-02-22

## Grading Criteria

| Grade | Average File Size | Max OVERSIZED (301-600) | CRITICAL (601+) | Generic Catches |
|-------|-------------------|-------------------------|-----------------|-----------------|
| A | <= 150 | 0 | 0 | <= 2 |
| B | <= 200 | 1 | 0 | <= 5 |
| C | <= 250 | 2-3 | 0 | <= 10 |
| D | <= 300 | 4+ | 0 | <= 20 |
| F | > 300 OR any | any | 1+ | any |

---

## Module Health Table

| Module | Grade | Files | Lines | Avg | Max File | OVERSIZED | CRITICAL | Generic Catches | Tests? |
|--------|-------|-------|-------|-----|----------|-----------|----------|-----------------|--------|
| selfology_bot/models/ | **A** | 2 | 93 | 47 | 91 | 0 | 0 | 0 | No |
| selfology_bot/ai/ | **B** | 2 | 324 | 162 | 168 | 0 | 0 | 4 | No |
| coach/components/ | **B** | 6 | 1,250 | 208 | 414 | 1 | 0 | 0 | No |
| alembic/ | **B** | 8 | 1,363 | 170 | 402 | 1 | 0 | 0 | N/A |
| selfology_bot/messages/ | **C** | 6 | 1,263 | 211 | 306 | 1 | 0 | 3 | No |
| selfology_bot/services/onboarding/ | **C** | 13 | 3,497 | 269 | 422 | 5 | 0 | 14 | Partial |
| intelligent_question_core/ | **C** | 9 | 1,906 | 212 | 469 | 3 | 0 | 4 | No |
| selfology_bot/services/chat/ | **D** | 9 | 2,415 | 268 | 474 | 4 | 0 | 11 | Partial |
| selfology_bot/monitoring/ | **D** | 8 | 2,252 | 282 | 373 | 3 | 0 | 29 | No |
| selfology_bot/database/ | **F** | 7 | 2,010 | 287 | 634 | 2 | 1 | 40 | No |
| selfology_bot/core/ | **F** | 5 | 1,200 | 240 | 453 | 3 | 0 | 8 | No |
| selfology_bot/analysis/ | **F** | 14 | 4,398 | 314 | 769 | 4 | 1 | 25 | No |
| selfology_bot/bot/handlers/ | **F** | 7 | 1,957 | 280 | 724 | 1 | 2 | 28 | No |
| selfology_bot/services/ (top) | **F** | 7 | 2,105 | 301 | 379 | 4 | 0 | 11 | No |
| selfology_bot/soul_architect/ | **F** | 10 | 2,646 | 265 | 463 | 5 | 0 | 1 | Internal |
| core/ | **F** | 16 | 7,124 | 445 | 985 | 7 | 5 | 61 | Dead tests |
| services/ (top-level) | **F** | 8 | 4,117 | 515 | 873 | 1 | 4 | 30 | Dead tests |
| data_access/ | **F** | 5 | 1,620 | 324 | 447 | 4 | 0 | 15 | No |
| scripts/ (all) | **F** | 112 | 33,931 | 303 | 1,417 | 28 | 22 | 406 | N/A |
| tests/ | **F** | 17 | 7,269 | 428 | 680 | 10 | 4 | 10 | N/A |
| products/book/ | **F** | 14 | 5,566 | 398 | 795 | 3 | 4 | 5 | No |
| deployment/ | **F** | 1 | 636 | 636 | 636 | 0 | 1 | 4 | No |

---

## Top 5 Worst Offenders

### 1. core/ -- Grade F (avg 445 lines, 5 CRITICAL files, 61 generic catches)
- Intended to contain "atoms" (max 150 lines, 0 dependencies). In practice, the largest files in the project live here.
- `core/log_aggregation.py` (985 lines), `core/health_monitoring.py` (938 lines) are 6x the limit.
- All 8 monitoring/logging files are dead code (0 external imports).

### 2. services/ (top-level) -- Grade F (avg 515 lines, 4 CRITICAL files, 30 generic catches)
- `services/chat_coach.py` (873 lines), `services/vector_service.py` (796 lines), `services/user_profile_service.py` (764 lines) are all CRITICAL.
- 3 of 8 files are dead code (statistics_service, user_profile_service, assessment_engine).
- 30 generic exception catches suppress real errors.

### 3. scripts/agile_debug/ -- Grade F (avg 888 lines, 6 CRITICAL files)
- Every non-init file exceeds 800 lines. Average is nearly 6x the 150-line atom limit.
- Contains 115 generic exception catches across 6 files.
- Unclear if any of these scripts are actively used.

### 4. scripts/debug/ -- Grade F (avg 443 lines, 9 CRITICAL files)
- 9 of 19 files are CRITICAL (> 600 lines). The largest is `workflow_optimizer.py` at 1,417 lines.
- Contains 134 generic exception catches.
- Many of these are standalone diagnostic scripts that may be run manually.

### 5. selfology_bot/analysis/ -- Grade F (avg 314, 1 CRITICAL, 25 generic catches)
- `answer_analyzer.py` (769 lines) is CRITICAL.
- 8 of 14 files have 0 external imports (dead code).
- Active files (answer_analyzer, embedding_creator, trait_extractor) are all OVERSIZED.

---

## Top 5 Healthiest Modules

### 1. selfology_bot/models/ -- Grade A (avg 47 lines, 0 issues)
- Clean, minimal data models. Exemplary module structure.

### 2. selfology_bot/ai/ -- Grade B (avg 162 lines, 0 oversized)
- Two focused files for AI client initialization and routing.
- 4 generic catches are acceptable for external API calls.

### 3. coach/components/ -- Grade B (avg 208 lines, 1 oversized)
- Only `deep_question_generator.py` (414 lines) exceeds limits.
- Zero generic exception catches -- cleanest error handling in the project.

### 4. alembic/ -- Grade B (avg 170 lines, 1 oversized)
- Database migrations are inherently procedural; sizes are reasonable.

### 5. selfology_bot/messages/ -- Grade C (avg 211 lines, 1 oversized)
- `service.py` (306 lines) barely crosses the OVERSIZED threshold.
- Only 3 generic catches. Well-structured template system.

---

## Overall Project Grade: **D-**

| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Files <= 300 lines | 55.5% | 95%+ | FAIL |
| Average file size | 330 lines | 180 lines | FAIL |
| CRITICAL files (601+) | 47 (16.2%) | 0% | FAIL |
| Generic exception catches | 699 total | < 50 | FAIL |
| Dead code | 24,787 lines (25.9%) | 0% | FAIL |
| Unit tests passing | 0 of 6 | 6 of 6 | FAIL |
| Integration tests | 1 file (references deleted code) | Passing | FAIL |
| Working test suite | tests/test_full_pipeline.py (8 tests) | Adequate | PARTIAL |

### Key Findings

1. **Dead code is the biggest issue**: ~25% of the codebase does nothing. Removing it would immediately improve all metrics.
2. **Generic exception catches are pervasive**: 699 instances across the project. The `scripts/` directory alone has 406. This makes debugging production issues significantly harder.
3. **The test suite is largely broken**: 6/8 unit test files import from a deleted `systems/` module. Only `tests/test_full_pipeline.py` actually works.
4. **core/ violates its own contract**: Meant to hold 150-line atoms with 0 dependencies, it instead contains the project's largest files (up to 985 lines).
5. **After dead code removal**, the effective codebase would be ~71,000 lines across ~224 files, with an improved average of ~317 lines per file. Still above target, but a meaningful improvement.
