# ADR 0004: Gatilho externo para a coleta horária do IQAr

- **Status:** Aceito
- **Data:** 15/12/2026
- **Decisão de:** Renan Ricardo Silva (PO)
- **Issue:** #31

## Contexto

A coleta horária do IQAr ([README](../../README.md#coleta-horária-do-iqar)) era disparada pelo agendador do GitHub Actions (`schedule`, cron `15 * * * *`). Na prática, o agendador quase não disparou neste repositório:

- de 13/12 (12:03, merge do #27) até 13/12 (21:02): nenhuma execução agendada em 9 janelas;
- depois de desativar e reativar o workflow (13/12, 21:02) até 15/12 (14:20): 2 execuções agendadas em cerca de 42 janelas (14/12 às 11:09 e 15/12 às 08:29), com atraso de até 54 minutos. Isso dá cerca de 5% de acerto.

O código não era o problema: todas as execuções manuais (`workflow_dispatch`) funcionaram e gravaram na branch `dados-iqar`. A documentação do GitHub trata execuções agendadas como de melhor esforço, sujeitas a atraso ou descarte em períodos de carga.

Como a API do IQAr só devolve a hora corrente, cada janela perdida é um dado que não volta.

## Decisão

Um serviço externo gratuito, o [cron-job.org](https://cron-job.org), chama a API do GitHub no minuto 15 de toda hora e dispara o workflow por `workflow_dispatch`:

- `POST https://api.github.com/repos/renanricardosilva/ar-saude-es/actions/workflows/coleta-iqar.yml/dispatches`, com o corpo `{"ref":"main"}`;
- autenticação por um token *fine-grained* do PO, restrito a este repositório, só com a permissão **Actions: leitura e escrita**;
- o `schedule` do GitHub continua no workflow, como reserva.

Duas execuções na mesma hora (o gatilho externo e a reserva) geram dois arquivos na bronze. Isso é aceitável: a bronze guarda tudo como chegou, e a camada silver elimina duplicatas por estação e horário da medição (contrato a definir no ADR 0003).

**Teste (15/12/2026, 15:07):** o *test run* do cron-job.org recebeu `204 No Content`, o GitHub registrou a execução #5 como disparo manual e o bot gravou o commit `coleta do IQAr 2026-12-15T18:07Z` na `dados-iqar`.

## Alternativas consideradas

| Alternativa | Por que não |
| :--- | :--- |
| **Cron mais frequente** (`*/15`), contando com redundância | Com cerca de 5% de acerto, nem quatro tentativas por hora cobririam a maioria das horas. |
| **Aceitar as lacunas** e tratar o IQAr só como demonstração | O README promete coleta horária. Seria preciso rebaixar a promessa, e a série perderia valor para a validação cruzada com a RAMQAr. |
| **Rodar a coleta em máquina própria** (agendador do Windows) | Depende de o computador ficar ligado e conectado o tempo todo. |

## Consequências

### Positivas
- A pontualidade passa a depender de um agendador dedicado, e não do agendador de melhor esforço do GitHub.
- O workflow e o coletor não mudam: o gatilho externo usa a mesma porta do botão "Run workflow".
- Falhas viram aviso por e-mail no cron-job.org.

### Riscos e cuidados
- **Token fora do GitHub:** se vazar, permite disparar, cancelar ou apagar execuções de workflows deste repositório. Não dá acesso ao código nem aos dados. O token foi regenerado em 15/12, depois de ter sido colado por engano no campo de URL durante a configuração.
- **Vencimento do token:** 15/03/2027 (90 dias). Antes disso, é preciso regenerar o token e atualizar o header `Authorization` no cron-job.org. Se vencer, o cron-job.org passa a receber `401` e avisa por e-mail; a reserva do `schedule` continua tentando.
- **Dependência de terceiro:** se o cron-job.org sair do ar, a coleta volta a depender só da reserva.
- **Lacuna registrada:** de 13/12 a 15/12/2026, a série do IQAr tem só 5 coletas.

## Como verificar

O critério de aceite da issue #31 é ter coleta em pelo menos 20 das 24 horas de um dia, contando os arquivos `mapa_*.json` da branch `dados-iqar`.
