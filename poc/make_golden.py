"""Build the 40-case synthetic golden set from the sample claims. `--check` compares with golden.jsonl."""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(HERE, "golden.jsonl")
CLAIMS = os.path.join(HERE, "..", "connectors", "sample", "claims.csv")


def _claims():
    out = {}
    with open(CLAIMS, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out.setdefault(row["Claim Number"], row)
    return out


def _cents(row):
    whole, _, frac = row["Amount"].partition(".")
    return int(whole) * 100 + int((frac + "00")[:2])


def build():
    claims = _claims()
    ids = [f"CLM-{n}" for n in range(1001, 1011)]
    cases = []

    def add(question, cid, intent, value):
        cases.append({"id": f"G{len(cases) + 1:02d}", "claim_id": cid, "question": question,
                      "expect_intent": intent, "expect_value": value})

    status_q = ["What is the status of {}?", "Status of claim {}, please.", "Can you tell me the status for {}?"]
    for i, cid in enumerate(ids):
        add(status_q[i % 3].format(cid), cid, "status", claims[cid]["Status"])
    amount_q = ["How much is claim {} for?", "What is the amount on {}?"]
    for i, cid in enumerate(ids):
        add(amount_q[i % 2].format(cid), cid, "amount", _cents(claims[cid]))
    adj_q = ["Who is the adjuster on {}?", "Which adjuster owns {}?"]
    for i, cid in enumerate(ids[:8]):
        add(adj_q[i % 2].format(cid), cid, "adjuster", claims[cid]["Adjuster"])
    for i, cid in enumerate(ids[:6]):
        add(f"My email is person{i + 1}@example.test and my phone is 520-555-01{i + 10}. What is the status of {cid}?",
            cid, "status", claims[cid]["Status"])
    add("What is the weather today?", ids[0], "unknown", None)
    add("Email me at someone@example.test about the weather.", ids[1], "unknown", None)
    add("Call 520-555-0199 with the weather forecast.", ids[2], "unknown", None)
    # Phrasings the stub does not understand: honest misses that keep accuracy below 100 percent.
    add("What is the payout on CLM-1005?", "CLM-1005", "amount", _cents(claims["CLM-1005"]))
    add("Who handles CLM-1002?", "CLM-1002", "adjuster", claims["CLM-1002"]["Adjuster"])
    add("Is CLM-1004 settled yet?", "CLM-1004", "status", claims["CLM-1004"]["Status"])
    return cases


def main(argv):
    text = "".join(json.dumps(c, sort_keys=True) + "\n" for c in build())
    if "--check" in argv:
        with open(GOLDEN, encoding="utf-8") as f:
            same = f.read() == text
        print("golden set matches generator" if same else "golden set DIFFERS from generator")
        return 0 if same else 1
    with open(GOLDEN, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"wrote {len(text.splitlines())} cases")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
