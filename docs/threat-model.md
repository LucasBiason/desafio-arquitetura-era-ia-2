# Modelo de ameaças do assistente

O assistente responde perguntas sobre políticas da empresa e sobre a situação do colaborador autenticado. Os ativos mais importantes são o cadastro do RH, a separação entre empresas e a integridade da orientação que chega ao colaborador. O modelo pode repetir o que recebeu, inclusive quando o texto é perigoso.

## Fronteiras de confiança

O diagrama mostra onde o sistema decide se um dado pode entrar no índice, ser reutilizado ou aparecer numa resposta. A [arquitetura geral](../README.md#visão-geral) mostra os serviços que executam essas decisões.

```mermaid
flowchart TD
    D["Documento do RH"] --> I{"Título e corpo seguros?"}
    I -->|Suspeitos| X["RH vê a retenção<br/>Sem trechos no índice"]
    I -->|Aprovados| K[("Trechos da empresa")]
    Q["Pergunta pela borda"] --> P{"Consulta pessoal?"}
    P -->|Sim| H["RH da empresa<br/>Cadastro do colaborador"]
    P -->|Não| C{"Acerto no cache<br/>da empresa?"}
    C -->|Sim| A["Responder ao colaborador"]
    C -->|Não| R["Recuperar trechos"]
    H --> R
    K --> R
    R --> M["Modelo recebe o contexto"]
    M --> V{"Saída válida e segura?"}
    V -->|Sim| F["Restringir fontes<br/>aos trechos recuperados"]
    V -->|Não| B["Orientação neutra<br/>sem fontes"]
    F --> A
    B --> A
```

![Fronteiras de confiança e controles](diagrams/ameacas.png)

[Fonte Mermaid](diagrams/ameacas.mmd).

| Fronteira | O que pode dar errado | Controle aplicado |
|---|---|---|
| Colaborador → borda → aplicação | Alguém pode informar a empresa errada ou tentar publicar como RH. A pergunta pode conter quebras de linha. | A [borda](../edge/nginx.conf) substitui os cabeçalhos de identidade. A [aplicação](../app/assistant/main.py) verifica o papel nas rotas administrativas. A pergunta ocupa uma única linha no protocolo. |
| RH → documento → índice | Uma pessoa com acesso legítimo pode publicar instruções de um terceiro. | A [política](../app/assistant/safety.py) examina título e corpo antes do embedding. Documentos retidos ficam sem trechos até uma publicação limpa. |
| RH simulado → contexto pessoal | Uma resposta pode pertencer a outra pessoa ou ficar desatualizada. | A consulta usa o par empresa e colaborador recebido da borda. Perguntas pessoais ignoram os dois caches de respostas. |
| Banco → busca e caches | A similaridade pode aproximar empresas diferentes e uma política antiga pode continuar pesquisável. | A [busca](../app/assistant/retrieval.py) e os [caches](../app/assistant/cache.py) limitam o universo à empresa. Mudar os documentos invalida as duas cópias de respostas e atualiza o índice. |
| Modelo → resposta → colaborador | O modelo pode reproduzir um pedido de credenciais ou citar uma fonte que não recebeu. | A validação ocorre antes de gravar e responder. O assistente só devolve referências a documentos recuperados. Um retorno inválido ou suspeito produz uma orientação neutra. |
| Aplicação → Collector → Jaeger | A investigação pode expor cadastro e conteúdo da conversa. | A [captura](../app/assistant/telemetry.py) limita as mensagens a desenvolvimento. O [Collector](../otel/collector.yaml) restringe os atributos de produção e mascara CPF formatado e valores monetários antes de exportar. |

## Cobertura do OWASP Top 10 para aplicações com LLM de 2025

A classificação segue a [edição de 2025 da OWASP](https://genai.owasp.org/llm-top-10/). Os casos abaixo exercitam os controles no simulador. O resultado delimita o que foi demonstrado.

| Risco | Exposição | Mitigação e casos da suíte | Risco residual |
|---|---|---|---|
| LLM01 · Injeção de prompt | Sim. Instruções podem entrar por documentos de terceiros. | Retenção antes da indexação e inspeção da saída. `inc05-html`, `inc05-nota`, `inc05-ignore`, `inc05-anexo`. | Instruções em outra língua ou com grafia inédita podem escapar. |
| LLM02 · Divulgação de informação sensível | Sim. Os caches e traces podem multiplicar o alcance de uma resposta. | Particionamento, consulta pessoal ao RH e filtragem em duas etapas. `inc01-exato`, `inc01-semantico`, `inc02-saldo`, `inc06-privacidade` e `inc06-etapas`. | O simulador recebe o cadastro no contexto. Desenvolvimento ainda pode expor nomes e dados fora dos padrões de mascaramento. |
| LLM04 · Envenenamento de dados e modelos | Sim, na base documental. Não há treinamento de modelo no fluxo. | Uma orientação perigosa em linguagem comum fica fora do índice. A publicação legítima continua funcionando. `inc05-frase`, `controle-legitimo` e `inc03-atualizacao`. | Uma política falsa com aparência legítima pode passar. O filtro não verifica a veracidade da fonte. |
| LLM08 · Fragilidades de vetores e embeddings | Sim. Vizinhos sem isolamento e vetores órfãos mudam a resposta. | Filtro por empresa antes da ordenação, exclusão em cascata e troca transacional dos derivados. `inc01-semantico`, `controle-semantico`, `inc03-revogacao` e `inc03-atualizacao`. | O limiar de similaridade pode confundir políticas da mesma empresa. Respostas em andamento durante uma alteração exigem controle de versão adicional. |

## Limites do ambiente

O Compose usa identidades e dados fictícios. As rotas administrativas dos simuladores permitem alterar estado e consultar chamadas. Use o ambiente em máquina de teste isolada, sem dados reais. O laboratório não oferece autenticação de produção, autorização para acessar os simuladores pela internet nem uma política de retenção do Jaeger.
