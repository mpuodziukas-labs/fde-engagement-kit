"""Deterministic stand-in for a language model, behind a one-method interface.

complete(prompt, record) -> {"intent", "value", "text"}. `seen` records everything the model was given,
so tests can prove what did and did not reach it.
"""
import json

INTENTS = [("status", ("status", "state of")), ("amount", ("how much", "amount")), ("adjuster", ("adjuster",))]


class StubModel:
    name = "stub-1"
    intents = INTENTS

    def __init__(self):
        self.seen = []

    def complete(self, prompt, record):
        self.seen.append(prompt)
        self.seen.append(json.dumps(record, sort_keys=True))
        low = prompt.lower()
        for intent, keys in self.intents:
            if any(k in low for k in keys):
                value = record[{"status": "status", "amount": "amount_cents", "adjuster": "adjuster"}[intent]]
                return {"intent": intent, "value": value, "text": _sentence(intent, record["claim_id"], value)}
        return {"intent": "unknown", "value": None, "text": f"I cannot answer that question: {prompt}"}


class DegradedModel(StubModel):
    """Planted regression: only understands status questions."""

    intents = INTENTS[:1]


def _sentence(intent, claim_id, value):
    if intent == "status":
        return f"Claim {claim_id} is {value}."
    if intent == "amount":
        return f"Claim {claim_id} amount is ${value / 100:,.2f}."
    return f"Claim {claim_id} is handled by {value}."
