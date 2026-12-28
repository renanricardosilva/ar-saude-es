# Processo de trabalho

Como o projeto é conduzido: um Scrum adaptado para uma pessoa, com o GitHub como ferramenta central. É o mesmo processo do [chuva-es](https://github.com/renanricardosilva/chuva-es).

## Configurações do projeto

- **Product Owner:** Renan Ricardo Silva.
- **Idioma da conversa e dos artefatos** (issues, PRs, commits, documentos, ADRs e retrospectivas): português.
- **Ambiente:** Windows, PowerShell e VS Code; Python 3.14 num ambiente virtual `.venv`, com todas as dependências fixadas em `requirements.txt` e `requirements-dev.txt`.
- **Sprint:** seis dias de trabalho, de segunda a sábado; domingo é folga e dia de planejamento.
- **Modo de operação:** gerente. O assistente faz as alterações nos arquivos do repositório local e no GitHub (issues, quadro, PRs, comentários). Desde a Sprint 3, o assistente faz os commits e o push de uma cópia própria do repositório, inclusive dos workflows. O PO atualiza a sua cópia (`git pull`), roda o que depende da sua máquina ou das suas credenciais (banco local, `az login`, envio da bronze), toma as decisões de produto e autoriza cada merge na `main` explicitamente ("pode fazer o merge do #N").
- **Extras do fechamento:** a [apostila do projeto](apostila/README.md) (`docs/apostila/`), atualizada em toda sprint com o que foi entregue e decidido, com uma linha na tabela de edições (decisão do PO em 28/12/2026).
- **Quadro:** toda issue nova entra em **Todo**; o que é da sprint se distingue pelo milestone (decisão do PO na retrospectiva da Sprint 2).

## Papéis

- **Product Owner e desenvolvedor:** Renan Ricardo Silva, que define as prioridades, toma as decisões de produto e executa o trabalho.
- **Scrum Master e revisão técnica:** apoio de um assistente de IA, que conduz os rituais, revisa código, textos e decisões, e propõe alternativas.

## Sprints

- **Duração:** seis dias de trabalho (segunda a sábado), com folga no domingo.
- **Planejamento (domingo):** cada sprint tem um **objetivo** (o que estará pronto e demonstrável no fim) e um **backlog** de issues, registrados numa milestone do GitHub, com um plano por dia.
- **Compromisso e desafio:** o backlog separa o **compromisso** (o que define o sucesso da sprint) das metas de **desafio**, marcadas com a label `stretch`, feitas apenas se sobrar tempo.
- **Daily:** no início de cada sessão — o que foi feito, o que travou e o que fazer hoje.
- **Encerramento (sábado):** revisão (o que foi entregue, comparado ao objetivo) e retrospectiva (como foi o trabalho e o que muda), registrada em `docs/retrospectivas/`. A receita do README é testada num clone limpo e sem credenciais, como faria alguém de fora.

## Estimativa: planning poker

- Cada issue recebe **pontos** na sequência de Fibonacci (1, 2, 3, 5, 8, 13), registrados no campo **Points** do quadro.
- Os pontos são **relativos, não horas**: uma issue de 8 é cerca do dobro de uma de 3.
- **O que os pontos medem, desde a Sprint 4:** o que cabe ao PO decidir e conferir, mais a incerteza; a execução fica com o assistente. A velocidade a partir daí não se compara diretamente com a das Sprints 1 a 3.
- **Calibração:** ao fechar cada issue, um comentário curto com o estimado, o percebido e, desde a Sprint 3, o tempo do PO (por exemplo, "estimado 5 · percebido 3 · PO: 2 h: motivo").
- **Velocidade:** a soma dos pontos das issues entregues numa sprint, conferida na retrospectiva e no gráfico "Velocidade (pontos por sprint)" do quadro.

## Fluxo de uma issue

1. A issue nasce com **critérios de aceite verificáveis** e com as dependências registradas (*Blocked by*).
2. Ao começar, o cartão vai para **In Progress**, e o trabalho acontece numa branch própria.
3. Os commits seguem os [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `test:`, `ci:`, `chore:`...).
4. O PR descreve o que entrega e fecha a issue com `Closes #N`.
5. **Integração contínua:** o workflow "Testes" roda o pytest em cada PR; a `main` é protegida e só aceita mudanças por PR com o check `pytest` verde.
6. **Squash and merge**, exclusão da branch, `git switch main`, `git pull`, `git branch -D` (o `-d` recusa, porque o *squash* cria um commit novo na `main`) e `git fetch --prune`.

## Dados coletados

As coletas automáticas ficam na branch órfã `dados-iqar`, gravadas pelo GitHub Actions; a `main` guarda só código.

## Definição de pronto

Uma issue só está pronta quando:

- todos os critérios de aceite, escritos como checkboxes, foram conferidos e marcados;
- o código roda do zero seguindo o README;
- há pelo menos um teste para a regra principal da entrega;
- o trabalho está integrado à `main` por um PR com os testes verdes;
- o README e os ADRs refletem o que foi feito.

## Decisões

Decisões de arquitetura e de método são registradas como ADRs em `docs/decisoes/`, com contexto, decisão, alternativas e consequências.

## Histórico de velocidade

| Sprint | Período | Planejado | Entregue |
|--------|---------|-----------|----------|
| 1 | 09 a 13/12/2026 | 5 + 3 (desafio); +2 da #25, reestimada para 5 | 5 + 5 de desafio (todo o compromisso, em 4 sessões extras; #15 não iniciada) |
| 2 | 14 a 19/12/2026 | 30 + 8 (desafio); +3 da #31 (acréscimo) | 30 + 3 de acréscimo = 33 (todo o compromisso, em 5 sessões; desafio #20 não iniciado) |
| 3 | 21 a 26/12/2026 | 32 + 8 (desafio); +10 de acréscimo (#46 e #47) | 32 + 10 de acréscimo + 8 de desafio = 50 (tudo, em 6 sessões) |
