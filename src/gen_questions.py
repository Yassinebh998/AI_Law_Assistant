import json, os, re, time
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(timeout=60000))
MODELS = ["gemini-3.5-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]

ROOT = Path(__file__).resolve().parent.parent
data = json.load(open(ROOT / "data" / "processed" / "coc_clean.json", encoding="utf-8"))
arts = [a for a in data if a["domain"] == "rental" and len(a["text"]) >= 80]
OUT = ROOT / "data" / "gold" / "synthetic.jsonl"

SYSTEM = """You write test questions for a legal assistant about Tunisian lease law (Code des Obligations et des Contrats).
For EACH article given, write ONE question that an ordinary tenant or landlord would ask and that this article alone answers.
Rules:
- Everyday words. Do NOT copy the article's distinctive legal terms (for example say 'vendu' not 'aliéné', 'mettre dehors' not 'résolution', 'locataire' or 'propriétaire' instead of 'preneur' or 'bailleur').
- The question must be answerable by this article alone, without needing other articles.
- Give the question in French ("fr") and in Modern Standard Arabic ("ar").
Return ONLY JSON: {"questions":[{"id":"COC-772","fr":"...","ar":"..."}]}"""

def call(user):
    for model in MODELS:
        try:
            r = client.models.generate_content(model=model, contents=user,
                config=types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0,
                    max_output_tokens=6000, response_mime_type="application/json"))
            return json.loads(re.sub(r"^```(?:json)?|```$", "", r.text.strip(), flags=re.M))
        except Exception as e:
            print(f"   [{model} failed: {str(e)[:80]}]")
    return None

done = set()
if OUT.exists():
    done = {json.loads(l)["gold"][0] for l in OUT.read_text(encoding="utf-8").splitlines() if l.strip()}
todo = [a for a in arts if a["id"] not in done]
print(f"{len(arts)} articles, {len(done)} done, {len(todo)} to do")

n = 0
for i in range(0, len(todo), 6):
    batch = todo[i:i + 6]
    res = call("\n".join(f'<article id="{a["id"]}">{a["text"]}</article>' for a in batch))
    if not res:
        print("Stopping (quota or service problem). Run again later."); break
    with OUT.open("a", encoding="utf-8") as f:
        for q in res.get("questions", []):
            if not str(q.get("id", "")).startswith("COC-"):
                continue
            n += 1
            f.write(json.dumps({"id": f"s{n:03d}f", "lang": "fr", "q": q["fr"], "gold": [q["id"]], "synthetic": True}, ensure_ascii=False) + "\n")
            if n % 4 == 0 and q.get("ar"):           # keep roughly a quarter in Arabic
                f.write(json.dumps({"id": f"s{n:03d}a", "lang": "ar", "q": q["ar"], "gold": [q["id"]], "synthetic": True}, ensure_ascii=False) + "\n")
    print(f"batch {i // 6 + 1} done", flush=True)
    time.sleep(8)