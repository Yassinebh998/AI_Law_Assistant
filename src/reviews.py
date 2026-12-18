import json, re, shutil
from pathlib import Path

F = Path("data/gold/synthetic.jsonl")
art = {r["id"]: r for r in json.load(open("data/processed/coc_clean.json", encoding="utf-8"))}
rows = [json.loads(l) for l in F.read_text(encoding="utf-8").splitlines() if l.strip()]
shutil.copy(F, "data/gold/synthetic.before_review.jsonl")

words = lambda s: {w for w in re.findall(r"\w+", s.lower()) if len(w) > 4}

def save():
    F.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

todo = [r for r in rows if not r.get("reviewed")]
print(f"{len(todo)} questions to review (Enter = keep, d = delete, q = save and quit)\n")

for r in todo:
    a = art[r["gold"][0]]
    if r["lang"] == "fr":
        ov = len(words(r["q"]) & words(a["text"])) / max(1, len(words(r["q"])))
        flag = f"  <-- overlap {ov:.0%}, may be too easy" if ov > 0.6 else f"  (overlap {ov:.0%})"
    else:
        flag = "  (Arabic)"
    print("-" * 70)
    print(f"[{r['id']}] {r['q']}{flag}")
    print(f"   {a['id']}: {a['text'][:350]}")
    c = input("   > ").strip().lower()
    if c == "q":
        break
    if c == "d":
        r["deleted"] = True
    else:
        r["reviewed"] = True

rows = [r for r in rows if not r.get("deleted")]
save()
print(f"\nSaved: {len(rows)} questions kept, {sum(1 for r in rows if r.get('reviewed'))} reviewed")