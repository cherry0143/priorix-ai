"""Write tests/fixtures/tickets_fixture.csv: a SYNTHETIC stand-in with the public dataset's columns.

Texts are random words from per-label vocabularies. It exercises code paths only; scores
obtained on it say nothing about real performance.
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "tickets_fixture.csv"
QUEUES = {
    "Technical Support": "error crash software bug screen freeze driver module plugin patch install log",
    "Billing and Payments": "invoice payment refund charge billing amount bank transaction receipt card tax balance",
    "Human Resources": "leave payroll salary holiday recruitment policy employee training joining appraisal manager attendance",
    "Returns and Exchanges": "return exchange parcel damaged replacement size courier pickup box item warranty delivery",
}
PRIORITIES = {"high": "outage blocked severe halted failing losing", "medium": "delay intermittent slower partial unclear inconvenient",
              "low": "wondering suggestion curious someday optional information"}
FILLER = ("team office yesterday product account colleague system branch month report meeting customer project window table garden river lamp "
          "bridge carpet kettle mirror ladder pencil basket ticket harbour valley engine copper marble velvet thunder orchard lantern").split()
COLUMNS = ["subject", "body", "answer", "type", "queue", "priority", "language", "version", "tag_1", "tag_2"]


def build(seed: int = 7) -> list[dict]:
    rng = random.Random(seed)

    def row(queue: str, priority: str, language: str = "en") -> dict:
        words = rng.sample(QUEUES[queue].split(), 6) + rng.sample(PRIORITIES[priority].split(), 3) + rng.sample(FILLER, 18)
        rng.shuffle(words)
        return {"subject": " ".join(words[:4]), "body": "\\n\\n".join([" ".join(words[4:15]), " ".join(words[15:])]), "answer": f"LEAKED ANSWER {queue} {priority}",
                "type": "Incident", "queue": queue, "priority": priority, "language": language, "version": "1", "tag_1": queue, "tag_2": priority}

    rows = [row(q, p) for q in QUEUES for p in PRIORITIES for _ in range(30)]
    rows += [dict(rows[i]) for i in range(0, 50, 10)]  # exact duplicates
    for i in range(5, 105, 10):  # near duplicates: a few words appended
        rows.append({**rows[i], "body": rows[i]["body"] + " many thanks indeed"})
    rows.append({**rows[1], "queue": "Human Resources"})  # same text, conflicting label
    rows += [row("Technical Support", "low", "de") for _ in range(10)]
    rows.append({**rows[2], "subject": "", "body": "  "})
    return rows


if __name__ == "__main__":
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with TARGET.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        writer.writeheader()
        writer.writerows(build())
    print(f"Wrote {TARGET}")
