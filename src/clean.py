import json, re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "processed" / "articles.jsonl"
OUT = ROOT / "data" / "processed" / "coc_clean.json"

def fix(s: str) -> str:
    if any(m in s for m in ("├", "ÔÇ")):          # cp437 mojibake markers
        try:
            s = s.encode("cp437").decode("utf-8")
        except UnicodeError:
            pass
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"\s+", " ", s).strip()

data = [json.loads(l) for l in open(SRC, encoding="utf-8-sig") if l.strip()]
clean, empty = [], []
for r in data:
    r = {k: fix(v) if isinstance(v, str) else v for k, v in r.items()}
    if len(r["text"]) < 20:
        empty.append(r["id"])
        continue
    r["domain"] = "rental" if 727 <= r["number"] <= 804 else "other"
    clean.append(r)

json.dump(clean, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(clean), "kept; dropped:", empty)