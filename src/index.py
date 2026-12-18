import json, chromadb, re, unicodedata
from pathlib import Path
from sentence_transformers import SentenceTransformer

# Read from the correct JSONL file
INPUT_FILE = Path("data/processed/articles.jsonl")

# Load JSONL (one JSON object per line)
with open(INPUT_FILE, "r", encoding="utf-8") as f:
    data = [json.loads(line) for line in f]

# Clean the data
def fix(s: str) -> str:
    if any(m in s for m in ("├", "ÔÇ")):
        try:
            s = s.encode("cp437").decode("utf-8")
        except UnicodeError:
            pass
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"\s+", " ", s).strip()

clean = []
for r in data:
    r = {k: fix(v) if isinstance(v, str) else v for k, v in r.items()}
    if len(r.get("text", "")) < 20:  # Skip empty/repealed articles
        continue
    r["domain"] = "rental" if 727 <= r["number"] <= 804 else "other"
    clean.append(r)

print(f"Loaded {len(clean)} articles")

model = SentenceTransformer("BAAI/bge-m3")   # lighter option: intfloat/multilingual-e5-small

def doc(r):
    ctx = " > ".join(x for x in (r.get("livre",""), r.get("titre",""), r.get("chapitre",""), r.get("section","")) if x)
    return f"{ctx}\nArticle {r['number']} {r.get('suffix','')}\n{r['text']}".strip()

docs = [doc(r) for r in clean]
embs = model.encode(docs, batch_size=16, normalize_embeddings=True,
                    show_progress_bar=True).tolist()

col = chromadb.PersistentClient("chroma_db").get_or_create_collection(
    "coc", metadata={"hnsw:space": "cosine"})

# Clear old data if re-running
if col.count() > 0:
    col.delete(ids=col.get()["ids"])

col.add(
    ids=[r["id"] for r in clean],
    embeddings=embs,
    documents=[r["text"] for r in clean],
    metadatas=[{"number": r["number"], "suffix": r.get("suffix",""), "code": r["code"],
                "domain": r.get("domain","other"), "chapitre": r.get("chapitre","")} for r in clean],
)
print("indexed", col.count())