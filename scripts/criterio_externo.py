"""Criterio externo a la interfaz para el caso de estudio y el estudio de utilidad (apartado 3.3.8).

Recalcula, a partir de una exportación JSON de PromptLab y sin reutilizar su código, el
cumplimiento del esquema y la exactitud por campo de cada alternativa de una ejecución, y
elige la mejor alternativa entre las que cumplen el requisito mínimo de esquema.

Es una implementación independiente en Python de las reglas del apartado 3.3.7: si coincide
con lo que muestra la aplicación, ambas implementaciones se verifican mutuamente.

Uso:
    python3 scripts/criterio_externo.py exportacion.json [--run ID] [--min-esquema 0.95]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from statistics import mean

TOLERANCIA = 0.01
MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}


def leer_json(texto: str):
    """Devuelve el objeto de la salida o None. Acepta un único bloque ```json."""
    for candidato in (texto.strip(), _bloque(texto)):
        if candidato is None:
            continue
        try:
            v = json.loads(candidato)
        except (ValueError, TypeError):
            continue
        if isinstance(v, dict):
            return v
    return None


def _bloque(texto: str):
    m = re.fullmatch(r"\s*```(?:json)?\s*\n(.*?)\n?```\s*", texto, re.S | re.I)
    return m.group(1).strip() if m else None


def ausente(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def fecha_iso(v):
    if not isinstance(v, str):
        return None
    s = v.strip().lower()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
    else:
        m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", s)
        if m:
            d, mo, y = int(m[1]), int(m[2]), int(m[3])
        else:
            m = re.fullmatch(r"(\d{1,2}) de ([a-záéíóú]+) de (\d{4})", s)
            if not m or m[2] not in MESES:
                return None
            d, mo, y = int(m[1]), MESES[m[2]], int(m[3])
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    return f"{y:04d}-{mo:02d}-{d:02d}"


def importe(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str) and re.fullmatch(r"-?\d+(?:[.,]\d+)?", v.strip()):
        return float(v.strip().replace(",", "."))
    return None


def texto(v):
    if not isinstance(v, str):
        return None
    return " ".join(v.split()).lower()


def campo_correcto(tipo: str, esperado, obtenido) -> bool:
    if esperado is None:
        return ausente(obtenido)
    if ausente(obtenido):
        return False
    if tipo == "amount":
        a, e = importe(obtenido), importe(esperado)
        return a is not None and e is not None and abs(a - e) <= TOLERANCIA + 1e-9
    if tipo == "integer":
        if isinstance(obtenido, str) and re.fullmatch(r"-?\d+", obtenido.strip()):
            obtenido = int(obtenido.strip())
        return isinstance(obtenido, int) and not isinstance(obtenido, bool) and obtenido == esperado
    if tipo == "date":
        a = fecha_iso(obtenido)
        return a is not None and a == fecha_iso(esperado)
    if tipo == "id":
        return str(obtenido).strip() == str(esperado).strip()
    return texto(obtenido) == texto(esperado)


def cumple_esquema(valor, campos) -> bool:
    if valor is None or set(valor) != {c["key"] for c in campos}:
        return False
    for c in campos:
        v = valor[c["key"]]
        if v is None:
            continue
        if c["type"] == "amount" and not (isinstance(v, (int, float)) and not isinstance(v, bool)):
            return False
        if c["type"] == "integer" and not (isinstance(v, int) and not isinstance(v, bool)):
            return False
        if c["type"] in ("text", "id", "date") and not isinstance(v, str):
            return False
    return True


def evaluar(run: dict, ejecuciones: list, casos: dict, campos: list, min_esquema: float):
    """Devuelve una lista de resultados por alternativa y la mejor alternativa (o None)."""
    resultados = []
    for alt in run["alternatives"]:
        propias = [e for e in ejecuciones if e["alternativeId"] == alt["id"] and e["status"] != "cancelada"]
        por_caso: dict[str, list[float]] = {}
        esquema = 0
        for e in propias:
            caso = casos[e["caseId"]]
            valor = leer_json(e["output"]) if e["status"] == "ok" else None
            if valor is not None and cumple_esquema(valor, campos):
                esquema += 1
            if valor is None:
                acierto = 0.0
            else:
                acierto = sum(campo_correcto(c["type"], caso["expected"].get(c["key"]), valor.get(c["key"])) for c in campos) / len(campos)
            por_caso.setdefault(e["caseId"], []).append(acierto)
        exactitud = mean(mean(v) for v in por_caso.values()) if por_caso else 0.0
        tasa_esquema = esquema / len(propias) if propias else 0.0
        resultados.append({
            "alternativa": alt["label"], "id": alt["id"], "llamadas": len(propias), "casos": len(por_caso),
            "esquema": tasa_esquema, "exactitud": exactitud, "cumple": bool(propias) and tasa_esquema >= min_esquema,
        })
    candidatas = sorted((r for r in resultados if r["cumple"]), key=lambda r: -r["exactitud"])
    mejor = None
    if candidatas:
        empate = [r for r in candidatas if abs(r["exactitud"] - candidatas[0]["exactitud"]) < 1e-12]
        mejor = candidatas[0] if len(empate) == 1 else None
    return resultados, mejor


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("exportacion")
    ap.add_argument("--run", help="Identificador de la ejecución (por defecto, la más reciente no simulada)")
    ap.add_argument("--min-esquema", type=float, default=None)
    args = ap.parse_args(argv)
    data = json.load(open(args.exportacion, encoding="utf-8"))
    runs = sorted(data["runs"], key=lambda r: r["createdAt"])
    if args.run:
        run = next((r for r in runs if r["id"] == args.run), None)
    else:
        run = next((r for r in reversed(runs) if not r.get("simulated")), None) or (runs[-1] if runs else None)
    if run is None:
        sys.exit("No se encontró la ejecución.")
    if run.get("simulated"):
        print("Aviso: ejecución simulada; sus cifras no representan modelos reales.")
    proyecto = next(p for p in data["projects"] if p["id"] == run["projectId"])
    campos = run.get("fields") or proyecto["fields"]
    casos = {c["id"]: c for c in (run.get("cases") or data["cases"])}
    ejecuciones = [e for e in data["executions"] if e["runId"] == run["id"]]
    min_esquema = args.min_esquema if args.min_esquema is not None else run["requirements"]["minSchema"]
    resultados, mejor = evaluar(run, ejecuciones, casos, campos, min_esquema)
    print(f"Ejecución: {run['name']} ({run['id']})")
    for r in resultados:
        print(f"  {r['alternativa']:<32} llamadas={r['llamadas']:>3}  esquema={r['esquema']*100:6.2f} %  exactitud={r['exactitud']*100:6.2f} %  {'cumple' if r['cumple'] else 'no cumple'}")
    print("Mejor alternativa:", mejor["alternativa"] if mejor else "ninguna única (empate o ninguna cumple)")
    return resultados, mejor


if __name__ == "__main__":
    main()
