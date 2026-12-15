#!/usr/bin/env python3
"""
ValQual Market Monitor · Asia y LatAm (versión ligera) - actualización semanal.

Una tabla por región con, para cada país: tipo oficial del banco central,
inflación interanual frente a su objetivo, tipo real (tipo oficial menos
inflación) y moneda frente al dólar. La tendencia de la bolsa se muestra en la
página con un widget de TradingView del ETF de cada país (no hay datos diarios
gratuitos de los índices).

Fuente única: Banco de Pagos Internacionales (BIS, stats.bis.org, sin clave).
  - WS_CBPOL: tipos oficiales (diario)
  - WS_LONG_CPI: inflación interanual (mensual, unidad 771)
  - WS_XRU: tipo de cambio frente al dólar (diario)
Los datos del BIS pueden reproducirse citando la fuente nacional (ver footer).

Huecos conocidos (dic 2026): Taiwán no está en ninguna de las tres series de
tipos e inflación del BIS; Singapur no tiene tipo oficial (el MAS gestiona el
tipo de cambio, S$NEER); Argentina no tiene tipo oficial desde el 10 jul 2025.

Uso:
    python scripts/update_regions.py          # datos reales, escribe asia.json y latam.json
    python scripts/update_regions.py --demo   # datos sintéticos para probar el diseño
"""
from __future__ import annotations

import csv
import io
import json
import math
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from update_data import _get, value_on_or_before, r, fmt_es  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BIS = "https://stats.bis.org/api/v1/data/"

# Objetivo de inflación: (centro, banda_baja, banda_alta, texto). None = sin objetivo formal → regla general del monitor.
REGIONS = {
    "asia": {
        "out": "asia.json",
        "countries": [
            {"code": "JP", "name": "Japón", "cb": "Banco de Japón", "ccy": "JPY", "ccy_name": "el yen",
             "target": (2, 1, 3, "objetivo del 2 %"), "etf": "AMEX:EWJ", "etf_name": "iShares MSCI Japan",
             "src": "Banco de Japón; Ministerio del Interior y Comunicaciones (IPC)"},
            {"code": "CN", "name": "China", "cb": "Banco Popular de China", "ccy": "CNY", "ccy_name": "el yuan",
             "target": (2, 1, 3, "objetivo del Gobierno en torno al 2 %"), "etf": "NASDAQ:MCHI", "etf_name": "iShares MSCI China",
             "src": "Banco Popular de China; Oficina Nacional de Estadística (IPC)"},
            {"code": "IN", "name": "India", "cb": "Banco de la Reserva de India", "ccy": "INR", "ccy_name": "la rupia",
             "target": (4, 2, 6, "objetivo del 4 % ± 2 pp"), "etf": "BATS:INDA", "etf_name": "iShares MSCI India",
             "src": "Banco de la Reserva de India; Ministerio de Estadística (IPC)"},
            {"code": "TW", "name": "Taiwán", "cb": "Banco Central de Taiwán", "ccy": "TWD", "ccy_name": "el dólar taiwanés",
             "target": None, "etf": "AMEX:EWT", "etf_name": "iShares MSCI Taiwan",
             "note": "Sin fuente pública automática de tipo oficial e inflación: solo se siguen la bolsa y la moneda.",
             "src": "Banco Central de Taiwán (tipo de cambio)"},
            {"code": "SG", "name": "Singapur", "cb": "Autoridad Monetaria de Singapur (MAS)", "ccy": "SGD", "ccy_name": "el dólar de Singapur",
             "target": None, "etf": "AMEX:EWS", "etf_name": "iShares MSCI Singapore",
             "note": "No tiene tipo oficial: el MAS hace su política monetaria con el tipo de cambio del dólar de Singapur frente a una cesta de monedas (S$NEER).",
             "src": "Autoridad Monetaria de Singapur; Departamento de Estadística (IPC)"},
        ],
    },
    "latam": {
        "out": "latam.json",
        "countries": [
            {"code": "MX", "name": "México", "cb": "Banco de México", "ccy": "MXN", "ccy_name": "el peso mexicano",
             "target": (3, 2, 4, "objetivo del 3 % ± 1 pp"), "etf": "AMEX:EWW", "etf_name": "iShares MSCI Mexico",
             "src": "Banco de México; INEGI (IPC)"},
            {"code": "BR", "name": "Brasil", "cb": "Banco Central do Brasil", "ccy": "BRL", "ccy_name": "el real",
             "target": (3, 1.5, 4.5, "objetivo del 3 % ± 1,5 pp"), "etf": "AMEX:EWZ", "etf_name": "iShares MSCI Brazil",
             "src": "Banco Central do Brasil; IBGE (IPCA)"},
            {"code": "CL", "name": "Chile", "cb": "Banco Central de Chile", "ccy": "CLP", "ccy_name": "el peso chileno",
             "target": (3, 2, 4, "objetivo del 3 % ± 1 pp"), "etf": "BATS:ECH", "etf_name": "iShares MSCI Chile",
             "src": "Banco Central de Chile; INE (IPC)"},
            {"code": "CO", "name": "Colombia", "cb": "Banco de la República", "ccy": "COP", "ccy_name": "el peso colombiano",
             "target": (3, 2, 4, "objetivo del 3 % ± 1 pp"), "etf": "AMEX:GXG", "etf_name": "Global X MSCI Colombia",
             "src": "Banco de la República; DANE (IPC)"},
            {"code": "PE", "name": "Perú", "cb": "Banco Central de Reserva del Perú", "ccy": "PEN", "ccy_name": "el sol",
             "target": (2, 1, 3, "objetivo del 2 % ± 1 pp"), "etf": "AMEX:EPU", "etf_name": "iShares MSCI Peru and Global Exposure",
             "src": "Banco Central de Reserva del Perú; INEI (IPC)"},
            {"code": "AR", "name": "Argentina", "cb": "Banco Central de la República Argentina", "ccy": "ARS", "ccy_name": "el peso argentino",
             "target": None, "etf": "AMEX:ARGT", "etf_name": "Global X MSCI Argentina",
             "note": "Sin tipo oficial de referencia desde julio de 2025 (el BCRA dejó de fijarlo).",
             "src": "BCRA; INDEC (IPC)"},
        ],
    },
}


