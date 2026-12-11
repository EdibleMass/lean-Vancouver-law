#!/usr/bin/env python3
"""Draw a fixed random sample of the citations read out of the Charter, for a reader to judge.

Usage:
  python3 tools/sample_citations.py          # rewrite results/script/vancouver-charter-citation-sample.json

The references to the Charter's own provisions are read out of the words
by tools/refs.py, which is trusted code. The kernel proves where each
reading lands; it cannot prove the reading is what the sentence says.
This program draws SAMPLE readings with a fixed seed and writes each one
with the words around it, so that a person can mark it "as written" or
"misread". Judgements already in the output file are kept when the same
reading is drawn again; a reading that is new or has changed is written
with `"judgement": null`.

A sample measures wrong readings among the citations that were read. It
says nothing about citations that were missed altogether.
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse_charter as pc  # noqa: E402

SEED = 20261211
SAMPLE = 70
OUT = os.path.join(pc.ROOT, "results", "script", "vancouver-charter-citation-sample.json")


def main():
    with open(pc.MANIFEST, encoding="utf-8") as f:
        rec = json.load(f)["documents"][pc.DOC_ID]
    c = pc.parse(os.path.join(pc.ROOT, rec["cache"]))      # not finish(): keep every quotation
    picks = sorted(random.Random(SEED).sample(range(len(c.refs)), SAMPLE))
    old = {}
    judged_by = None
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            prev = json.load(f)
        judged_by = prev.get("judged_by")
        for it in prev["items"]:
            old[(it["site"], it["cite"], it["read_as"], it["words"])] = it
    items = []
    for i in picks:
        r = c.refs[i]
        read_as = f"section {r['label']}" + (f" {r['sub']}" if r["sub"] else "")
        key = (r["site"], r["cite"], read_as, r["_quote"])
        kept = old.get(key, {})
        items.append({"n": i, "site": r["site"], "cite": r["cite"], "read_as": read_as,
                      "words": r["_quote"], "judgement": kept.get("judgement"),
                      **({"note": kept["note"]} if kept.get("note") else {})})
    tally = {}
    for it in items:
        tally[it["judgement"] or "not judged"] = tally.get(it["judgement"] or "not judged", 0) + 1
    out = {
        "instrument": "vancouver-charter",
        "layer": "script (not proved)",
        "about": "A fixed random sample of the readings tools/refs.py made of citations of the "
                 "Charter's own provisions. `words` is the source text around the citation, "
                 "`read_as` is the target this project recorded. Each judgement says whether "
                 "`read_as` is what the words say. It is not a judgement about the law.",
        "source": {"url": rec["url"], "retrieved_at": rec["retrieved_at"], "sha256": rec["sha256"]},
        "seed": SEED,
        "population": len(c.refs),
        "sample": SAMPLE,
        "judged_by": judged_by,
        "tally": tally,
        "items": items,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(json.dumps(tally))


if __name__ == "__main__":
    main()
