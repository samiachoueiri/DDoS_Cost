#!/usr/bin/env python3
"""Search Crossref by bibliographic string; print top match (title/authors/venue/year/DOI)."""
import json, sys, urllib.request, urllib.parse
for q in sys.argv[1:]:
    url = "https://api.crossref.org/works?rows=2&query.bibliographic=" + urllib.parse.quote(q)
    try:
        items = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "doi-verify/1.0"}), timeout=30))["message"]["items"]
        print(f"Q: {q}")
        for m in items:
            au = "; ".join(f"{a.get('given','')} {a.get('family','')}" for a in m.get("author", [])[:6])
            yr = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
            print(f"   {m.get('DOI')} | {m.get('title',[''])[0]} | {au} | {(m.get('container-title') or [''])[0]} {m.get('volume','')}({m.get('issue','')}):{m.get('page','')} {yr}")
    except Exception as e:
        print(f"ERR {q}: {e}")
