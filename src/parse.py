import re, json
from pathlib import Path

RAW = Path("data/processed/coc_raw.txt")
OUT = Path("data/processed/articles.jsonl")
REP = Path("data/processed/repealed.json")

SUF = ["", "bis", "ter", "quater", "quinquies", "sexies", "septies", "octies"]
RANK = {s: i for i, s in enumerate(SUF)}
HEAD = re.compile(r"^[ \t]*Article[ \t]*(Premier|\d+)(?:er)?[ \t]*(bis|ter|quater|quinquies|sexies|septies|octies)?\b[ \t]*(.*)$", re.I)
STRUCT = re.compile(r"^(?:(LIVRE|TITRE)\b|(Chapitre|Section|Sous-section)[ \t]+(?:Premi[eè]re?|[IVX]+|\d+)\b)")
LEVELS = ["livre", "titre", "chapitre", "section", "sous-section"]

def is_struct(s):
    return bool(STRUCT.match(s.strip())) or s.strip().startswith("(les article")

lines = RAW.read_text(encoding="utf-8").splitlines()

# start at the LAST "Article premier": the first one belongs to the promulgating law
starts = [i for i, l in enumerate(lines)
          if (m := HEAD.match(l)) and m.group(1).lower() in ("premier", "1")]
first_art = starts[-1]
book = [i for i, l in enumerate(lines[:first_art]) if l.strip().upper().startswith("LIVRE PREMIER")]
lines = lines[(book[-1] if book else first_art):]

articles, rejected = [], []
ctx = {k: "" for k in LEVELS}
cur, last, skipping, i = None, (0, 0), False, 0

while i < len(lines):
    line = lines[i]; s = line.strip()

    m = HEAD.match(line)
    if m:
        g = m.group(1).lower()
        num = 1 if g == "premier" else int(g)
        suf = (m.group(2) or "").lower()
        rest = m.group(3).strip()
        key = (num, RANK[suf])
        if (rest == "" or rest.startswith("(") or rest == ".") and key > last and num - last[0] <= 100:
            note = rest
            k = 0
            while "(" in note and ")" not in note and k < 3 and i + 1 < len(lines):
                i += 1; k += 1; note += " " + lines[i].strip()
            if cur: articles.append(cur)
            cur = {"id": f"COC-{num}" + (f"-{suf}" if suf else ""), "code": "COC",
                   "number": num, "suffix": suf, "amendment": note.strip(" ."),
                   **{k2: ctx[k2] for k2 in LEVELS}, "lines": [], "language": "fr"}
            last = key; i += 1; continue
        rejected.append(s[:90])

    if skipping:                       # inside a "(les articles X à Y ... abrogés ...)" note
        if ")" in s: skipping = False
        i += 1; continue
    if s.startswith("(les article"):
        skipping = ")" not in s
        i += 1; continue

    sm = STRUCT.match(s)
    if sm:                             # Livre / Titre / Chapitre / Section + its title lines
        level = (sm.group(1) or sm.group(2)).lower()
        title, j = [], i + 1
        while j < len(lines) and lines[j].strip() and len(title) < 4 \
                and not HEAD.match(lines[j]) and not is_struct(lines[j]):
            title.append(lines[j].strip()); j += 1
        ctx[level] = (s + " " + " ".join(title)).strip()
        for lower in LEVELS[LEVELS.index(level) + 1:]:
            ctx[lower] = ""
        i = j; continue

    if cur is not None and s and not (s.isdigit() and len(s) <= 3):   # drop page numbers
        cur["lines"].append(s)
    i += 1

if cur: articles.append(cur)

# repealed ranges announced in the text
full = "\n".join(lines)
repealed = [{"from": int(a), "to": int(b), "law": c.strip()} for a, b, c in re.findall(
    r"articles?\s+(\d+)\s+à\s+(\d+)\s+(?:inclus\s+)?ont\s+été\s+abrogés\s+par\s+(?:la\s+)?loi\s+n°\s*([\d\-]+)", full)]
REP.write_text(json.dumps(repealed, ensure_ascii=False, indent=1), encoding="utf-8")

with OUT.open("w", encoding="utf-8") as f:
    for a in articles:
        a["text"] = re.sub(r"\s+", " ", " ".join(a.pop("lines"))).strip()
        f.write(json.dumps(a, ensure_ascii=False) + "\n")

# ---- diagnostics ----
found = {a["number"] for a in articles}
rep_nums = {n for r in repealed for n in range(r["from"], r["to"] + 1)}
unexplained = [n for n in range(1, 1532) if n not in found and n not in rep_nums]
print("records:", len(articles), "| distinct numbers:", len(found))
print("repealed ranges:", [(r["from"], r["to"]) for r in repealed])
print("missing and NOT explained by a repeal note:", len(unexplained), unexplained[:60])
lease_missing = [n for n in range(727, 805) if n not in found]
print("lease 727-804 missing:", len(lease_missing), lease_missing[:20])
print("rejected heading-like lines:", len(rejected), rejected[:10])
by_len = sorted(articles, key=lambda a: len(a["text"]))
print("\nshortest:", [(a["id"], len(a["text"])) for a in by_len[:6]])
print("longest: ", [(a["id"], len(a["text"])) for a in by_len[-6:]])
for want in ("COC-93-bis", "COC-727"):
    a = next((x for x in articles if x["id"] == want), None)
    if a: print("\n", json.dumps(a, ensure_ascii=False, indent=1)[:900])