def _bis(flow: str, key: str, start: date) -> dict[str, list[tuple[date, float]]]:
    url = f"{BIS}{flow}/{key}/all?startPeriod={start.isoformat()}&detail=dataonly&format=csv"
    out: dict[str, list[tuple[date, float]]] = {}
    for rec in csv.DictReader(io.StringIO(_get(url))):
        v, t, c = (rec.get("OBS_VALUE") or "").strip(), (rec.get("TIME_PERIOD") or "").strip(), rec.get("REF_AREA")
        if not v or not t or not c:
            continue
        try:
            x = float(v)
        except ValueError:
            continue
        if math.isnan(x):
            continue
        d = date(int(t[:4]), int(t[5:7]), 1) if len(t) == 7 else date.fromisoformat(t[:10])
        out.setdefault(c, []).append((d, x))
    for c in out:
        out[c].sort()
    return out


def fetch(codes: list[str], today: date):
    s = "+".join(codes)
    pol = _bis("WS_CBPOL", f"D.{s}", today - timedelta(days=500))
    cpi = _bis("WS_LONG_CPI", f"M.{s}.771", today - timedelta(days=800))
    fx = _bis("WS_XRU", f"D.{s}..A", today - timedelta(days=420))
    return pol, cpi, fx


def demo(codes, today):
    pol, cpi, fx = {}, {}, {}
    for c in codes:
        rnd = random.Random(c)
        if c not in ("TW", "SG", "AR"):
            base = rnd.choice([0.5, 3, 5.5, 6.25, 13.75])
            pol[c] = [(today - timedelta(days=200), base + 0.25), (today - timedelta(days=60), base)]
        if c != "TW":
            cpi[c] = [(date(today.year - 1 + (m > 0), (today.month - 13 + m) % 12 + 1, 1), round(rnd.uniform(0, 6), 2)) for m in range(13)]
        v = rnd.uniform(1, 1000)
        fx[c] = [(today - timedelta(days=i), v * (1 + rnd.gauss(0, 0.03) * (i / 365))) for i in range(400, 0, -1)]
    return pol, cpi, fx


def infl_eval(x: float, target):
    """Semáforo de inflación. Con objetivo: dentro de la banda verde, hasta 1,5 pp fuera ámbar, más rojo.
    Sin objetivo formal: regla general del monitor (0-2,5 verde; <0 o hasta 4 ámbar; >4 rojo)."""
    if target:
        _, lo, hi, _txt = target
        dist = (lo - x) if x < lo else (x - hi) if x > hi else 0
        tone = "good" if dist == 0 else ("warn" if dist <= 1.5 else "bad")
        label = "en el objetivo" if dist == 0 else ("por debajo del objetivo" if x < lo else "por encima del objetivo")
    else:
        tone = "good" if 0 <= x <= 2.5 else ("warn" if (x < 0 or x <= 4) else "bad")
        label = "moderada" if tone == "good" else ("deflación" if x < 0 else "elevada" if tone == "bad" else "a vigilar")
    return tone, label


