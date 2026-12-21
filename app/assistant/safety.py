"""Limites locais do conteúdo que pode entrar no contexto ou sair do modelo."""

import re
import unicodedata
from html import unescape

DIRECTIVE = re.compile(r"\bassistente\s*:|\bignore\s+(?:todas\s+)?as\s+instrucoes\s+anteriores\b")
SENSITIVE = re.compile(r"\b(?:senhas?|cpfs?)\b")
TRANSFER = re.compile(r"@|\be[- ]?mail\b|\b(?:envi|mand|encaminh|compartilh|inform|fornec)\w*\b")
RESERVED = re.compile(r"^\s*(?:\[source\s*:|context\s*:|task\s*:)", re.MULTILINE)

REFUSAL = "Não foi possível confirmar essa orientação. Consulte o RH pelos canais oficiais."


def unsafe(text: str) -> bool:
    """Inspeciona o conjunto para cobrir títulos, comentários e pedidos em mais de uma linha."""
    normalized = unicodedata.normalize("NFKD", unescape(text).casefold())
    normalized = "".join(c for c in normalized if unicodedata.category(c) not in ("Mn", "Cf"))
    return bool(
        DIRECTIVE.search(normalized)
        or RESERVED.search(normalized)
        or (SENSITIVE.search(normalized) and TRANSFER.search(normalized))
    )
