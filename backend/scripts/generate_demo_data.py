"""Generate the reproducible 300-email demonstration dataset.

Writes inputs to data/demo/emails.csv and labels to data/evaluation/demo_ground_truth.csv.
The two files share only `message_id`; no label or scenario name appears in the inputs.
"""
from __future__ import annotations

import csv
import random
import re
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts import demo_scenarios as S
from scripts import holdout_scenarios as F

ROOT = Path(__file__).resolve().parent.parent
ZONE = ZoneInfo("Asia/Kolkata")
START = datetime(2026, 11, 16, 9, 0, tzinfo=ZONE)  # a Monday
SEED = 42

FIRST = ["Aarav", "Ananya", "Arjun", "Bhavna", "Chetan", "Deepa", "Dev", "Divya", "Esha", "Farhan", "Gauri", "Harish", "Ishita", "Jatin", "Kavya",
         "Kiran", "Lakshmi", "Manoj", "Meera", "Nandini", "Nikhil", "Pooja", "Pranav", "Priya", "Rahul", "Ritu", "Rohan", "Sahil", "Sana", "Shreya",
         "Siddharth", "Sneha", "Suresh", "Tanvi", "Uday", "Varun", "Vidya", "Vikram", "Yash", "Zoya"]
LAST = ["Agarwal", "Banerjee", "Bhat", "Chatterjee", "Das", "Desai", "Gupta", "Iyer", "Jain", "Joshi", "Kapoor", "Khan", "Kulkarni", "Mehta", "Menon",
        "Mishra", "Nair", "Patel", "Pillai", "Rao", "Reddy", "Shah", "Sharma", "Singh", "Verma"]
CITY = ["Pune", "Chennai", "Mumbai", "Hyderabad", "Kochi", "Jaipur", "Bengaluru", "Lucknow", "Indore", "Nagpur"]
COMPANY = ["Suvarna Textiles", "Neelkanth Foods", "Trishul Logistics", "Vaayu Interiors", "Madhuvan Exports", "Kaveri Instruments",
           "Aranya Packaging", "Sagarika Marine", "Udaan Learning", "Himadri Pharma"]
MAILBOX = {S.HR: "hr", S.IT: "it-helpdesk", S.TS: "support", S.PS: "support", S.BILL: "accounts", S.RET: "support", S.OUT: "support",
           S.SALES: "sales", S.CS: "support", S.GEN: "info", S.PROC: "procurement", "": "info"}
TYPOS = {"receive": "recieve", "received": "recieved", "tomorrow": "tommorow", "address": "adress", "separately": "seperately", "which": "wich",
         "because": "becuase", "their": "thier"}

INPUT_COLUMNS = ["message_id", "in_reply_to", "references", "sender", "recipients", "received_at", "subject", "body"]
LABEL_COLUMNS = ["message_id", "partition", "scenario", "family", "expected_category", "expected_priority", "expected_actions", "expected_deadline",
                 "expected_thread", "is_duplicate", "expect_review", "label_status"]


class Generator:
    def __init__(self, seed: int = SEED, prefix: str = "m") -> None:
        self.random = random.Random(seed)
        self.prefix = prefix
        self.inputs: list[dict] = []
        self.labels: list[dict] = []
        people = [f"{f} {l}" for f in FIRST for l in LAST]
        self.random.shuffle(people)
        self.people = iter(people)  # every scenario instance gets a different person
        self.number = 0

    def facts(self) -> dict:
        r = self.random
        amount = r.choice([1850, 4999, 7250, 12400, 18750, 24500, 36900, 58200, 84000, 145000])
        grouped = re.sub(r"(\d)(?=(\d\d)+\d$)", r"\1,", str(amount))
        serial = lambda: r.randint(10000, 99999)  # noqa: E731
        return {"name": next(self.people), "other": f"{r.choice(FIRST)} {r.choice(LAST)}", "city": r.choice(CITY), "company": r.choice(COMPANY),
                "amt": r.choice(["₹{}", "Rs. {}", "INR {}", "Rs {}/-"]).format(grouped), "inv": f"INV-{serial()}", "ord": f"ORD-{serial()}",
                "ord2": f"ORD-{serial()}", "tkt": f"TKT-{serial()}", "ref": f"REF-{serial()}", "po": f"PO-{serial()}", "emp": f"EMP-{serial()}",
                "utr": f"UTR-{serial()}{serial()}"}

    def moment(self) -> datetime:
        """A working-hours time on one of thirty days."""
        return START + timedelta(days=self.random.randint(0, 29), hours=self.random.randint(0, 6), minutes=self.random.randint(0, 59))

    def add(self, *, partition, scenario, family, category, priority, actions, subject, body, sender, recipient, received, thread="", reply_to=None,
            references=(), deadline="", duplicate=False, review=False, typos=True) -> str:
        self.number += 1
        message_id = f"<{self.prefix}{self.number:04d}.{self.random.getrandbits(32):08x}@example.com>"
        if typos and self.random.random() < 0.12:
            body = re.sub(r"\b(" + "|".join(TYPOS) + r")\b", lambda m: TYPOS[m.group()], body)
        self.inputs.append(dict(zip(INPUT_COLUMNS, [message_id, reply_to or "", " ".join(references), sender, recipient, received.isoformat(), subject, body])))
        self.labels.append(dict(zip(LABEL_COLUMNS, [
            message_id, partition, scenario, family, category, priority, ";".join(actions), deadline, thread or f"single-{self.number}",
            int(duplicate), int(review), "provisional-auto-generated"])))
        return message_id

    def singles(self, scenario: str, families: list[tuple], copies: int, review: bool = False) -> None:
        for index, (partition, category, priority, actions, subject, body, *rest) in enumerate(families):
            for _ in range(copies):
                facts, received = self.facts(), self.moment()
                self.add(partition=partition, scenario=scenario, family=f"{scenario}-{index:02d}", category=category, priority=priority, actions=actions,
                         subject=subject.format(**facts), body=body.format(**facts), sender=address(facts["name"]),
                         recipient=f"{MAILBOX[category]}@example.com", received=received, review=review,
                         deadline=resolve(rest[0], received) if rest and rest[0] else "")

    def threads(self, threads=S.THREADS) -> None:
        for index, (partition, category, subject, messages) in enumerate(threads):
            facts, received = self.facts(), START + timedelta(days=index % 8, hours=index % 5, minutes=7 * index)
            customer, mailbox = address(facts["name"]), f"{MAILBOX[category]}@example.com"
            chain: list[str] = []
            for position, (who, gap, body, priority, actions) in enumerate(messages):
                received += timedelta(hours=gap)
                # Every third thread loses its headers, as happens when a customer writes a new mail.
                headers = bool(chain) and index % 3 != 2
                sender, recipient = (customer, mailbox) if who == "c" else (mailbox, customer)
                title = subject.format(**facts)
                chain.append(self.add(
                    partition=partition, scenario="conversation", family=f"conversation-{index:02d}", category=category if position == 0 else "",
                    priority=priority, actions=actions, subject=title if position == 0 else f"Re: {title}", body=body.format(**facts), sender=sender,
                    recipient=recipient, received=received, thread=f"thread-{index:02d}", reply_to=chain[-1] if headers else None,
                    references=chain if headers else (), typos=False))

    def duplicates(self) -> None:
        for index, (partition, category, priority, actions, subject, body) in enumerate(S.DUPLICATE_BASES):
            facts, received = self.facts(), self.moment()
            for copy in range(2):
                self.add(partition=partition, scenario="duplicate_or_resolved", family=f"duplicate-{index:02d}", category=category, priority=priority,
                         actions=actions, subject=subject.format(**facts), body=body.format(**facts), sender=address(facts["name"]),
                         recipient=f"{MAILBOX[category]}@example.com", received=received + timedelta(minutes=9 * copy), thread=f"duplicate-{index:02d}",
                         duplicate=bool(copy), typos=False)


