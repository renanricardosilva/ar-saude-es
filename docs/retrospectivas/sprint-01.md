# Retrospectiva — Sprint 1: Coletor do IQAr coletando

- **Período:** 09/12/2026 a 13/12/2026 (planejada até 12/12; fechada no domingo, com um dia de atraso, porque o sábado ficou sem sessão)
- **Objetivo:** coletor horário da API do IQAr rodando sozinho no GitHub Actions, para parar de perder dados preliminares
- **Resultado:** objetivo atingido; compromisso entregue (5 pontos) e parte do desafio (#25, reestimada de 2 para 5 pontos); a #15 não foi iniciada

## Revisão: o que foi entregue

- **Coletor da API do IQAr** (#14, PR #26): `src/ingestion/iqar.py` grava a resposta exatamente como recebida (bytes), com o horário da coleta em UTC no nome do arquivo, e nunca sobrescreve um arquivo. Respostas fora do formato esperado vão para `_rejeitados/` e a execução falha, gerando um alerta sem perder a prova.
- **Testes** (#14): 14 testes em pytest, que rodam em menos de 1 segundo e sem internet, a partir de uma resposta real guardada (com estações sem dado e horários defasados).
- **Coleta agendada** (#14): workflow do GitHub Actions no minuto 15 de toda hora (UTC), com disparo manual.
- **Integração contínua** (#25, PR #26): workflow "Testes" em cada push na `main` e em cada PR; verde de primeira, em 12 segundos, numa máquina Linux.
- **Dados numa branch própria** (#25, PR #27): a coleta grava na branch órfã `dados-iqar`; a `main` fica só com código. Testado com disparo manual a partir da branch do PR, antes do merge.
- **`main` protegida** (#25): ruleset "Proteção da main" (PR obrigatório, check `pytest` obrigatório, sem exceções, sem force push nem exclusão), testado com um push direto recusado (GH013).
- **README** (#25, PR #28): selos de status dos testes e da coleta, seção da coleta horária e receita de execução.
- **Não iniciado:** a #15 (inventário das fontes), que volta ao backlog.

## Velocidade

- **Planejado:** 5 pontos de compromisso + 3 de desafio; na sexta, a #25 entrou como desafio com 2 pontos e foi reestimada para 5 no domingo.
- **Entregue:** 5 de compromisso + 5 de desafio = **10 pontos em 4 sessões** (quarta, quinta, sexta e domingo), em sessões extras, em paralelo à Sprint 6 do chuva-es.
- **Calibração:** #14 estimada em 5, percebida em 3 (a incerteza do primeiro workflow com commit automático se resolveu na primeira execução); #25 estimada em 2, reestimada para 5, percebida em 5.
- **Escopo:** o trabalho acrescentado virou issue com pontos (#25) e foi reestimado quando o escopo mudou.

## O que funcionou

- **Testes:** escritos antes de o coletor rodar no GitHub, garantiram que o primeiro CI ficasse verde de primeira.
- **Testar a automação antes do merge:** o disparo manual a partir da branch do PR mostrou a mudança funcionando sem arriscar a `main`.
- **Decisões registradas na hora:** quarentena das respostas fora do padrão (opção C), nome em UTC com segundos e gravação que recusa sobrescrever.

## O que travou

- **O conflito entre a proteção da `main` e o push direto do robô:** a regra exige os testes em qualquer atualização da `main`, e o coletor gravava nela sem PR. Só foi percebido no domingo, quando deveria ter sido previsto no desenho de sexta. Custou a reestimativa da #25 e uma mudança de arquitetura (a branch de dados), que acabou deixando o histórico da `main` limpo.
- **O sábado sem sessão** levou o fechamento para o domingo.

## O que aprendi

- **Automação no Git e no GitHub:** GitHub Actions (agendamento em UTC, disparo manual a partir de outra branch, permissões, `continue-on-error`, duas cópias do repositório num mesmo job), *git scraping*, branch órfã, regras de proteção de branch, `git commit --amend` e a diferença entre CI e CD.

## Mudanças para a Sprint 2

- **Sprint na semana inteira** (segunda a sábado), com mais tempo: aplicar por completo o método testado nesta sprint (planejamento com poker, plano por dia, daily, calibração ao fechar cada issue, review e retrospectiva no sábado).
- **Alinhar o merge com o chuva-es:** usar *Squash and merge* nos PRs (nesta sprint os merges criaram commits de merge).
- **Antes de desenhar uma automação, conferir as regras do repositório que ela vai encontrar** (lição do conflito da proteção).
