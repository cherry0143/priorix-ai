# Test report

Tests and smoke test run on 23 December 2026, the leakage audit on 22 December, Python 3.11, macOS (Apple Silicon), versions from `requirements.txt`.

| Command | Result |
|---|---|
| `python -m pytest --cov=app --cov=training` | **336 passed**, 0 failed, 3 skipped (they need Postgres). The integration tests also pass on Postgres 16; coverage was 90% at the last measurement, before the 72 newest tests |
| `python -m scripts.smoke_test` against a live server | **21 of 21 checks passed** |
| `python -m training.leakage_audit` | **PASS** (14 verified, 3 not verifiable) |

| Group | Tests | Covers |
|---|---|---|
| `tests/unit` | 151 | Preprocessing, entities, dates, money, actions, signals, incident check, calibration, category policy, priority engine, conversations |
| `tests/leakage` | 42 | Forbidden columns, planted overlaps, vocabulary isolation, label independence, temporal visibility, self-matching, corrections |
| `tests/integration` | 130 | Postgres, Google sign-in, two-step verification, Gmail against a stand-in for Google, sign-in, locked routes, separation of users, database upgrades, every endpoint, deadline and case filters, simulated counts, audit details, invalid input, uploads, rollback, limits, restart, missing and tampered models, CORS, local-only access |
| `tests/evaluation` | 16 | The ten business scenarios, demo data integrity, metric definitions |

## Live measurements

| Operation | Time |
|---|---|
| Upload and analyse 300 emails (SQLite file, real models) | 3.5 s |
| Upload the same file again | 0 created, 300 skipped |
| `GET` review, similar, explain, list, dashboard | under 10 ms each |
| Advance simulation, 216 open cases | 20 ms |
| Category model, one email (median) | 0.26 ms |

After a server restart the same email review was returned byte for byte, and the active simulation continued.

## Notes

- Automated tests use small models trained on a synthetic fixture and, except for four incident tests, a deterministic embedding stand-in. Real models were
  exercised by the smoke test and the evaluation.
- Lower coverage: `training/evaluate.py` (43%) and `training/baseline.py` (54%), which were run directly instead.
- Not tested: Windows and Linux, concurrent heavy load, a fresh download of the dataset or embedding model by the scripts.
- Passing tests do not mean the predictions are accurate; see [MODEL_CARD.md](MODEL_CARD.md).
