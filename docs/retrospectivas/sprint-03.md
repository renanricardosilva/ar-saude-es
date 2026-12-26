# Retrospectiva — Sprint 3: Dados brutos na nuvem e internações na silver

- **Período:** 21/12/2026 a 26/12/2026 (seis sessões, uma por dia, sem folga no Natal, por escolha do PO)
- **Objetivo:** dados brutos (bronze) guardados na nuvem com manifesto, internações do SIH/SUS na silver e a camada gold pronta para a análise ar × internações; a RAMQAr completa até out/2026
- **Resultado:** objetivo atingido; compromisso (32 pontos), acréscimos (10) e desafio (8) entregues

## Revisão: o que foi entregue

- **Actions no Node 24** (#41, PR #44).
- **Bronze no Azure** (#37, PR #45, [ADR 0006](../decisoes/0006-nuvem-para-a-bronze.md)): originais no Blob Storage com manifesto e SHA-256; a coleta horária do IQAr copia cada JSON por OIDC, sem chave guardada.
- **Internações do SIH/SUS** (#22, PR #48, [ADR 0007](../decisoes/0007-silver-de-internacoes.md)): leitor próprio de `.dbc` em Python e silver das internações respiratórias e circulatórias, de 2008 em diante.
- **Formato "Multi-Estação" da RAMQAr** (#38, PR #49, [ADR 0008](../decisoes/0008-unidades-e-padroes-oficiais.md)): série do ar até out/2026, unidades oficiais e limites vigentes em tabela de referência.
- **Cópia local sob demanda** (#47, acréscimo, PR #50): apagar do computador só depois de conferir o conteúdo no Azure.
- **Camada gold** (#23, PR #51, [ADR 0009](../decisoes/0009-camada-gold-diaria.md)): uma linha por dia na Grande Vitória, com poluição, internações e limites.
- **Poeira sedimentável** (#20, desafio, PR #52, [ADR 0010](../decisoes/0010-silver-da-poeira-sedimentavel.md)): 2.061 medições em 15 pontos, de abr/2009 a set/2026.
- **Internações de 2001 a 2007** (#46, acréscimo, PR #53): 1.250.450 internações na silver; a gold passa a ter 9.343 dias, de 01/01/2001 a 31/07/2026.
- **Fechamento** (#43): receita do README testada do zero. O teste achou um defeito: num clone novo, o download do SIH via os 310 arquivos no manifesto e não baixava nenhum. Corrigido com `--baixar-tudo`.
- **Backlog criado na sprint:** #54 (download e silver do SIH no GitHub Actions, direto no Azure).

## Velocidade

- **Planejado:** 32 de compromisso + 8 de desafio; #47 e #46 entraram como acréscimo, com 5 pontos cada.
- **Entregue:** 32 + 10 + 8 = **50 pontos em 6 sessões**, 8,3 por sessão. Na Sprint 2, foram 33 em 5 (6,6).
- **Calibração:**

| Issue | Estimado | Percebido | Tempo do PO | Motivo |
|---|---|---|---|---|
| #41 | 3 | 2 | ~1 h, com o planejamento | troca de versão trivial |
| #37 | 8 | 5 | ~1h10 | ao PO couberam as decisões e a configuração do Azure |
| #22 | 8 | 8 | ~1h10 | nenhuma biblioteca lia `.dbc` no Python 3.14 do Windows; exigiu um leitor próprio |
| #38 | 5 | 5 | ~45 min | leitor simples; o peso foi a decisão das unidades |
| #47 | 5 | 3 | ~10 min | o manifesto já dava a base |
| #23 | 5 | 5 | 40 min | três decisões do PO definiram a série |
| #20 | 8 | 5 | 20 min | planilha mais regular do que se temia |
| #46 | 5 | 5 | 10 min | a segunda pasta coube no leitor; o trabalho foi conferir |
| #43 | 3 | 2 | 10 min | a receita e os documentos ficaram com o assistente; ao PO coube a retrospectiva |

- **Soma das nove issues:** estimado 50, percebido 40, cerca de 5h35 do PO. Nenhuma passou do estimado.

## Promessas da Sprint 2

- **Calibração com o tempo do PO:** cumprida nas nove issues.
- **Conferir a referência:** cumprida. Silver e gold foram comparadas com previsões ou com um cálculo independente antes de cada merge.
- **Quadro:** mantido, com toda issue nova em Todo.
- **Regra da skill** (critérios de aceite em checkboxes no planejamento): cumprida; entrou na solo-scrumban v2.4.0 e foi usada no planejamento desta sprint.

## O que funcionou

- **A nuvem no projeto:** a bronze saiu do computador do PO sem perda, e a coleta passou a copiar para o Azure sozinha.
- **Os testes.**
- **O planejamento e a organização.**

## O que travou

Nada parou a sprint. Pontos de atenção:

- o envio ao Azure estourou o tempo na conexão doméstica (resolvido com blocos de 4 MiB);
- o formato da credencial do GitHub era diferente do da documentação, o que só apareceu no teste pela branch;
- o diretório do Senac exige um novo `az login` a cada 12 horas;
- o assistente não consegue preencher o campo Points do quadro.

## O que aprendi

- **Azure, principalmente:** armazenamento de blobs, identidade gerenciada, papéis e credencial federada.

## Mudanças para a Sprint 4

- **Estimar pelo que o PO decide e confere, e pela incerteza,** já que a execução fica com o assistente. O PO percebeu que os pontos superestimavam o trabalho, sobretudo ao comparar com o tempo gasto. A velocidade da Sprint 4 não será comparável com a das anteriores.
- **Testar a receita como alguém de fora,** num clone limpo e sem credenciais, em todo fechamento. O assistente faz o teste; não depende de outra pessoa.
