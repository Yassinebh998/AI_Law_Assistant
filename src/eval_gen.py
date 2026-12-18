import json, time
from pathlib import Path
from generate import answer

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "data" / "gold" / "rental.jsonl"
rows = {}
for l in F.read_text(encoding="utf-8").splitlines():
    if l.strip():
        r = json.loads(l); rows[r["id"]] = r
rows = list(rows.values())

pos = [r for r in rows if r["gold"] and r.get("answerable") is not False]
neg = [r for r in rows if r.get("answerable") is False]

out, s = [], dict(cites_gold=0, wrong_cite=0, wrongly_refused=0, errors=0,
                  correct_refusal=0, hallucinated=0)

for r in pos:
    res = answer(r["q"], verbose=False)
    if res.get("error"):
        s["errors"] += 1; status = "SERVICE ERROR"
    elif res["refused"]:
        s["wrongly_refused"] += 1; status = "WRONGLY REFUSED"
    elif set(res["citations"]) & set(r["gold"]):
        s["cites_gold"] += 1; status = "ok (cites a gold article)"
    else:
        s["wrong_cite"] += 1; status = "ANSWERED WITHOUT A GOLD ARTICLE"
    print(f"{r['id']}: {status} | cited {res['citations']} | gold {r['gold']}", flush=True)
    out.append({"id": r["id"], "q": r["q"], "status": status, "answer": res["answer"],
                "citations": res["citations"], "gold": r["gold"]})
    time.sleep(6)

for r in neg:
    res = answer(r["q"], verbose=False)
    if res.get("error"):
        s["errors"] += 1; status = "SERVICE ERROR"
    elif res["refused"]:
        s["correct_refusal"] += 1; status = "ok (refused)"
    else:
        s["hallucinated"] += 1; status = "ANSWERED AN OUT-OF-SCOPE QUESTION"
    print(f"{r['id']}: {status}", flush=True)
    out.append({"id": r["id"], "q": r["q"], "status": status, "answer": res["answer"]})
    time.sleep(6)

(ROOT / "data" / "gold" / "gen_results.jsonl").write_text(
    "\n".join(json.dumps(o, ensure_ascii=False) for o in out), encoding="utf-8")

print("\n===== GENERATION RESULTS =====")
print(f"answerable questions: {len(pos)} | out-of-scope questions: {len(neg)}")
for k, v in s.items():
    print(f"  {k}: {v}")