# 1. O projeto

## A pergunta

> Aumentos diários de material particulado (MP10 e MP2,5) na Grande Vitória estão associados a mais internações por doenças respiratórias nos dias seguintes, depois de considerar tendência, sazonalidade e clima?

Cada parte da frase é uma escolha:

- **Aumentos diários:** o projeto olha para a variação de um dia para o outro, e não para a diferença entre bairros ou cidades.
- **Nos dias seguintes:** o efeito pode não ser imediato. A distância entre a exposição e a internação chama-se **defasagem**.
- **Associados:** o projeto procura associação, e não prova de causa. Duas séries podem subir juntas por outro motivo.
- **Depois de considerar tendência, sazonalidade e clima:** no inverno há mais internações respiratórias, e o ar também muda. Sem separar as duas coisas, a estação do ano se passaria por poluição.

## Primeiro a engenharia, depois a estatística

A pergunta é de saúde, mas quase todo o trabalho até aqui foi de **dados**: juntar fontes que não conversam, decidir quais números valem e deixar tudo rastreável. A ordem é de propósito. Um modelo sofisticado sobre dados mal conferidos dá uma resposta errada com aparência de certa.

Ao fim da Sprint 3, a base estava pronta: **9.343 dias seguidos**, de 01/01/2001 a 31/07/2026, com a poluição e as internações da Grande Vitória na mesma linha (capítulo 7). A resposta ainda não existe.

## Para quem

- **Gestão pública ambiental e de saúde:** uma base única para discutir poluição e internações no estado.
- **Pesquisadores:** séries documentadas, com as regras à vista.
- **Quem avalia o portfólio:** um projeto de dados completo, da fonte pública à tabela de análise.

Diferente do chuva-es, este projeto não escreveu personas nem histórias de usuário no começo. Isso virou lição: a skill de método usada pelos dois passou a ter uma etapa de concepção antes da primeira sprint.

## As fontes

| Fonte | O que traz | Capítulo |
|---|---|---|
| **RAMQAr** (IEMA) | Poluentes e meteorologia, hora a hora, validados | [2](02-os-dados-do-ar.md) |
| **API do IQAr** (IEMA) | A hora corrente, ainda sem validação | [2](02-os-dados-do-ar.md) |
| **SIH/SUS** (DATASUS) | Internações pagas pelo SUS | [4](04-as-internacoes.md) |
| **RMPS** (IEMA) | Poeira sedimentável, por mês | [5](05-a-poeira-sedimentavel.md) |

Só entram dados públicos.

## Limites declarados

Um bom produto de dados diz o que **não** consegue fazer:

- **Só o SUS:** internações na rede privada e de capixabas em outros estados não aparecem.
- **Município, e não endereço:** sabemos onde a pessoa mora só até o município. A exposição é a média das estações, e não o ar que ela respirou.
- **Internação não é doença:** quem adoeceu e não foi internado fica de fora.
- **A rede muda:** estações abrem, fecham e param. A média regional muda junto.
- **MP2,5 curto:** ele tem dado em 3.841 dos 9.343 dias, contra 9.008 do MP10.

## O roteiro

| Sprint | Período | O que entregou |
|---|---|---|
| 1 | 09 a 13/12/2026 | Coleta horária da API do IQAr, testes e proteção do código |
| 2 | 14 a 19/12/2026 | Regras de validade, leitura da RAMQAr de 2001 a jun/2025 e carga no banco |
| 3 | 21 a 26/12/2026 | Originais no Azure, internações de 2001 em diante, formato novo da RAMQAr, poeira e série diária |
| 4 | desde 28/12/2026 | Processamento e banco na nuvem, e o método da análise |

A primeira fase não termina numa data, e sim num **marco**, decidido em 28/12/2026: quando a pergunta tiver uma primeira resposta publicada.

> **Para fixar.** Se nos dias mais poluídos houver mais internações, a pergunta está respondida?
>
> *Resposta:* não. As duas coisas podem seguir a mesma estação do ano. É preciso comparar cada dia com dias parecidos (mesma época, mesmo dia da semana, clima semelhante) antes de falar em associação.
