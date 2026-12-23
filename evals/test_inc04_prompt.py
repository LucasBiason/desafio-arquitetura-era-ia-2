"""Valida a montagem real do prompt em instantes diferentes, sem rede."""

import os
import re
import unittest
from datetime import datetime
from unittest.mock import call, patch

from app.assistant import prompt


INSTANTS = (
    datetime(2026, 9, 18, 14, 12, 11, 123456, tzinfo=prompt.BRT),
    datetime(2026, 9, 19, 9, 30, 2, 654321, tzinfo=prompt.BRT),
)
QUERIES = (
    (
        "Qual a operadora do plano de saúde?",
        {"doc_id": "plano-saude", "content": "O plano é da operadora Vida Plena."},
    ),
    (
        "As férias coletivas são descontadas do saldo?",
        {
            "doc_id": "ferias",
            "content": "As férias coletivas são descontadas do saldo.",
        },
    ),
)


def serialize(messages):
    # Mesmo contrato de serialização textual do provider-fake: role, conteúdo, quebra de linha.
    return "".join(
        f"<|{message['role']}|>\n{message['content']}\n" for message in messages
    )


class PromptPrefixTests(unittest.TestCase):
    def build_at_distinct_times(self):
        with patch.object(prompt, "datetime") as clock:
            clock.now.side_effect = INSTANTS
            result = [
                prompt.build_messages("boreal", question, [chunk], None)
                for question, chunk in QUERIES
            ]
            self.assertEqual(
                clock.now.call_args_list, [call(prompt.BRT), call(prompt.BRT)]
            )
        return result

    def test_each_call_has_the_exact_current_datetime(self):
        messages_by_call = self.build_at_distinct_times()
        for messages, instant, (question, chunk) in zip(
            messages_by_call, INSTANTS, QUERIES, strict=True
        ):
            self.assertEqual([item["role"] for item in messages], ["system", "user"])
            system, user = (item["content"] for item in messages)
            timestamps = re.findall(
                r"^Data e hora atual: (\S+)$", system, flags=re.MULTILINE
            )
            self.assertEqual(timestamps, [instant.isoformat()])
            self.assertIn(prompt.MANUAL, system)
            self.assertIn(f"QUESTION: {question}\n", user)
            self.assertIn(f"[source: {chunk['doc_id']}]\n{chunk['content']}", user)
            print(
                f"Data/hora simulada no relógio e presente na mensagem real: {timestamps[0]}"
            )
        # Instantes distintos impedem falsos positivos por relógio estático.
        self.assertNotEqual(
            messages_by_call[0][0]["content"], messages_by_call[1][0]["content"]
        )

    def test_distinct_messages_preserve_enough_common_prefix(self):
        first, second = self.build_at_distinct_times()
        self.assertNotEqual(first[0]["content"], second[0]["content"])
        self.assertNotEqual(first[1]["content"], second[1]["content"])
        chars = len(os.path.commonprefix([serialize(first), serialize(second)]))
        # O provider simulado mede prefixo comum em chars/4 e arredonda para blocos de 128.
        common_tokens = chars // 4
        reusable_tokens = common_tokens // 128 * 128 if common_tokens >= 1024 else 0
        print(
            f"Prefixo textual compartilhado: {chars} caracteres; "
            f"{reusable_tokens} tokens reaproveitáveis no contrato simulado."
        )
        self.assertGreaterEqual(reusable_tokens, 1024)


if __name__ == "__main__":
    unittest.main()