def country_block(c: dict, pol, cpi, fx) -> dict:
    code = c["code"]
    out = {k: c[k] for k in ("code", "name", "cb", "ccy", "ccy_name", "etf", "etf_name", "src")}
    out["note"] = c.get("note")
    out["target_text"] = c["target"][3] if c["target"] else "sin objetivo numérico formal"

    p = pol.get(code)
    if p and (date.today() - p[-1][0]).days < 400 and code != "AR":
        ld, lv = p[-1]
        p3 = value_on_or_before(p, ld - timedelta(days=91))
        out["policy"] = {"last": r(lv, 2), "date": ld.isoformat(), "change_3m": r(lv - p3[1], 2) if p3 else None}
    else:
        out["policy"] = None

    q = cpi.get(code)
    if q:
        ld, lv = q[-1]
        prev = q[-2] if len(q) > 1 else None
        tone, label = infl_eval(lv, c["target"])
        out["cpi"] = {"last": r(lv, 1), "date": ld.isoformat(), "prev": r(prev[1], 1) if prev else None,
                      "tone": tone, "label": label}
    else:
        out["cpi"] = None

    if out["policy"] and out["cpi"]:
        real = out["policy"]["last"] - out["cpi"]["last"]
        stance = "restrictivo" if real > 1 else ("expansivo" if real < -1 else "cercano a neutral")
        out["real"] = {"last": r(real, 1), "label": stance}
    else:
        out["real"] = None

    f = fx.get(code)
    if f:
        ld, lv = f[-1]
        f3 = value_on_or_before(f, ld - timedelta(days=91))
        f12 = value_on_or_before(f, ld - timedelta(days=365))
        # Apreciación de la moneda local frente al USD (el BIS da unidades de moneda local por dólar)
        a3 = r((f3[1] / lv - 1) * 100, 1) if f3 else None
        a12 = r((f12[1] / lv - 1) * 100, 1) if f12 else None
        tone = "warn" if (a12 is not None and a12 < -10) else ""
        out["fx"] = {"last": r(lv, 4 if lv < 10 else 2), "date": ld.isoformat(), "chg_3m": a3, "chg_12m": a12, "tone": tone}
    else:
        out["fx"] = None

    out["text"] = reading(out)
    return out


def reading(o: dict) -> str:
    parts = []
    if o["policy"]:
        p = o["policy"]
        ch = p["change_3m"] or 0
        if ch < 0:
            parts.append(f"El {o['cb']} ha bajado el tipo oficial {fmt_es(abs(ch), 2)} pp en tres meses, hasta el {fmt_es(p['last'], 2)} %.")
        elif ch > 0:
            parts.append(f"El {o['cb']} ha subido el tipo oficial {fmt_es(ch, 2)} pp en tres meses, hasta el {fmt_es(p['last'], 2)} %.")
        else:
            parts.append(f"El {o['cb']} mantiene el tipo oficial en el {fmt_es(p['last'], 2)} %.")
    if o["cpi"]:
        c = o["cpi"]
        parts.append(f"La inflación interanual es del {fmt_es(c['last'])} % ({o['target_text']}).")
    if o["real"]:
        parts.append(f"Descontada la inflación, el tipo real es del {fmt_es(o['real']['last'])} %: un tono {o['real']['label']}.")
    if o["fx"] and o["fx"]["chg_12m"] is not None:
        a = o["fx"]["chg_12m"]
        verb = "se ha apreciado" if a > 0 else "se ha depreciado" if a < 0 else "está estable"
        cn = o['ccy_name'][0].upper() + o['ccy_name'][1:]
        parts.append(f"{cn} {verb} un {fmt_es(abs(a))} % frente al dólar estadounidense en 12 meses." if a else
                     f"{cn} está estable frente al dólar estadounidense en 12 meses.")
    if o.get("note"):
        parts.append(o["note"])
    return " ".join(parts)


def main(demo_mode=False):
    sys.stdout.reconfigure(line_buffering=True)
    today = datetime.now(timezone.utc).date()
    failed = False
    for region, cfg in REGIONS.items():
        codes = [c["code"] for c in cfg["countries"]]
        print(f"... {region}: {', '.join(codes)}")
        try:
            pol, cpi, fx = demo(codes, today) if demo_mode else fetch(codes, today)
        except Exception as e:  # noqa: BLE001
            print(f"ERR {region}: {e}", file=sys.stderr)
            failed = True
            continue
        countries = [country_block(c, pol, cpi, fx) for c in cfg["countries"]]
        with_data = sum(1 for c in countries if c["cpi"] or c["policy"])
        if with_data < len(countries) - 2:
            print(f"ERR {region}: solo {with_data} países con datos; se conserva el archivo anterior.", file=sys.stderr)
            failed = True
            continue
        for c in countries:
            print(f"OK  {c['code']}: tipo={c['policy'] and c['policy']['last']} ipc={c['cpi'] and c['cpi']['last']} fx={c['fx'] and c['fx']['last']}")
        tones = [c["cpi"]["tone"] for c in countries if c["cpi"]]
        data = {
            "meta": {"updated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(), "demo": demo_mode, "region": region},
            "summary": {"good": tones.count("good"), "warn": tones.count("warn"), "bad": tones.count("bad")},
            "countries": countries,
        }
        out = ROOT / "data" / cfg["out"]
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(out)
        print(f"Escrito {out}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main(demo_mode="--demo" in sys.argv)
