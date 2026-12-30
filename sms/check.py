"""Checks sms/rules.json against sms/samples.json and publishes it.

    python sms/check.py            check only
    python sms/check.py --publish  check, then write docs/sms/rules.json
"""

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUBLISHED = HERE.parent / "docs" / "sms" / "rules.json"
ENGINE = 1  # Raise only when the Android parser itself changes
MAX_CHARS = 1500


class Rules:
    """The same steps as SmsParser.kt. Change both together."""

    def __init__(self, data):
        self.fragments = data["fragments"]
        self.patterns = []  # (where, compiled), for the safety checks
        if data["engine"] > ENGINE:
            raise ValueError(f"engine {data['engine']} is newer than this parser")
        senders = data["senders"]
        self.sender_format = self.compile("senders.format", senders["format"], 2)
        self.promotional_suffix = senders["promotionalSuffix"]
        self.banks = {}
        for bank, codes in senders["banks"].items():
            for code in codes:
                if code in self.banks:
                    raise ValueError(f"sender {code} is listed twice")
                self.banks[code] = bank
        self.ignore = [
            (
                r["reason"],
                self.compile(f"ignore.{r['reason']}", r["match"]),
                self.compile(f"ignore.{r['reason']}.unless", r["unless"])
                if "unless" in r
                else None,
            )
            for r in data["ignore"]
        ]
        self.direction = [
            [(k, self.compile(f"direction[{i}].{k}", tier[k])) for k in ("debit", "credit") if k in tier]
            for i, tier in enumerate(data["direction"])
        ]
        self.balance = self.compile_all("balance", data["balance"], 3)
        self.limit = self.compile_all("limit", data["limit"], 2)
        self.amount = self.compile_all("amount", data["amount"], 1)
        self.foreign = self.compile_all("foreignAmount", data["foreignAmount"], 2)
        self.account = [
            (r["kind"], self.compile(f"account[{i}]", r["match"], 1))
            for i, r in enumerate(data["account"])
        ]
        self.channel = [
            (r["name"], self.compile(f"channel.{r['name']}", r["match"]))
            for r in data["channel"]
        ]
        self.reference = self.compile_all("reference", data["reference"], 1)
        self.party = {
            k: self.compile_all(f"party.{k}", data["party"][k], 1) for k in ("debit", "credit")
        }
        self.reject = self.compile("party.reject", data["party"]["reject"])
        for word in data["reportWords"]:
            if not re.fullmatch(r"[a-z]+", word):
                raise ValueError(f"reportWords: {word!r} must be lowercase letters only")

    def compile_all(self, where, patterns, groups):
        return [self.compile(f"{where}[{i}]", p, groups) for i, p in enumerate(patterns)]

    def compile(self, where, pattern, groups=0):
        expanded = re.sub(r"\{\{(\w+)\}\}", lambda m: self.fragments[m[1]], pattern)
        # Android and Python differ on these, so keep them out of the rules.
        if re.search(r"\(\?P|\(\?<[a-zA-Z]|\(\?[a-z]+[):]|\\[AZzGQE]|\\p", expanded):
            raise ValueError(f"{where}: named groups, inline flags, \\A, \\Z and \\p are not allowed")
        if re.search(r"(?<!\\)[{}]", re.sub(r"\{\d+(?:,\d*)?\}", "", expanded)):
            raise ValueError(f"{where}: write a literal brace as \\{{ or \\}}")
        try:
            compiled = re.compile(expanded, re.IGNORECASE | re.ASCII)
        except re.error as e:
            raise ValueError(f"{where}: {e}") from None
        if compiled.groups < groups:
            raise ValueError(f"{where}: needs {groups} capture group(s)")
        self.patterns.append((where, compiled))
        return compiled

    def parse(self, sender, text):
        header = self.sender_format.search(sender.strip())
        if not header:
            return ignored("not_a_business_sender")
        if (header[2] or "").upper() == self.promotional_suffix:
            return ignored("promotion")
        bank = self.banks.get(header[1].upper())
        text = re.sub(r"\s+", " ", text[:MAX_CHARS]).strip()

        for reason, match, unless in self.ignore:
            if match.search(text) and not (unless and unless.search(text)):
                return ignored(reason)

        # Blank out the balance and limit so they are never taken as the amount.
        limit, rest = self.take(self.limit, text)
        balance, rest = self.take(self.balance, rest)

        kind, account = self.find_account(text)
        if bank is None and account is None:
            return ignored("unknown_sender")

        result = {"bank": bank, "account": account, "accountKind": kind, "balance": balance, "limit": limit}
        direction = self.find_direction(rest)
        amount, currency = self.find_amount(rest)
        if amount is not None and direction is None and bank is not None:
            return ignored("unread")  # Money is mentioned, but no rule fits
        if direction is None or amount is None:
            if balance is not None:
                return {"type": "balance", **result}
            return ignored("no_transaction")
        return {
            "type": "transaction",
            **result,
            "direction": direction,
            "amount": amount,
            "currency": currency,
            "channel": next((n for n, p in self.channel if p.search(text)), None),
            "reference": first_group(self.reference, rest),
            "party": self.find_party(direction, rest),
        }

    def take(self, patterns, text):
        for pattern in patterns:
            m = pattern.search(text)
            if m:
                overdrawn = m[1] == "-" or (m.re.groups > 2 and (m[3] or "").lower() == "dr")
                value = ("-" if overdrawn else "") + m[2].replace(",", "")
                return value, text[: m.start()] + " ; " + text[m.end() :]
        return None, text

    def find_account(self, text):
        for kind, pattern in self.account:
            m = pattern.search(text)
            if m:
                return kind, re.search(r"\d+$", m[1])[0][-4:]
        return None, None

    def find_direction(self, text):
        for tier in self.direction:
            found = [(m.start(), k) for k, p in tier if (m := p.search(text))]
            if found:
                return min(found)[1]
        return None

    def find_amount(self, text):
        value = first_group(self.amount, text)
        if value:
            return value.replace(",", ""), "INR"
        for pattern in self.foreign:
            m = pattern.search(text)
            if m:
                return m[2].replace(",", ""), m[1].upper()
        return None, None

    def find_party(self, direction, text):
        for pattern in self.party[direction]:
            for m in pattern.finditer(text):
                name = m[1].strip(" .-")
                if len(name) > 1 and not self.reject.search(name):
                    return name
        return None


