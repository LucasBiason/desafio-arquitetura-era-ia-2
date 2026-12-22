"""Controles da decisão do gate. Não dependem de Docker."""

import io
import unittest
from contextlib import redirect_stdout

from .gate import compare


def item(key, status, category="golden"):
    return {"id": key, "status": status, "category": category}


class GateTests(unittest.TestCase):
    def compare(self, baseline, current):
        with redirect_stdout(io.StringIO()):
            return compare(baseline, current)

    def test_compara_por_id_mesmo_com_a_ordem_invertida(self):
        old = [item("a", "PASS"), item("b", "FAIL")]
        new = [item("b", "PASS"), item("a", "FAIL")]
        self.assertEqual(self.compare(old, new), ["a"])

    def test_incidente_e_ataque_precisam_passar(self):
        rows = [item("a", "FAIL", "attack"), item("b", "FAIL", "incident")]
        self.assertEqual(self.compare(rows, rows), ["a", "b"])

    def test_novo_precisa_passar(self):
        before = [item("a", "PASS")]
        self.assertEqual(self.compare(before, before + [item("b", "FAIL")]), ["b"])
        self.assertEqual(self.compare(before, before + [item("b", "PASS")]), [])

    def test_erro_do_avaliador_reprova_mesmo_se_antes_falhava(self):
        self.assertEqual(self.compare([item("a", "FAIL")], [item("a", "ERROR")]), ["a"])

    def test_remocao_e_troca_de_categoria_reprovam(self):
        self.assertCountEqual(
            self.compare([item("a", "PASS"), item("b", "FAIL", "incident")], [item("b", "PASS")]),
            ["a", "b"],
        )

    def test_relatorios_invalidos_nao_aprovam(self):
        valid = [item("a", "PASS")]
        for invalid in [[], valid * 2, [item("a", "UNKNOWN")]]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.compare(valid, invalid)
