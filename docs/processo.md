# Processo de trabalho

Como o projeto é conduzido: um Scrum adaptado para uma pessoa, com o GitHub como ferramenta central. É o mesmo processo do [chuva-es](https://github.com/renanricardosilva/chuva-es).

## Papéis

- **Product Owner e desenvolvedor:** Renan Ricardo Silva, que define as prioridades, toma as decisões de produto e executa o trabalho.
- **Scrum Master e revisão técnica:** apoio de um assistente de IA, que conduz os rituais, revisa código, textos e decisões, e propõe alternativas.

## Sprints

- **Duração:** seis dias de trabalho (segunda a sábado), com folga no domingo.
- **Planejamento (domingo):** cada sprint tem um **objetivo** (o que estará pronto e demonstrável no fim) e um **backlog** de issues, registrados numa milestone do GitHub, com um plano por dia.
- **Compromisso e desafio:** o backlog separa o **compromisso** (o que define o sucesso da sprint) das metas de **desafio**, marcadas com a label `stretch`, feitas apenas se sobrar tempo.
- **Daily:** no início de cada sessão — o que foi feito, o que travou e o que fazer hoje.
- **Encerramento (sábado):** revisão (o que foi entregue, comparado ao objetivo) e retrospectiva (como foi o trabalho e o que muda), registrada em `docs/retrospectivas/`.

## Estimativa: planning poker

- Cada issue recebe **pontos** na sequência de Fibonacci (1, 2, 3, 5, 8, 13), registrados no campo **Points** do quadro.
- Os pontos são **relativos, não horas**: uma issue de 8 é cerca do dobro de uma de 3.
- **Calibração:** ao fechar cada issue, um comentário curto com o estimado e o percebido (por exemplo, "estimado 5 · percebido 3: motivo").
- **Velocidade:** a soma dos pontos das issues entregues numa sprint, conferida na retrospectiva e no gráfico "Velocidade (pontos por sprint)" do quadro.

## Fluxo de uma issue

1. A issue nasce com **critérios de aceite verificáveis** e com as dependências registradas (*Blocked by*).
2. Ao começar, o cartão vai para **In Progress**, e o trabalho acontece numa branch própria.
3. Os commits seguem os [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `test:`, `ci:`, `chore:`...).
4. O PR descreve o que entrega e fecha a issue com `Closes #N`.
5. **Integração contínua:** o workflow "Testes" roda o pytest em cada PR; a `main` é protegida e só aceita mudanças por PR com o check `pytest` verde.
6. **Squash and merge**, exclusão da branch, `git switch main`, `git pull`, `git branch -d` e `git fetch --prune`.

## Dados coletados

As coletas automáticas ficam na branch órfã `dados-iqar`, gravadas pelo GitHub Actions; a `main` guarda só código.

## Definição de pronto

Uma issue só está pronta quando:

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
