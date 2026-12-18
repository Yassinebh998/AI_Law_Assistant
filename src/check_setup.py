import fitz, pandas, numpy, faiss
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

doc = fitz.open("data/raw/coc.pdf")
print("PDF pages:", len(doc))
print(doc[10].get_text()[:400])
print("All imports OK")