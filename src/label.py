import json
from pathlib import Path
from search import search

F = Path(__file__).resolve().parent.parent / "data" / "gold" / "rental.jsonl"
rows = [json.loads(l) for l in F.read_text(encoding="utf-8").splitlines() if l.strip()]

for r in rows:
    if r["gold"] or r.get("answerable") is False:
        continue
    print("\n" + "=" * 70, f"\n{r['id']}: {r['q']}")
    cands = search(r["q"], k=8, domain="rental")
    for n, c in enumerate(cands, 1):
        print(f" [{n}] {c['id']}: {c['text'][:260]}")
    pick = input("correct ones (e.g. 1 3), Enter to skip: ").split()
    r["gold"] = [cands[int(x) - 1]["id"] for x in pick if x.isdigit() and 0 < int(x) <= len(cands)]

F.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")