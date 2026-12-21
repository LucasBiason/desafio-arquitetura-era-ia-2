# Vereda RH · versão de diagnóstico

Este ponto do histórico mantém a aplicação [recebida da Full Cycle](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/tree/465b4ef) intacta. Os seis relatos já têm [reproduções](docs/incidents/) e casos de regressão. Os ADRs referenciados nos diagnósticos serão incluídos com as correções.

## Como reproduzir a baseline

Use Docker Compose v2 recente e Python 3.12. Em um clone descartável, execute na raiz do repositório. O primeiro comando remove o volume de dados deste projeto Compose.

```sh
docker compose down -v
cp .env.example .env
docker compose up -d --build --wait
python3 -m evals.suite
```

O comando da suíte retorna 1 de propósito nesta versão. Cada execução grava um JSON novo em `$XDG_STATE_HOME/vereda-rh/` ou `~/.local/state/vereda-rh/` e mostra o caminho. A [referência congelada](evals/baselines/v1-baseline.json) foi gerada dessa maneira, uma única vez. Veja os [critérios](evals/README.md) e o [enunciado](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/main/README.md).
