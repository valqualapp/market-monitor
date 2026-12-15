#!/usr/bin/env python3
"""Prueba de fuentes para Asia y LatAm (temporal). Imprime qué responde y la última fecha."""
import csv, io, os, sys, json
from datetime import date
sys.path.insert(0, os.path.dirname(__file__))
from update_data import _get, fetch_fred

AS = ["JP", "CN", "IN", "TW", "SG", "KR"]
LA = ["MX", "BR", "CL", "CO", "PE", "AR"]

def bis(flow, key, start="2024-01-01"):
    url = f"https://stats.bis.org/api/v1/data/{flow}/{key}/all?startPeriod={start}&detail=dataonly&format=csv"
    rows = list(csv.DictReader(io.StringIO(_get(url))))
    by = {}
    for r in rows:
        c = r.get("REF_AREA"); v = r.get("OBS_VALUE"); t = r.get("TIME_PERIOD")
        if v: by.setdefault(c, []).append((t, v))
    return {c: (len(v), sorted(v)[-1]) for c, v in by.items()}

def tryit(name, f):
    try:
        print(f"OK  {name}: {f()}")
    except Exception as e:
        print(f"ERR {name}: {str(e)[:200]}")

tryit("BIS CBPOL diario", lambda: bis("WS_CBPOL", "D." + "+".join(AS + LA)))
tryit("BIS CPI 771 (interanual)", lambda: bis("WS_LONG_CPI", "M." + "+".join(AS + LA) + ".771", "2025-01-01"))
for t in ["ewj.us", "mchi.us", "inda.us", "ewt.us", "ews.us", "eww.us", "ewz.us", "ech.us", "gxg.us", "epu.us", "argt.us"]:
    def st(t=t):
        txt = _get(f"https://stooq.com/q/d/l/?s={t}&i=d")
        lines = txt.strip().splitlines()
        return f"{len(lines)} filas, cabecera {lines[0][:40]}, última {lines[-1][:60]}"
    tryit("Stooq " + t, st)
fred = ["IRLTLT01JPM156N", "INDIRLTLT01STM", "IRLTLT01KRM156N", "IRLTLT01MXM156N", "IRLTLT01CLM156N", "IRLTLT01COM156N",
        "LRHUTTTTJPM156S", "LRHUTTTTKRM156S", "LRHUTTTTMXM156S", "LRHUTTTTCLM156S", "LRHUTTTTCOM156S", "LRHUTTTTBRM156S",
        "DEXCHUS", "DEXJPUS", "DEXINUS", "DEXTAUS", "DEXSIUS", "DEXMXUS", "DEXBZUS"]
for s in fred:
    tryit("FRED " + s, lambda s=s: (lambda r: f"{len(r)} obs, última {r[-1]}")(fetch_fred(s, date(2024, 1, 1))))
tryit("MoF Japón JGB", lambda: _get("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv").strip().splitlines()[-1][:120])
