---
status: proposed
date: 2026-12-21
source: ../incidents/INC-01.md
---

# ADR 0001 · Compartilhar apenas respostas de política da mesma empresa

Nível: solução

## Contexto

No [INC-01](../incidents/INC-01.md), a pergunta de Bruno chegou ao cache antes de chegar à busca que já filtrava a empresa. No [INC-02](../incidents/INC-02.md), até colegas da mesma empresa receberam o saldo de Ana. A política de reutilização precisa responder a duas perguntas. Quem pode aproveitar a resposta? Até quando ela continua válida?

## Opções consideradas

- Um cache por colaborador impediria a troca de saldos, mas repetiria a consulta ao modelo para a mesma política. O saldo ainda poderia mudar antes de expirar.
- Desativar o cache eliminaria os acertos legítimos entre colegas.
- Separar as políticas por empresa e consultar o RH a cada pergunta pessoal conserva os acertos úteis e acompanha alterações no cadastro.

## Decisão

O [fluxo de pergunta](../../app/assistant/main.py) classifica a intenção antes de consultar qualquer cache. Se for pessoal, pula as leituras e a gravação e busca o cadastro pela empresa e pelo colaborador enviados pela borda.

Para políticas, a chave exata é o par formado pela empresa e pelo SHA-256 da pergunta normalizada. A busca semântica restringe a empresa **antes** de escolher o vizinho mais próximo e conserva o limiar de 0,92. A [gravação](../../app/assistant/cache.py) dos dois resultados ocorre na mesma transação. As tabelas dispensam o texto original da pergunta.

## Consequências

Uma consulta pessoal depende da disponibilidade do RH e do provider. A detecção de primeira pessoa continua heurística. Perguntas diferentes com vocabulário próximo também podem colidir dentro de uma empresa. O [ADR 0002](ADR-0002-derivados.md) trata mudanças nos documentos.

## Evidência

Na [suíte](../../evals/cases.py), `inc01-exato` e `inc01-semantico` proíbem o benefício da Estrela na Boreal. `controle-exato` exige zero chamada adicional ao provider e `controle-semantico` exige zero chamada adicional de chat. Em `inc02-saldo`, o RH muda o saldo entre duas consultas de Carlos.
