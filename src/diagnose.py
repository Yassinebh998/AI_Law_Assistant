import re

text = open("data/processed/coc_raw.txt", encoding="utf-8").read()
pat = re.compile(r"^[ \t]*Art(?:icle|\.)?[ \t]+(premier|\d+)(?:er)?\b", re.M | re.I)

heads = []
for m in pat.finditer(text):
    g = m.group(1).lower()
    heads.append((1 if g == "premier" else int(g), m.start(), m.end()))

present = {n for n, _, _ in heads}
missing = [n for n in range(1, 1532) if n not in present]

ranges = []
for n in missing:
    if ranges and n == ranges[-1][1] + 1:
        ranges[-1][1] = n
    else:
        ranges.append([n, n])
print("missing ranges:", [tuple(r) if r[0] != r[1] else r[0] for r in ranges])
print("lease articles 727-804 missing:", [n for n in range(727, 805) if n not in present])

print("\n=== START OF FILE ===")
print(text[:1200])

print("\n=== GAPS: text just before each jump ===")
for (n1, s1, e1), (n2, s2, e2) in zip(heads, heads[1:]):
    if n2 - n1 > 1:
        seg = text[e1:s2]
        print(f"\n--- jump {n1} -> {n2} (segment of {len(seg)} chars) ---")
        print(repr(seg[-350:]))

print("\n=== DUPLICATES ===")
for n in (1, 2, 93, 453):
    for (k, s, e) in heads:
        if k == n:
            print(f"\n--- heading {n} at {s} ---")
            print(repr(text[max(0, s - 120): s + 220]))