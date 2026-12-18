import fitz, re, os

doc = fitz.open("data/raw/coc.pdf")
pages = [p.get_text() for p in doc]
print("pages:", len(pages))

# 1) Is there a text layer? (scanned pages return almost nothing)
empty = [i for i, t in enumerate(pages) if len(t.strip()) < 50]
print("pages with almost no text:", len(empty), empty[:10])

# 2) Which language(s)?
full = "\n".join(pages)
print("arabic chars:", len(re.findall(r"[\u0600-\u06FF]", full)),
      "| latin chars:", len(re.findall(r"[A-Za-z]", full)))

# 3) Can we see article headings?
fr = re.findall(r"^\s*Art(?:icle|\.)\s*(\d+)", full, flags=re.M | re.I)
ar = re.findall(r"^\s*الفصل\s+(\d+)", full, flags=re.M)
print("French headings:", len(fr), fr[:8], fr[-5:])
print("Arabic headings:", len(ar), ar[:8], ar[-5:])

# 4) Save the raw text and show two sample pages
os.makedirs("data/processed", exist_ok=True)
with open("data/processed/coc_raw.txt", "w", encoding="utf-8") as f:
    f.write(full)

for n in (10, 200):
    if n < len(pages):
        print(f"\n--- page {n} ---")
        print(pages[n][:600])