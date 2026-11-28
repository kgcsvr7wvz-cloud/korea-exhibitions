#!/usr/bin/env python3
"""Static checks for the exhibition app: data integrity, HTML sanity, JS balance."""
import json, re, sys, pathlib
from collections import Counter
from datetime import date

root = pathlib.Path(__file__).resolve().parent
html = (root / "index.html").read_text(encoding="utf-8")
errors, warnings = [], []

# 1. embedded JSON
m = re.search(r'<script id="exhibition-data" type="application/json">(.*?)</script>', html, re.S)
if not m:
    sys.exit("FAIL: data block not found")
raw = m.group(1)
try:
    data = json.loads(raw)
except Exception as e:
    sys.exit("FAIL: data JSON invalid: %s" % e)

snap = date.fromisoformat(data["snapshot"])
regions = {r["key"]: r["label"] for r in data["regions"]}
items = data["exhibitions"]
required = {"id","title","venue","category","region","area","start","end","fee","free","artists","summary","url","linkLabel"}
ids = Counter()

for it in items:
    ids[it["id"]] += 1
    missing = required - set(it)
    if missing:
        errors.append("%s: missing %s" % (it.get("id"), sorted(missing)))
        continue
    if it["category"] not in ("institution", "alternative"):
        errors.append("%s: bad category %s" % (it["id"], it["category"]))
    if it["region"] not in regions:
        errors.append("%s: bad region %s" % (it["id"], it["region"]))
    try:
        s, e = date.fromisoformat(it["start"]), date.fromisoformat(it["end"])
    except Exception:
        errors.append("%s: bad date" % it["id"]); continue
    if e < s:
        errors.append("%s: end before start" % it["id"])
    if not (s <= snap <= e):
        warnings.append("%s: not running on snapshot (%s~%s)" % (it["id"], it["start"], it["end"]))
    if not it["url"].startswith("https://") and not it["url"].startswith("http://"):
        errors.append("%s: bad url" % it["id"])
    if len(it["title"]) > 120:
        warnings.append("%s: long title" % it["id"])

for k, v in ids.items():
    if v > 1:
        errors.append("duplicate id: %s" % k)

# 2. HTML sanity: tag balance for a few core tags
for tag in ("div", "ul", "li", "p", "h1", "h2", "header", "footer", "main", "details", "summary", "button", "span"):
    o = len(re.findall(r"<%s[\s>]" % tag, html))
    c = len(re.findall(r"</%s>" % tag, html))
    if o != c:
        errors.append("tag imbalance <%s>: %d open / %d close" % (tag, o, c))

# stray self-closed or mismatched svg path
if re.search(r"</circle></path>", html):
    errors.append("svg path markup broken")

# 3. JS balance check (skips strings, template literals, comments)
js = re.search(r"<script>\n\(function \(\) \{(.*)</script>", html, re.S)
if not js:
    errors.append("main script not found")
else:
    src = js.group(0)[:-len("</script>")]
    i, n = 0, len(src)
    depth = {"(": 0, "{": 0, "[": 0}
    pairs = {")": "(", "}": "{", "]": "["}
    while i < n:
        ch = src[i]
        if ch in "\"'`":
            q = ch; i += 1
            while i < n and src[i] != q:
                i += 2 if src[i] == "\\" else 1
        elif src.startswith("//", i):
            while i < n and src[i] != "\n": i += 1
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j == -1 else j + 1
        elif ch in depth:
            depth[ch] += 1
        elif ch in pairs:
            depth[pairs[ch]] -= 1
        i += 1
    for k, v in depth.items():
        if v != 0:
            errors.append("JS unbalanced %r: %d" % (k, v))

# 4. summary report
by_cat = Counter(it["category"] for it in items)
by_region_cat = Counter((it["region"], it["category"]) for it in items)
print("snapshot:", data["snapshot"], "| items:", len(items))
print("by category:", dict(by_cat))
print("by region (institution/alternative):")
for r in regions:
    print("  %-9s %2d / %2d" % (regions[r], by_region_cat[(r, "institution")], by_region_cat[(r, "alternative")]))
print("free:", sum(1 for it in items if it["free"] is True),
      "| paid:", sum(1 for it in items if it["free"] is False),
      "| unknown:", sum(1 for it in items if it["free"] is None))
print("link labels:", dict(Counter(it["linkLabel"] for it in items)))
print()
if warnings:
    print("WARNINGS")
    for w in warnings: print("  -", w)
if errors:
    print("ERRORS")
    for e in errors: print("  -", e)
    sys.exit(1)
print("OK: no errors")
