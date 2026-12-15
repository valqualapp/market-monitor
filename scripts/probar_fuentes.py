#!/usr/bin/env python3
"""Prueba de fuentes (temporal), ronda 2."""
import csv, io, os, sys, json, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from update_data import _get, HEADERS

def tryit(name, f):
    try: print(f"OK  {name}: {f()}")
    except Exception as e: print(f"ERR {name}: {str(e)[:250]}")

def bis(flow, key, start="2025-06-01"):
    url = f"https://stats.bis.org/api/v1/data/{flow}/{key}/all?startPeriod={start}&detail=dataonly&format=csv"
    rows = list(csv.DictReader(io.StringIO(_get(url))))
    by = {}
    for r in rows:
        if r.get("OBS_VALUE"): by.setdefault((r.get("REF_AREA"), r.get("CURRENCY")), []).append((r["TIME_PERIOD"], r["OBS_VALUE"]))
    return {k: (len(v), sorted(v)[-1]) for k, v in by.items()}

tryit("BIS XRU diario", lambda: bis("WS_XRU", "D.CO+PE+CL+TW+SG+IN+CN+JP+MX+BR..A"))
tryit("BIS CBPOL mensual TW/SG", lambda: bis("WS_CBPOL", "M.TW+SG", "2024-01-01"))
tryit("BIS CPI TW (cualquier unidad)", lambda: bis("WS_LONG_CPI", "M.TW.", "2025-01-01"))
def raw(url, n=300, enc="utf-8"):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as r: return r.read().decode(enc, "replace")[:n]
tryit("DBnomics búsqueda Taiwan CPI", lambda: [ (d.get("code"), d.get("provider_code"), d.get("name")) for d in json.loads(raw("https://api.db.nomics.world/v22/search?q=taiwan%20consumer%20price%20index&limit=8", 100000))["results"]["docs"]])
tryit("DBnomics búsqueda Taiwan discount rate", lambda: [ (d.get("code"), d.get("provider_code"), d.get("name")) for d in json.loads(raw("https://api.db.nomics.world/v22/search?q=taiwan%20discount%20rate&limit=8", 100000))["results"]["docs"]])
tryit("MoF Japón JGB (shift_jis)", lambda: raw("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv", 100000, "shift_jis").strip().splitlines()[-1][:120])
tryit("CBC Taiwán tipos (portal)", lambda: raw("https://www.cbc.gov.tw/en/lp-370-2.html", 200))
tryit("DGBAS open data", lambda: raw("https://nstatdb.dgbas.gov.tw/dgbasall/webMain.aspx?sdmx/A030101015/1+2..M.&startTime=2025-M1&endTime=2026-M12", 600))
