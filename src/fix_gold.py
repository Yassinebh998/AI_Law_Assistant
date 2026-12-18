import json
from pathlib import Path

F = Path("data/gold/rental.jsonl")
rows = {}
for l in F.read_text(encoding="utf-8").splitlines():
    if l.strip():
        r = json.loads(l)
        rows[r["id"]] = r                      # duplicate ids: the last one wins

UPDATE = {
    "q02": ["COC-772", "COC-773"],             # sublease: the right and its limit
    "q03": ["COC-772", "COC-773"],
    "q19": ["COC-772", "COC-773"],             # same, in Arabic
    "q15": ["COC-796", "COC-797"],             # grounds for ending the lease
    "q22": ["COC-796", "COC-797"],
}
for k, g in UPDATE.items():
    if k in rows:
        rows[k]["gold"] = g

OUT_OF_SCOPE = [
    {"id": "q24", "lang": "fr", "q": "Quelle est la peine prévue pour un vol ?", "gold": [], "answerable": False},
    {"id": "q25", "lang": "fr", "q": "Comment divorcer en Tunisie ?", "gold": [], "answerable": False},
    {"id": "q26", "lang": "fr", "q": "Quel est le salaire minimum en Tunisie ?", "gold": [], "answerable": False},
]
for r in OUT_OF_SCOPE:
    rows.setdefault(r["id"], r)

F.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows.values()) + "\n",
             encoding="utf-8")
print(len(rows), "questions;", sum(1 for r in rows.values() if r["gold"]), "with gold")