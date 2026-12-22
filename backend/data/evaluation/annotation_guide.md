# Annotation guide for the demonstration dataset

**Status: provisional.** Labels in `demo_ground_truth.csv` were generated with the scenarios by the
project author. They have not been reviewed by independent humans. After review, change
`label_status` from `provisional-auto-generated` to `human-reviewed`.

Label from the email and its earlier thread messages only. Do not look at system output.

## Priority

| Level | Use when |
|---|---|
| CRITICAL | Ongoing danger to people, security breach, data loss, or a service or operation stopped for many people. Urgency words are not required. |
| HIGH | A deadline within about 48 hours with a consequence, an overdue obligation, or repeated follow-ups without an answer. |
| MEDIUM | One person or company needs something done, with no immediate consequence. |
| LOW | Information, social messages, marketing, commitments made by the sender, automatic replies, resolved matters. |

Ignore words such as "urgent" unless the content supports them.

## Other columns

- `partition`: `dev` families may be used to adjust rules. `holdout` families may not.
- `expected_category`: a configured category. Empty means not scored (marketing, vague or mixed emails).
- `expected_actions`: every action the sender asks for, separated by `;`. Ignore completed or negated actions.
- `expected_deadline`: when the recipient must act. Not meetings, past dates or the sender's own commitments.
  A date without a time means 23:59 local time (Asia/Kolkata); "EOD" means 18:00.
- `expected_thread`: emails about the same case from the same participants share a value.
- `is_duplicate`: 1 for the later copy of the same email from the same sender.
- `expect_review`: 1 when a careful person could not decide without asking.

## Process

Two people label independently, then settle disagreements together and record Cohen's kappa.
Never change a label because the system disagrees with it.