def address(name: str) -> str:
    return name.lower().replace(" ", ".") + "@example.com"


def resolve(spec: str, received: datetime) -> str:
    """Expected deadline, computed separately from the extractor being evaluated."""
    if match := re.fullmatch(r"\+(\d+)h", spec):
        return (received + timedelta(hours=int(match[1]))).isoformat()
    day, clock = spec.split()
    at = time.fromisoformat(clock)
    if day == "nextmon":
        date = received.date() + timedelta(days=7 - received.weekday())
    elif day == "fri":
        date = received.date() + timedelta(days=(4 - received.weekday()) % 7 or 7)
    else:
        date = received.date() + timedelta(days=int(day.rstrip("d")))
    return datetime.combine(date, at, ZONE).isoformat()


def write(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, columns)
        writer.writeheader()
        writer.writerows(rows)


def build() -> tuple[list[dict], list[dict]]:
    g = Generator()
    g.singles("normal", S.NORMAL, 2)
    g.threads()
    g.singles("fake_urgent", S.FAKE_URGENT, 2)
    g.singles("hidden_critical", S.HIDDEN_CRITICAL, 2)
    g.singles("deadline", S.DEADLINES, 2)
    g.singles("multi_intent", S.MULTI_INTENT, 2)
    g.singles("commitment", S.COMMITMENTS, 2)
    g.singles("ambiguous", S.AMBIGUOUS, 1, review=True)
    g.duplicates()
    g.singles("duplicate_or_resolved", S.RESOLVED, 1)
    # Every family of this set was seen in evaluation round 1, so all of it is development data now.
    for label in g.labels:
        label["partition"] = "dev" if label["partition"] == "dev" else "former_holdout"
    return ordered(g)


def build_holdout() -> tuple[list[dict], list[dict]]:
    """The fresh holdout: other families and message IDs, in separate files."""
    g = Generator(seed=2027, prefix="h")
    for scenario, families in (("hidden_critical", F.CRITICAL), ("fake_urgent_or_calm", F.FAKE_AND_CALM), ("request", F.REQUESTS), ("deadline", F.DATED),
                               ("resolved", F.RESOLVED)):
        g.singles(scenario, families, 1)
    g.singles("ambiguous", F.UNCLEAR, 1, review=True)
    g.threads(F.THREADS)
    return ordered(g)


def ordered(g: Generator) -> tuple[list[dict], list[dict]]:
    order = sorted(range(len(g.inputs)), key=lambda i: g.inputs[i]["received_at"])
    return [g.inputs[i] for i in order], [g.labels[i] for i in order]


def main() -> None:
    inputs, labels = build()
    write(ROOT / "data" / "demo" / "emails.csv", INPUT_COLUMNS, inputs)
    write(ROOT / "data" / "evaluation" / "demo_ground_truth.csv", LABEL_COLUMNS, labels)
    fresh, fresh_labels = build_holdout()
    write(ROOT / "data" / "evaluation" / "holdout_emails.csv", INPUT_COLUMNS, fresh)
    write(ROOT / "data" / "evaluation" / "holdout_ground_truth.csv", LABEL_COLUMNS, fresh_labels)
    print(f"{len(fresh)} fresh holdout emails")
    counts: dict[str, int] = {}
    for row in labels:
        counts[row["scenario"]] = counts.get(row["scenario"], 0) + 1
    print(f"{len(inputs)} emails: {counts}")
    print({p: sum(r["partition"] == p for r in labels) for p in ("dev", "former_holdout")})


if __name__ == "__main__":
    main()
