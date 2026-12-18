import json, os, re, sys, time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from search import search

load_dotenv()

# Tried in order. If a name is rejected, list the models your key can use (see earlier command).
REWRITE_MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]
ANSWER_MODELS = ["gemini-3.5-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]

client = genai.Client()                   # reads GEMINI_API_KEY from the environment

DISCLAIMER = {
    "fr": "Ces informations sont d'ordre général et ne constituent pas un avis juridique. "
          "Pour votre situation, consultez un avocat.",
    "ar": "هذه المعلومات ذات طابع عام ولا تعتبر استشارة قانونية. "
          "لوضعيتك الخاصة، استشر محاميا.",
}
REFUSAL = {
    "fr": "Je n'ai pas trouvé dans le Code des Obligations et des Contrats d'article qui "
          "permette de répondre à cette question.",
    "ar": "لم أجد في مجلة الالتزامات والعقود فصلا يسمح بالإجابة عن هذا السؤال.",
}
UNAVAILABLE = {
    "fr": "Le service est momentanément indisponible. Veuillez réessayer dans quelques instants.",
    "ar": "الخدمة غير متاحة مؤقتا. يرجى المحاولة مرة أخرى بعد قليل.",
}

# ---------- LLM call with model fallback ----------
class LLMUnavailable(Exception):
    pass

def llm(models, system, user, max_tokens):
    last = None
    for model in models:
        for attempt in range(2):
            try:
                r = client.models.generate_content(
                    model=model,
                    contents=user,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        temperature=0,
                        max_output_tokens=max_tokens * 3,   # headroom: Gemini counts thinking tokens
                        response_mime_type="application/json",
                    ),
                )
                return r.text or ""
            except Exception as e:
                last = e
                msg = str(e)
                if "503" in msg or "UNAVAILABLE" in msg:
                    time.sleep(3 * (attempt + 1))           # busy: retry once, then next model
                    continue
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "404" in msg:
                    break                                    # quota or unknown model: next model now
                raise
        print(f"   [{model} unavailable, trying next]")
    raise LLMUnavailable(str(last)[:150])

def parse_json(text):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    return json.loads(text)

# ---------- 1. Query rewrite (3 angles) ----------
REWRITE_SYSTEM = """You prepare search queries for the Tunisian Code des Obligations et des Contrats (COC), written in French legal language.
Vocabulary the COC uses for leases: louage de choses, bailleur, preneur, résolution de la location (the landlord ending the lease for cause), le preneur ne paie pas le prix échu, emploie la chose à un autre usage, néglige la chose, congé, expiration du terme, tacite reconduction, aliénation de la chose louée, éviction, vice de la chose louée, réparations locatives, cession du bail, sous-location, restitution de la chose.
Given a user question in French, Arabic, Tunisian dialect or English, return ONLY a JSON object:
{"lang": "fr" or "ar" or "other", "domain": "rental" or "other", "queries": ["<query 1>", "<query 2>", "<query 3>"]}
- queries: 3 short French queries from different legal angles (general rule, grounds or exceptions, consequences), using the COC's own terms.
- domain: "rental" only if the question is about renting a home or a thing (landlord and tenant). Otherwise "other".
- lang: the language of the question (dialect Arabic counts as "ar"). No explanation."""

def rewrite(q):
    try:
        d = parse_json(llm(REWRITE_MODELS, REWRITE_SYSTEM, q, 300))
        qs = [x for x in d.get("queries", []) if isinstance(x, str)][:3] or [q]
        return d.get("lang", "fr"), qs, d.get("domain", "other")
    except Exception as e:                       # never block the pipeline on the rewrite
        print("   [rewrite failed:", str(e)[:120], "]")
        return ("ar" if re.search(r"[\u0600-\u06FF]", q) else "fr"), [q], "other"
# ---------- 2. Retrieval (original question + rewrites, merged) ----------
def retrieve(q, queries, k=8, domain=None):
    scores, by_id = {}, {}
    for query in dict.fromkeys([q] + queries):   # unique, order kept
        for rank, a in enumerate(search(query, k=8, domain=domain)):
            by_id[a["id"]] = a
            scores[a["id"]] = scores.get(a["id"], 0) + 1 / (60 + rank)
    return [by_id[i] for i in sorted(scores, key=scores.get, reverse=True)[:k]]

