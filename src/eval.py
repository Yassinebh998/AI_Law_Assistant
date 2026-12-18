import json
from pathlib import Path
from collections import defaultdict
import sys
from search import search

DOMAIN = None           # try "rental" to restrict search to articles 727-804
F = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / "data" / "gold" / "rental.jsonl"
raw = [json.loads(l) for l in F.read_text(encoding="utf-8").splitlines() if l.strip()]
uniq = {}
for r in raw:
    if r["id"] in uniq:
        print("duplicate id (keeping the last one):", r["id"])
    uniq[r["id"]] = r
rows = [r for r in uniq.values() if r["gold"] and r.get("answerable") is not False]
print(f"{len(rows)} questions with gold, domain={DOMAIN}", flush=True)

stats = defaultdict(lambda: defaultdict(list))
for n, r in enumerate(rows, 1):
    print(f"[{n}/{len(rows)}] {r['id']}", flush=True)
    ids = [c["id"] for c in search(r["q"], k=10, domain=DOMAIN)]
    gold = set(r["gold"])
    rank = next((i for i, x in enumerate(ids, 1) if x in gold), None)
    for lang in (r["lang"], "all"):
        for k in (1, 3, 5):
            stats[lang][f"hit@{k}"].append(int(rank is not None and rank <= k))
        stats[lang]["recall@5"].append(len(gold & set(ids[:5])) / len(gold))
        stats[lang]["mrr"].append(1 / rank if rank else 0)
    if rank is None or rank > 5:
        print("   MISS | expected", sorted(gold), "| got", ids[:5], flush=True)

print("\n===== RESULTS =====")
if not stats:
    print("No results.")
for lang, m in stats.items():
    print(f"\n[{lang}] n={len(m['mrr'])}")
    for name, vals in m.items():
        print(f"  {name}: {sum(vals) / len(vals):.2f}")