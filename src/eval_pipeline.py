import json, sys, time
from collections import defaultdict
from pathlib import Path
from generate import rewrite, retrieve      # importing loads the embedding model

ROOT = Path(__file__).resolve().parent.parent
F = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "gold" / "synthetic.jsonl"
CACHE = ROOT / "data" / "gold" / "rewrite_cache.json"
cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}

rows = {}
for l in F.read_text(encoding="utf-8").splitlines():
    if l.strip():
        r = json.loads(l); rows[r["id"]] = r
rows = [r for r in rows.values() if r["gold"] and r.get("answerable") is not False]

failed = 0
for r in rows:                                  # 1) rewrites, cached and resumable
    if r["q"] in cache:
        continue
    lang, qs, dom = rewrite(r["q"])
    if qs == [r["q"]] and dom == "other":       # looks like a failed call: do not cache
        failed += 1
        continue
    cache[r["q"]] = {"queries": qs, "domain": dom}
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    time.sleep(2)
print(f"{len(cache)} rewrites cached, {failed} failed (run again later to fill them)")

stats = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
routed = 0
for r in rows:                                  # 2) retrieval with and without routing
    c = cache.get(r["q"])
    if not c:
        continue
    routed += c["domain"] == "rental"
    gold = set(r["gold"])
    for name, dom in (("rewrite only", None),
                      ("rewrite + routing", "rental" if c["domain"] == "rental" else None)):
        ids = [a["id"] for a in retrieve(r["q"], c["queries"], k=8, domain=dom)]
        rank = next((i for i, x in enumerate(ids, 1) if x in gold), None)
        for lang in (r["lang"], "all"):
            m = stats[name][lang]
            for k in (1, 3, 5):
                m[f"hit@{k}"].append(int(rank is not None and rank <= k))
            m["mrr"].append(1 / rank if rank else 0)
        if name == "rewrite + routing" and (rank is None or rank > 5):
            print("MISS", r["id"], "| expected", sorted(gold), "| got", ids[:5])

print(f"\nrouted to rental: {routed} of {len(cache)} questions (all gold articles are in the lease block)")
for name, by_lang in stats.items():
    print(f"\n===== {name} =====")
    for lang, m in by_lang.items():
        print(f"[{lang}] n={len(m['mrr'])}  " + "  ".join(f"{k}={sum(v)/len(v):.2f}" for k, v in m.items()))