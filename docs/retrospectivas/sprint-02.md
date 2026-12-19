# Retrospectiva — Sprint 2: Regras dos dados e histórico da RAMQAr no banco

- **Período:** 14/12/2026 a 19/12/2026 (segunda de folga, decidida pelo PO; sessões de terça a sábado)
- **Objetivo:** regras de validade e contrato dos dados definidos, e o histórico da RAMQAr da Grande Vitória lido e carregado no banco compartilhado com o chuva-es
- **Resultado:** objetivo atingido; compromisso entregue inteiro (30 pontos), mais o acréscimo (#31, 3 pontos); o desafio (#20) não foi iniciado

## Revisão: o que foi entregue

- **Coleta horária com gatilho externo** (#31, PR #32, [ADR 0004](../decisoes/0004-gatilho-externo-da-coleta-iqar.md)): o agendador do GitHub disparou em cerca de 5% das janelas; o cron-job.org passou a disparar o workflow pela API do GitHub, com o `schedule` como reserva. Desde 15/12, uma coleta por hora, todas as horas.
- **Inventário das fontes e legenda das flags** (#15, PR #33, [`docs/fontes.md`](../fontes.md)): arquivos por região e ano, formatos das planilhas, legenda oficial das flags (planilha enviada pelo IEMA ao PO em out/2024) versionada em `data/referencia/flags_ramqar.csv`.
- **Regra de validade dos dados** (#16, PR #34, [ADR 0002](../decisoes/0002-regra-de-validade-dos-dados.md)): valor bruto preservado, valor validado só com flag válida, 99999 como ausente, flags suspeitas com classe própria, VA e VO como valores censurados.
- **Contrato da silver e convenção de horário** (#17, PR #36, [ADR 0003](../decisoes/0003-contrato-da-silver-e-horario.md)): horário em UTC, início da hora como referência e critérios de completude do IEMA. A convenção `:30` = meio da hora foi confirmada pela curva da radiação solar.
- **Leitor da RAMQAr de 2001 a jun/2025** (#18, PR #39): localiza o cabeçalho pelo conteúdo e lê as seis variações de formato da família antiga; 13.258.881 linhas na silver. O formato novo ("Multi-Estação", desde jul/2025) foi separado para a #38.
- **Banco compartilhado com o chuva-es** (#19, PR #40, [ADR 0005](../decisoes/0005-banco-compartilhado-com-o-chuva-es.md)): esquema `ar` com fatos próprios e dimensões conformadas com o chuva-es; carga idempotente com manifesto. O banco bateu com a silver em linhas, valores válidos, inválidos e na soma dos validados, centavo a centavo. O CI passou a testar a carga num PostgreSQL/PostGIS criado com o SQL do próprio chuva-es.
- **Fechamento** (#30): receita do README testada do zero, esta retrospectiva, configurações do projeto e histórico de velocidade em [`docs/processo.md`](../processo.md).
- **Backlog criado na sprint:** #35 (confirmar o horário com a coleta da API), #37 (bronze em nuvem), #38 (formato novo da RAMQAr) e #41 (actions no Node 24).

## Velocidade

- **Planejado:** 30 pontos de compromisso + 8 de desafio (#20); na terça, a #31 entrou como acréscimo, com 3 pontos.
- **Entregue:** 30 de compromisso + 3 de acréscimo = **33 pontos em 5 sessões** (terça a sábado), 6,6 por sessão. Na Sprint 1, foram 10 pontos em 4 sessões.
- **Calibração:**

| Issue | Estimado | Percebido | Motivo |
|---|---|---|---|
| #31 | 3 | 5 | investigação maior que a prevista (duas medições do agendador antes de decidir) e o token, que vazou na configuração e foi regenerado |
| #15 | 3 | 5 | a legenda das flags não estava no relatório anual; pesquisa, contagem das flags de 2024 e critério reescrito |
| #16 | 3 | 3 | o material já vinha da #15, e as decisões saíram rápido |
| #17 | 5 | 5 | investigação rápida com IA; pesaram as quatro decisões e os conceitos novos (o PO ficou entre 3 e 5) |
| #18 | 8 | 8 | no limite: o escopo dobrou e foi contido com a divisão para a #38 |
| #19 | 8 | 5 | complexidade real, mas sem surpresa que obrigasse a refazer |

- **Linha de corte:** se a #17 não estivesse pronta até quinta, a #19 iria para o desafio. Não foi acionada.

## Promessas da Sprint 1

- **Sprint na semana inteira, com o método completo:** cumprida (poker, plano por dia, daily, calibração ao fechar cada issue, review e retrospectiva no sábado).
- **Squash and merge:** cumprida em todos os PRs (#32, #33, #34, #36, #39 e #40).
- **Conferir as regras do repositório antes de automatizar:** cumprida em parte. Dois limites do ambiente só apareceram no meio do trabalho: a ferramenta do assistente não grava arquivos de workflow, e comandos git que gravam, rodados pela VM do assistente, deixam travas em `.git`.

## O que funcionou

- **Os testes:** 67 testes, 11 deles contra um banco PostgreSQL real no CI; dois foram conferidos introduzindo o erro e vendo o teste falhar.
- **A nova forma de gerir o projeto:** o assistente no modo gerente, fazendo as alterações no repositório e no GitHub, com as decisões de produto apresentadas em opções para o PO.
- **Uma sprint maior,** na semana inteira.
- **Conferir os dados:** prever o resultado antes de rodar e comparar com a fonte (silver com o banco, radiação solar com o horário, coordenadas do relatório com as da API).

## O que travou

- Nada travou a sprint. Pontos de atenção, todos pequenos:
  - uma resposta do assistente saiu em inglês;
  - os critérios de aceite de duas issues (#19 e #30) estavam como itens comuns, e não como checkboxes, e só foram corrigidos no fechamento;
  - um `git fetch` pela VM do assistente deixou uma trava em `.git`; desde então, o assistente não roda comandos git que gravam pela VM.

## O que aprendi

- **pytest:** testes com trechos de arquivos reais, testes parametrizados, testes de banco que se pulam sem banco e rodam no CI.

## Mudanças para a Sprint 3

- **Calibração com o tempo do PO** (`estimado · percebido · PO: tempo: motivo`), como no chuva-es desde a Sprint 8.
- **Conferir a referência:** toda carga ou transformação nova é comparada com um resultado conhecido, como silver × banco nesta sprint.
- **Quadro:** fica como está (toda issue nova em Todo); o que é da sprint se distingue pelo milestone (decisão do PO).
- **Evolução da skill solo-scrumban:** no planejamento, conferir que todas as issues do compromisso têm critérios de aceite em checkboxes (proposta aprovada pelo PO, a registrar no repositório da skill).