# ---------- 3. Grounded answer ----------
ANSWER_SYSTEM = """You are a legal information assistant for Tunisian citizens. You answer ONLY from the articles of the Code des Obligations et des Contrats (COC) provided between <articles> tags.

Rules:
1. Use only the provided articles. Never use outside knowledge, other laws or case law.
2. Cite every statement with the article id in square brackets, for example [COC-772]. Cite only ids that appear in the provided articles.
3. If the articles do not contain what is needed to answer, set "answerable" to false. Do not guess and do not answer partially from general knowledge.
4. Answer in the language given by "lang": "fr" for French, "ar" for Arabic (Modern Standard Arabic, simple wording). Keep the answer short and clear, in plain language a non-lawyer can follow.
5. Include the conditions and exceptions that the articles state. Do not start with a flat yes or no when the answer depends on conditions.
6. If the articles only cover a specific case related to the question, say explicitly which case they cover and that no more general rule was found in the articles provided. Do not describe situations that the question did not mention.
7. Do not give legal advice or tell the user what to do in their case. Explain what the articles say.

Return ONLY a JSON object:
{"answerable": true or false, "answer": "<text with [COC-xxx] citations>", "citations": ["COC-xxx", ...]}"""

def format_articles(arts):
    return "\n".join(f'<article id="{a["id"]}">{a["text"]}</article>' for a in arts)

def answer(q, domain=None, verbose=True):
    lang, rqs, dom = rewrite(q)
    lang = lang if lang in ("fr", "ar") else "fr"
    domain = domain or ("rental" if dom == "rental" else None)
    arts = retrieve(q, rqs, domain=domain)
    if verbose:
        print(f"   [lang={lang}] [domain={domain}] [rewrites] {rqs}")
        print("   [retrieved]", ", ".join(a["id"] for a in arts))

    # a repealed article needs no LLM
    if len(arts) == 1 and arts[0].get("repealed"):
        num = arts[0]["id"].replace("COC-", "")
        return {"answer": f"L'article {num} est abrogé." if lang == "fr" else "هذا الفصل ملغى.",
                "citations": [arts[0]["id"]], "sources": arts, "refused": False}

    user = f"lang: {lang}\nquestion: {q}\n\n<articles>\n{format_articles(arts)}\n</articles>"
    try:
        raw = llm(ANSWER_MODELS, ANSWER_SYSTEM, user, 1000)
    except LLMUnavailable as e:                  # a service failure is NOT a legal refusal
        return {"answer": UNAVAILABLE[lang], "citations": [], "sources": arts,
                "refused": False, "error": str(e)}

    try:
        d = parse_json(raw)
    except Exception:
        return {"answer": REFUSAL[lang], "citations": [], "sources": arts,
                "refused": True, "note": "unparseable model output"}

    retrieved = {a["id"] for a in arts}
    cited = set(re.findall(r"COC-\d+(?:-[a-z]+)?", d.get("answer", ""))) | set(d.get("citations", []))
    invented = cited - retrieved

    if not d.get("answerable") or not cited or invented:
        note = f"invented citations: {sorted(invented)}" if invented else "no supported answer"
        return {"answer": REFUSAL[lang], "citations": [], "sources": arts,
                "refused": True, "note": note}

    return {"answer": d["answer"], "citations": sorted(cited), "sources": arts, "refused": False}

def show(q, **kw):
    print("\n" + "=" * 70 + f"\nQ: {q}")
    res = answer(q, **kw)
    lang = "ar" if re.search(r"[\u0600-\u06FF]", q) else "fr"
    print("\n" + res["answer"])
    if res.get("error"):
        print(f"   [SERVICE ERROR, not a legal refusal: {res['error']}]")
        return
    if res.get("refused"):
        print(f"   [refused: {res.get('note')}]")
    else:
        print(f"\nSources: {', '.join(res['citations'])}")
    print("\n" + DISCLAIMER[lang])

if __name__ == "__main__":
    if len(sys.argv) > 1:
        show(" ".join(sys.argv[1:]))
    else:
        for q in [
            "Le locataire peut-il sous-louer l'appartement ?",
            "Mon propriétaire a vendu l'immeuble, est-ce que je dois partir ?",
            "Le propriétaire peut-il me mettre dehors ?",
            "Le locataire peut-il quitter le logement avant la fin du bail ?",
            "هل يحق للمكتري أن يكري العقار من الباطن؟",
            "article 900",
            "quelle est la capitale de la France ?",
        ]:
            show(q)
            time.sleep(6)                        # stay under the free per-minute limit