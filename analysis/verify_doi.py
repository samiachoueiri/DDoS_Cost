#!/usr/bin/env python3
"""Verify DOIs against Crossref and print title/authors/venue/year (used to check every citation)."""
import json, sys, urllib.request
for doi in sys.argv[1:]:
    try:
        req = urllib.request.Request(f"https://api.crossref.org/works/{doi}", headers={"User-Agent": "doi-verify/1.0"})
        m = json.load(urllib.request.urlopen(req, timeout=20))["message"]
        au = "; ".join(f"{a.get('given','')} {a.get('family','')}" for a in m.get("author", []))
        yr = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
        print(f"OK  {doi}\n    {m.get('title',[''])[0]}\n    {au}\n    {(m.get('container-title') or [''])[0]} {m.get('volume','')}({m.get('issue','')}):{m.get('page','')} {yr}")
    except Exception as e:
        print(f"ERR {doi}: {e}")
