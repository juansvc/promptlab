"""Pruebas del criterio externo con un ejemplo calculado a mano.

Ejemplo: tres campos (número, fecha y total), dos casos y dos alternativas con dos repeticiones.

Caso C1 (esperado: número 001, fecha 2026-03-05, total 11.5)
  A, rep. 1: {001, "05/03/2026", 11.5}  -> 3 de 3 correctos = 1
  A, rep. 2: {001, "2026-03-05", 11.52} -> 2 de 3 (total fuera de tolerancia) = 2/3
  B, rep. 1: texto no JSON              -> 0 (y no cumple el esquema)
  B, rep. 2: {001, null, 11.5}          -> 2 de 3 (fecha omitida) = 2/3
Caso C2 (esperado: número 002, fecha null, total 20)
  A, rep. 1: {002, null, 20}            -> 3 de 3 = 1
  A, rep. 2: {002, null, "20,00"}       -> 3 de 3 = 1, pero el total como texto no cumple el esquema
  B, rep. 1: {002, "2026-01-01", 20}    -> 2 de 3 (fecha inventada) = 2/3
  B, rep. 2: {002, null, 20}            -> 3 de 3 = 1

Exactitud A = media(media(1, 2/3), media(1, 1)) = media(5/6, 1) = 11/12 ≈ 0,9167
Exactitud B = media(media(0, 2/3), media(2/3, 1)) = media(1/3, 5/6) = 7/12 ≈ 0,5833
Esquema A = 3 de 4 = 0,75; esquema B = 3 de 4 = 0,75
Con requisito mínimo de esquema 0,7 gana A; con 0,8 ninguna cumple.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from criterio_externo import campo_correcto, evaluar, fecha_iso, importe  # noqa: E402

CAMPOS = [{"key": "n", "type": "id"}, {"key": "f", "type": "date"}, {"key": "t", "type": "amount"}]
CASOS = {"C1": {"expected": {"n": "001", "f": "2026-03-05", "t": 11.5}}, "C2": {"expected": {"n": "002", "f": None, "t": 20}}}
RUN = {"alternatives": [{"id": "A", "label": "A"}, {"id": "B", "label": "B"}]}


def ej(alt, caso, salida, estado="ok"):
    return {"alternativeId": alt, "caseId": caso, "status": estado, "output": salida if isinstance(salida, str) else json.dumps(salida)}


EJECUCIONES = [
    ej("A", "C1", {"n": "001", "f": "05/03/2026", "t": 11.5}),
    ej("A", "C1", {"n": "001", "f": "2026-03-05", "t": 11.52}),
    ej("B", "C1", "no es JSON"),
    ej("B", "C1", {"n": "001", "f": None, "t": 11.5}),
    ej("A", "C2", {"n": "002", "f": None, "t": 20}),
    ej("A", "C2", {"n": "002", "f": None, "t": "20,00"}),
    ej("B", "C2", {"n": "002", "f": "2026-01-01", "t": 20}),
    ej("B", "C2", {"n": "002", "f": None, "t": 20}),
]


class CriterioExterno(unittest.TestCase):
    def test_reglas_por_campo(self):
        self.assertEqual(fecha_iso("9 de agosto de 2026"), "2026-08-09")
        self.assertTrue(campo_correcto("amount", 112, 112.01))   # igualdad con la tolerancia incluida
        self.assertFalse(campo_correcto("amount", 112, 112.02))
        self.assertIsNone(importe("1.112,00"))                     # sin separador de miles
        self.assertTrue(campo_correcto("text", None, ""))          # ausente cuando la referencia es null

    def test_ejemplo_calculado_a_mano(self):
        res, mejor = evaluar(RUN, EJECUCIONES, CASOS, CAMPOS, 0.7)
        a, b = res
        self.assertAlmostEqual(a["exactitud"], 11 / 12)
        self.assertAlmostEqual(b["exactitud"], 7 / 12)
        self.assertAlmostEqual(a["esquema"], 0.75)
        self.assertAlmostEqual(b["esquema"], 0.75)
        self.assertEqual(mejor["id"], "A")

    def test_ninguna_cumple_el_requisito(self):
        _, mejor = evaluar(RUN, EJECUCIONES, CASOS, CAMPOS, 0.8)
        self.assertIsNone(mejor)

    def test_empate_no_elige(self):
        run = {"alternatives": [{"id": "A", "label": "A"}, {"id": "A2", "label": "A2"}]}
        dup = EJECUCIONES[:2] + EJECUCIONES[4:6]
        dup += [dict(e, alternativeId="A2") for e in dup]
        _, mejor = evaluar(run, dup, CASOS, CAMPOS, 0.7)
        self.assertIsNone(mejor)


if __name__ == "__main__":
    unittest.main()
