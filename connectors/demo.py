"""Ingest the bundled sample files and assert the expected counts. Exit 0 only when they match."""
import os
import sys

from connectors.ingest import Pipeline, Store, check_unique

HERE = os.path.dirname(os.path.abspath(__file__))
EXPECT_CSV = {"accepted": 10, "duplicate": 1, "dead_lettered": 2}
EXPECT_WEBHOOK = {"accepted": 2, "duplicate": 1, "dead_lettered": 0}


def run(dead_letter_path):
    store = Store()
    pipe = Pipeline(store, dead_letter_path)
    with open(os.path.join(HERE, "sample", "claims.csv"), encoding="utf-8") as f:
        csv_res = pipe.ingest_csv(f.read())
    with open(os.path.join(HERE, "sample", "webhook.json"), encoding="utf-8") as f:
        wh_res = pipe.ingest_webhook(f.read())
    return store, csv_res, wh_res


def main(argv):
    out = argv[argv.index("--out") + 1] if "--out" in argv else os.path.join(HERE, "..", ".verify-out")
    dead = os.path.join(out, "dead-letter.jsonl")
    if os.path.exists(dead):
        os.truncate(dead, 0)
    store, csv_res, wh_res = run(dead)
    print(f"csv:     {csv_res}")
    print(f"webhook: {wh_res}")
    print(f"stored rows: {len(store.rows)}, dead letters: {csv_res['dead_lettered'] + wh_res['dead_lettered']}")
    ok = csv_res == EXPECT_CSV and wh_res == EXPECT_WEBHOOK and not check_unique(store) and len(store.rows) == 12
    print("connectors demo OK" if ok else "connectors demo FAILED: counts differ from expectation")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
