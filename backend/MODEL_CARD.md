# Model card

## Models

| | Category classifier | Source-priority classifier |
|---|---|---|
| Input | Email subject and body only | Email subject and body only |
| Target | Dataset column `queue` (10 classes) | Dataset column `priority` (`low`, `medium`, `high`) |
| Model | TF-IDF (1-2 grams, 30,000 features, sublinear TF) + Logistic Regression (C=1) | Same TF-IDF + Logistic Regression (C=1) |
| Class weights | Balanced | Balanced |
| Probabilities | Temperature scaling on 5 group-isolated training folds | Same |
| Selection | Validation macro F1 | Validation macro F1 |

When the category model is below its validation-selected threshold, a clear match with a category's description or examples (cosine at least 0.40,
0.10 ahead of the next) replaces it. The two models are independent. A third component, the pretrained `all-MiniLM-L6-v2`, provides embeddings for similarity, custom
categories and the incident check, and is not fine-tuned. A deterministic keyword baseline is the comparison model and the declared fallback.

Artifacts: `artifacts/models/*.joblib` with metadata in `artifacts/metadata/*.json` (version, date, configuration, all candidates, thresholds, split
hashes, dependency versions, SHA-256). The server checks the SHA-256 and the scikit-learn version before loading.

## Data

Tobi-Bueck/customer-support-tickets, CC-BY-NC-4.0, **synthetic, not real customer email**. English rows only.
See [DATA_LEAKAGE_REPORT.md](DATA_LEAKAGE_REPORT.md) for cleaning and splitting. The licence allows non-commercial use only.

## Results on the held-out public test split

1777 records from groups never used for fitting, selection or an earlier evaluation.

| Task | Records | Keyword accuracy | Model accuracy | Keyword macro F1 | Model macro F1 |
|---|---|---|---|---|---|
| Category (10 classes) | 1777 | 24.6% | 35.1% | 0.229 | 0.311 |
| Source priority (3 classes) | 1777 | 40.0% | 42.4% | 0.358 | 0.406 |

- Category accuracy 95% interval: 32.7% to 37.3%. Always guessing the largest class gives 29.1%.
- Department routing: 46.6% (keyword baseline 37.5%).
- The classifier accepts 35.2% of records without review, with 49.4% accuracy; the rest score 27.3%.
- **Source priority is barely learnable**: accuracy 42.4% is no better than always guessing the largest class (42.7%); only macro F1 improves on the baseline.
- Most frequent confusion: Product Support as Technical Support (90), Technical Support as IT Support (88), Technical Support as Product Support (78).

| Category | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Billing and Payments | 0.73 | 0.73 | 0.73 | 171 |
| Customer Service | 0.23 | 0.25 | 0.24 | 251 |
| General Inquiry | 0.00 | 0.00 | 0.00 | 27 |
| Human Resources | 0.23 | 0.21 | 0.22 | 43 |
| IT Support | 0.19 | 0.22 | 0.21 | 207 |
| Product Support | 0.32 | 0.30 | 0.31 | 331 |
| Returns and Exchanges | 0.16 | 0.18 | 0.17 | 92 |
| Sales and Pre-Sales | 0.19 | 0.24 | 0.21 | 62 |
| Service Outages and Maintenance | 0.53 | 0.72 | 0.61 | 76 |
| Technical Support | 0.44 | 0.38 | 0.41 | 517 |

## Results on the synthetic scenarios

Fictional emails with **provisional labels** written by the project author. This is not evidence of real-world accuracy.

| Metric | Fresh holdout (66 emails) | Development (300 emails) |
|---|---|---|
| Priority accuracy, hybrid engine | 77.3% | 95.7% |
| Priority accuracy, keyword baseline | 28.8% | 38.7% |
| Priority macro F1, hybrid engine | 0.725 | 0.963 |
| **Critical recall** | **40.0%** (6 of 15) | **100.0%** (30 of 30) |
| False urgency rate (LOW emails rated HIGH or CRITICAL) | 14.3% of 28 | 0.0% of 123 |
| Category accuracy / keyword baseline | 30.0% / 32.5% | 48.2% / 45.8% |
| Requested actions, precision / recall | 95.7% / 100.0% | 99.4% / 100.0% |
| Deadlines resolved exactly | 100.0% of 3 | 100.0% of 26 |
| Conversation pairs, precision / recall | 100.0% / 100.0% | 100.0% / 100.0% |
| Emails flagged for review | 84.9% | 78.7% |

Development scores are high because the rules were adjusted on those emails. Only the holdout column estimates behaviour on new wording,
and it is small: one email changes critical recall by about 7 points.

**Critical recall is the main weakness.** On the holdout 9 of 15 severe emails were rated LOW. Eight of those nine still carried the manual
review flag, but only because their category was uncertain: nothing recognised the danger. Do not rely on this system to detect emergencies.
On the holdout, category prediction is slightly worse than the keyword baseline.

### Evaluation rounds

| | Round 1 | Round 2 (final) |
|---|---|---|
| Public test accuracy / macro F1 | 42.0% / 0.262 | 35.1% / 0.311 |
| Scenario holdout accuracy | 86.4% | 77.3% |
| Scenario critical recall | 33.3% | 40.0% |

Round 1 showed that calibration had removed the small classes (Human Resources, Sales and General Inquiry had 0% recall) and that the phrase rules missed
unusual incidents. Fixes: temperature scaling and a meaning-based incident check. Because round 1 influenced these changes, its data became
development data. Round 2 uses a public test fold and scenarios that had not been scored before. The rounds use different records, so the columns
are not a before-and-after comparison. Accuracy fell and macro F1 rose because the model now predicts small classes too. Round 1 reports are in
`artifacts/metrics/round_1/`.

## From model output to operational priority

Source labels are not operational levels. The ML part of the score is `25 x (P(high) + 0.5 x P(medium))`; the other 75 points come from
rules and conversation context. When the text has fewer than four known terms the ML part is 0, and the response says so.
Weights, bands, severities and floors are engineering assumptions.

## Intended use and limits

- For triage suggestions that a person reviews. Not for automatic decisions about people, money or safety.
- The category model is weak in absolute terms. Several queues overlap (Technical Support, IT Support and Product Support describe the same problems), so
  use `needs_review` and the alternatives.
- Priority labels in the dataset are close to arbitrary for similar texts, which limits what any text model can learn from them.
- English only. The rules cover common phrasings; an incident described in unusual words can be missed.
- Severity of money uses rough fixed exchange rates.
- Trained on support tickets, so internal organisational email is out of distribution.
