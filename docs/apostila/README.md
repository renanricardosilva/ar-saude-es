# Apostila do ar-saude-es

Esta apostila explica o projeto **ar-saude-es** como um curso: os conceitos que ele usa, os padrões que segue, as decisões que tomou e, sobretudo, **por quê**. Ela foi escrita para quem quer entender o projeto por dentro, seja um colega da SEAMA, uma pessoa avaliando o portfólio ou o próprio autor daqui a um ano.

A apostila não substitui os documentos técnicos. As decisões formais estão nas [ADRs](../decisoes/), o detalhe de cada fonte está no [inventário](../fontes.md), o processo está no [`docs/processo.md`](../processo.md), e cada sprint tem a sua [retrospectiva](../retrospectivas/). A apostila costura esses documentos numa leitura em ordem e aponta para eles quando um assunto pede mais detalhe.

## Capítulos

| Capítulo | Assunto | O que você vai entender |
|---|---|---|
| [1. O projeto](01-o-projeto.md) | Pergunta, públicos e roteiro | O que o projeto quer responder, para quem e com quais limites |
| [2. Os dados do ar](02-os-dados-do-ar.md) | RAMQAr e API do IQAr | O que cada poluente é, como as planilhas chegam e por que nem todo número vale |
| [3. Os limites oficiais](03-os-limites-oficiais.md) | Conama e norma estadual | O que é um padrão de qualidade do ar, quais valem hoje e como compará-los sem errar |
| [4. As internações](04-as-internacoes.md) | SIH/SUS | O que uma AIH conta, por que a data do arquivo engana e o que muda ao longo de 25 anos |
| [5. A poeira sedimentável](05-a-poeira-sedimentavel.md) | RMPS | O que é o pó preto medido por mês e como a cor da célula vira dado |
| [6. O caminho dos dados](06-o-caminho-dos-dados.md) | Medalhão, Azure e GitHub | Como o arquivo original vira tabela, onde ele mora e como sabemos que não mudou |
| [7. O banco e a série diária](07-o-banco-e-a-serie-diaria.md) | PostgreSQL e camada gold | Como poluição e internações ficam lado a lado, um dia por linha |
| [8. O método de trabalho](08-o-metodo-de-trabalho.md) | Scrum, testes e evidência | Como o projeto é conduzido e como cada número é conferido |
| [Glossário](glossario.md) | Termos | Definições curtas, em ordem alfabética |

## Como ler

- **Em ordem**, se você está chegando ao projeto: cada capítulo usa os anteriores.
- **Por assunto**, se você procura um conceito: o glossário aponta o capítulo de cada termo.
- **Os quadros "Para fixar"** trazem perguntas que apareceram de verdade no projeto. Tente responder antes de ler a resposta.

O projeto irmão, o chuva-es, tem a [sua própria apostila](https://github.com/renanricardosilva/chuva-es/tree/main/docs/apostila). Os dois compartilham o banco e o método; o que já está explicado lá, aqui aparece resumido.

## Edições

A apostila é atualizada no fechamento de cada sprint ([`docs/processo.md`](../processo.md#sprints)).

| Edição | Data | O que entrou |
|---|---|---|
| 1ª | 28/12/2026 | Todo o projeto até a Sprint 3: fontes, regras de validade, limites, internações, poeira, nuvem, banco, série diária e método |
