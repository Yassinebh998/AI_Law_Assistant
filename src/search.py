import json, re
from pathlib import Path
import chromadb
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parent.parent
MODEL = "BAAI/bge-m3"        # must be the same model used in index.py
LOW_MEMORY = False           # True = load the model in float16 (about half the RAM)

P = ROOT / "data" / "processed"
data = json.load(open(P / "coc_clean.json", encoding="utf-8"))
by_id = {r["id"]: r for r in data}

REP = json.load(open(P / "repealed.json", encoding="utf-8"))
REPEALED = {n for r in REP if r["to"] <= 1531 for n in range(r["from"], r["to"] + 1)}

print(f"Loading embedding model ({MODEL})...")
if LOW_MEMORY:
    import torch
    model = SentenceTransformer(MODEL, model_kwargs={"torch_dtype": torch.float16})
else:
    model = SentenceTransformer(MODEL)

col = chromadb.PersistentClient(str(ROOT / "chroma_db")).get_collection("coc")

tok = lambda s: re.findall(r"\w+", s.lower())
bm25 = BM25Okapi([tok(r["text"]) for r in data])

# ---------- Arabic support: legal glossary (Arabic stem -> French COC terms) ----------
def norm_ar(s):
    s = re.sub(r"[أإآ]", "ا", s).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"[\u064B-\u0652]", "", s)          # remove diacritics

GLOSSARY = {
    "مكتري": "preneur locataire", "مكري": "bailleur",
    "كراء": "louage bail location loyer", "اكتراء": "louage bail",
    "عقار": "immeuble chose louée", "الباطن": "sous-louer sous-location sous-locataire",
    "التزام": "obligations", "اصلاح": "réparations entretien",
    "مصاريف": "frais charge", "اخراج": "expulser résolution",
    "اخلاء": "expulser résolution", "فسخ": "résolution résilier",
    "اجره": "prix loyer payer", "معلوم": "prix loyer",
    "تجديد": "renouvellement tacite reconduction", "هلاك": "destruction perte",
    "عيب": "défaut vice", "حريق": "incendie", "وفاه": "décès",
    "بيع": "aliénation acquéreur vente", "مده": "terme durée",
    "اعلام": "congé", "اشعار": "congé",
}
GLOSSARY = {norm_ar(k): v for k, v in GLOSSARY.items()}
ARABIC_REGEX = re.compile(r"[\u0600-\u06FF]")

def expand_ar(q):
    n = norm_ar(q)
    return " ".join(v for k, v in GLOSSARY.items() if k in n)

# ---------- Direct article lookup ----------
ART_FR = re.compile(r"\bart(?:icle|\.)?\s*(\d+)(?:[\s-]*(bis|ter|quater))?", re.I)
ART_AR = re.compile(r"الفصل\s*(\d+)(\s*مكرر)?")

def lookup(q):
    m = ART_FR.search(q)
    if m:
        n, suf = int(m.group(1)), (m.group(2) or "").lower()
    else:
        m = ART_AR.search(q)
        if not m:
            return None
        n, suf = int(m.group(1)), ("bis" if m.group(2) else "")
    aid = f"COC-{n}" + (f"-{suf}" if suf else "")
    if aid in by_id:
        return [by_id[aid]]
    if n in REPEALED:
        return [{"id": f"COC-{n}", "text": "Article abrogé.", "repealed": True}]
    return None

# ---------- Hybrid search ----------
def search(q, k=5, domain=None):
    hit = lookup(q)
    if hit:
        return hit

    is_ar = bool(ARABIC_REGEX.search(q))
    fr_terms = expand_ar(q) if is_ar else ""
    dense_q = (q + " " + fr_terms).strip()      # keep the original Arabic for bge-m3
    bm25_q = fr_terms if is_ar else q           # BM25 only understands the French text

    where = {"domain": domain} if domain else None
    qe = model.encode([dense_q], normalize_embeddings=True).tolist()
    dense = col.query(query_embeddings=qe, n_results=20, where=where)["ids"][0]

    sparse = []
    if bm25_q.strip():
        scores = bm25.get_scores(tok(bm25_q))
        order = [i for i in sorted(range(len(data)), key=lambda i: -scores[i])
                 if scores[i] > 0 and (not domain or data[i]["domain"] == domain)][:20]
        sparse = [data[i]["id"] for i in order]

    fused = {}
    for ranking in (dense, sparse):             # reciprocal rank fusion
        for rank, i in enumerate(ranking):
            fused[i] = fused.get(i, 0) + 1 / (60 + rank)
    return [by_id[i] for i in sorted(fused, key=fused.get, reverse=True)[:k]]

if __name__ == "__main__":
    tests = [
        "Le locataire peut-il sous-louer l'appartement ?",
        "هل يحق للمكتري أن يكري العقار من الباطن؟",
        "ما هي التزامات المكري تجاه المكتري؟",
        "article 727", "art. 93 bis", "الفصل 727", "article 900",
        "quelle est la capitale de la France ?",
    ]
    for q in tests:
        print("\n>>", q)
        for r in search(q, k=5):
            print("  ", r["id"], "|", r["text"][:90])