def ignored(reason):
    return {"type": "ignored", "reason": reason}


def first_group(patterns, text):
    for pattern in patterns:
        m = pattern.search(text)
        if m:
            return m[1]
    return None


def check(data):
    """Returns a list of problems; empty means the rules are safe to publish."""
    try:
        rules = Rules(data)
    except (ValueError, KeyError) as e:
        return [f"rules.json: {e!r}"]

    problems = []
    samples = json.loads((HERE / "samples.json").read_text(encoding="utf-8"))
    for i, sample in enumerate(samples, 1):
        result = rules.parse(sample["sender"], sample["text"])
        for key, want in sample["expect"].items():
            if result.get(key) != want:
                problems.append(
                    f"sample {i}: {key} is {result.get(key)!r}, expected {want!r}\n"
                    f"    {sample['text'][:110]!r}"
                )
    for test in data["selfTests"]:
        result = rules.parse(test["sender"], test["text"])
        if any(result.get(k) != test[k] for k in ("direction", "amount")):
            problems.append(f"selfTests: {test['text'][:80]!r} gave {result}")

    # A slow pattern would freeze phones, so try each one on awkward text.
    awkward = ["a " * 750, "1" * 1500, "x*" * 750, "rs 1,1 " * 214, "avl bal " * 187,
               "a/c no " * 214, "to a from b " * 125, "your card " * 150, "upi/a/1/" * 187]
    for where, pattern in rules.patterns:
        for text in awkward:
            start = time.perf_counter()
            for _ in pattern.finditer(text):
                pass
            if time.perf_counter() - start > 0.25:
                problems.append(f"{where}: too slow on long messages")
                break
    print(f"{len(samples)} samples, {len(rules.banks)} sender codes, {len(problems)} problem(s)")
    return problems


def publish(data):
    old = json.loads(PUBLISHED.read_text(encoding="utf-8")) if PUBLISHED.exists() else {}
    if {k: v for k, v in old.items() if k not in ("version", "updatedAt")} == data:
        print("No rule changes to publish")
        return
    version = old.get("version", 0) + 1
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    PUBLISHED.parent.mkdir(parents=True, exist_ok=True)
    PUBLISHED.write_text(
        json.dumps({"version": version, "updatedAt": now, **data}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Published version {version}")


if __name__ == "__main__":
    rules_data = json.loads((HERE / "rules.json").read_text(encoding="utf-8"))
    found = check(rules_data)
    if found:
        sys.exit("NOT PUBLISHED\n" + "\n".join(found))
    if "--publish" in sys.argv:
        publish(rules_data)
