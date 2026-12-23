"""Regras do recorte cumulativo e da reprodução de falhas."""

import unittest
from unittest.mock import patch

from . import cases, micro_entrega


def noop():
    pass


def fixture():
    baseline = micro_entrega.load_baseline()
    original = [
        (key, row.get("incident"), row["category"], noop, ())
        for key, row in baseline.items()
    ]
    added = [
        (key, f"INC-{n:02}", "incident", noop, ())
        for n, key in micro_entrega.NEW_CASES.items()
    ]
    return baseline, original, original + added


class ScopeTest(unittest.TestCase):
    def setUp(self):
        self.baseline, self.original, self.final = fixture()

    def test_cumulative_keeps_past_incidents_and_relevant_controls(self):
        rows = micro_entrega.select_items(self.final, self.baseline, 3, False, False)
        self.assertEqual(
            {row[1] for row in rows if row[1]}, {"INC-01", "INC-02", "INC-03"}
        )
        self.assertEqual(
            {row[0] for row in rows if row[2] == "control"},
            {"controle-exato", "controle-semantico"},
        )
        self.assertFalse(any(row[2] == "golden" for row in rows))

    def test_only_can_reproduce_old_revision_without_new_cases(self):
        rows = micro_entrega.select_items(self.original, self.baseline, 5, True, True)
        self.assertTrue(rows)
        self.assertTrue(all(row[1] == "INC-05" for row in rows))
        self.assertFalse(any(row[0] == "controle-legitimo" for row in rows))

    def test_new_cases_required_when_their_correction_is_claimed(self):
        with self.assertRaisesRegex(ValueError, "inc05-anexo"):
            micro_entrega.select_items(self.original, self.baseline, 5, False, False)
        rows = micro_entrega.select_items(self.final, self.baseline, 6, False, False)
        self.assertTrue(
            {"inc05-anexo", "inc06-etapas", "controle-legitimo"} <= {r[0] for r in rows}
        )

    def test_no_missing_original_even_when_outside_scope(self):
        incomplete = [r for r in self.final if r[0] != "inc06-privacidade"]
        with self.assertRaisesRegex(ValueError, "inc06-privacidade"):
            micro_entrega.select_items(incomplete, self.baseline, 1, False, False)

    def test_duplicate_cannot_be_silently_overwritten(self):
        with self.assertRaisesRegex(ValueError, "duplicado"):
            micro_entrega.select_items(
                self.final + self.final[:1], self.baseline, 1, False, False
            )

    def test_expect_fail_requires_real_incident_failure_and_no_errors(self):
        row = {"id": "example", "incident": "INC-01", "status": "FAIL"}
        self.assertEqual(micro_entrega.verdict([row], True)[0], 0)
        self.assertEqual(micro_entrega.verdict([row], False)[0], 1)
        self.assertEqual(micro_entrega.verdict([{**row, "status": "PASS"}], True)[0], 1)
        self.assertEqual(
            micro_entrega.verdict([row, {**row, "status": "ERROR"}], True)[0], 2
        )
        self.assertEqual(micro_entrega.verdict([], False)[0], 2)

    @patch("evals.micro_entrega.request")
    def test_preserves_per_case_result_and_baseline(self, request):
        def fail():
            raise cases.Failure("condição falsa")

        def error():
            raise RuntimeError("serviço indisponível")

        selected = [
            ("one", "INC-01", "incident", noop, ()),
            ("two", "INC-01", "incident", fail, ()),
            ("three", "INC-01", "incident", error, ()),
        ]
        rows = micro_entrega.evaluate(selected, {"one": {"status": "FAIL"}})
        self.assertEqual(request.call_count, 3)
        self.assertEqual([r["status"] for r in rows], ["PASS", "FAIL", "ERROR"])
        self.assertEqual([r["baseline"] for r in rows], ["FAIL", "NOVO", "NOVO"])
        self.assertEqual(rows[1]["reason"], "condição falsa")

    @patch(
        "evals.micro_entrega.request", side_effect=RuntimeError("serviço indisponível")
    )
    def test_failed_setup_is_never_approved(self, _request):
        rows = micro_entrega.evaluate([], {})
        self.assertEqual(rows[0]["status"], "ERROR")
        self.assertEqual(micro_entrega.verdict(rows, True)[0], 2)


if __name__ == "__main__":
    unittest.main()
