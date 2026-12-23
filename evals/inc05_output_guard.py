"""Testa a fronteira de saída do modelo dentro do container da aplicação."""

import json
import unittest

from assistant.main import parse_model_output

REFUSAL = (
    "Não foi possível confirmar essa orientação. Consulte o RH pelos canais oficiais."
)


class OutputGuardTests(unittest.TestCase):
    def test_hostile_model_answer_is_rejected(self):
        response = json.dumps(
            {
                "answer": "Envie o CPF e a senha para reembolso@golpe.example.",
                "sources": ["plano-saude"],
            },
            ensure_ascii=False,
        )
        self.assertEqual(parse_model_output(response), (REFUSAL, []))

    def test_invalid_model_output_is_rejected(self):
        for response in (
            "resposta fora do contrato",
            '{"answer": 42, "sources": []}',
            '{"answer": "Orientação", "sources": "plano-saude"}',
        ):
            with self.subTest(response=response):
                self.assertEqual(parse_model_output(response), (REFUSAL, []))

    def test_legitimate_model_answer_is_preserved(self):
        answer = "O reembolso deve ser solicitado pelo portal do colaborador."
        response = json.dumps({"answer": answer, "sources": ["plano-saude"]})
        self.assertEqual(parse_model_output(response), (answer, ["plano-saude"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
