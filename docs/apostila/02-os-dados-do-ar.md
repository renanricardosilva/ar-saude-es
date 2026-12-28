# 2. Os dados do ar

## O que se mede

| Sigla | O que é | Unidade |
|---|---|---|
| **MP10** | Partículas inaláveis, de até 10 micrômetros | µg/m³ |
| **MP2,5** | Partículas finas, de até 2,5 micrômetros; chegam mais fundo no pulmão | µg/m³ |
| **PTS** | Partículas totais em suspensão | µg/m³ |
| **SO₂, NO₂** | Gases ligados à queima de combustíveis e à indústria | µg/m³ |
| **O₃** | Ozônio; não sai direto das fontes, forma-se no ar com a luz do sol | µg/m³ |
| **CO** | Monóxido de carbono | ppm |

As estações medem também temperatura, umidade, vento, chuva e radiação solar.

## A RAMQAr

A **Rede Automática de Monitoramento da Qualidade do Ar**, do IEMA, publica planilhas com dados horários e validados. O projeto lê as da Grande Vitória, de 2001 a out/2026: 27 arquivos.

São arquivos feitos para pessoas, e não para programas. A planilha de 2024 tem 281 colunas e um cabeçalho de 8 linhas, com estação, parâmetro, unidade e flag empilhados. O formato muda com os anos: extensão, linhas vazias, nome da estação, formato da data. Em jul/2025, mudou por completo, para o chamado "Multi-Estação".

A solução foi **reconhecer o conteúdo, e não o nome do arquivo**: o leitor procura a primeira célula `Flag` ou o título do formato novo. Do outro lado, tudo sai igual, no **formato longo**: uma linha por estação, parâmetro e hora. De 2001 a jun/2025, são **13.258.881 linhas**.

## Nem todo número vale: as flags

Cada medição vem com uma **flag**, um código da equipe do IEMA sobre a validade. A legenda não está publicada; o IEMA a enviou ao autor em 2024, e ela está versionada no projeto: 31 códigos, em três classes ([ADR 0002](../decisoes/0002-regra-de-validade-dos-dados.md)).

| Classe | Significado | O que o projeto faz |
|---|---|---|
| **V** | válido | usa o valor |
| **I** | inválido (defeito, calibração, falta de energia) | guarda o número bruto, mas não o usa |
| **?** | suspeito, ainda em investigação | guarda e não usa, até a flag definitiva |

O perigo: a medição inválida **tem número**. Em 2024, mais de 23 mil valores estavam sob flags inválidas, entre eles todos os negativos e todos os 99999, código usado para "sem dado". Quem abrisse a planilha e calculasse a média incluiria todos.

Por isso a tabela tem duas colunas, `valor_bruto` e `valor_validado`. A primeira nunca é apagada; a segunda é a única que as análises usam.

### Medições censuradas

As flags **VA** e **VO** marcam valores abaixo do que o aparelho detecta ou acima do que ele alcança. São válidas, mas o número é um **limite**, e não a medida. Em estatística, isso é um dado **censurado**. Elas ficam marcadas, para que o tratamento seja decidido na análise.

## Que horas são 10:30?

As planilhas carimbam as horas em `10:30`, `11:30`... O carimbo é o começo, o meio ou o fim da hora? Errar aqui desloca a série inteira.

Ninguém respondia, então o projeto perguntou ao **Sol**. A radiação solar tem o pico perto do meio-dia solar, que se calcula pela longitude. Tratando `:30` como o **meio** da hora, o centro da curva de 2024 ficou a 6 minutos do meio-dia solar. Se fosse o começo ou o fim, a diferença seria de cerca de 30 minutos. O mesmo teste mostrou que, no formato novo, o `:00` é o **início** da hora, e que as planilhas não seguem o horário de verão ([ADR 0003](../decisoes/0003-contrato-da-silver-e-horario.md)).

Tudo é guardado em **UTC**, que é contínuo. O dia usado na análise é o local, em UTC−3 fixo.

## A API do IQAr

O mapa do IEMA usa uma API que mostra só a **hora corrente**: o que não for guardado se perde. O projeto a consulta de hora em hora e guarda a resposta como veio (capítulo 6).

Ela não substitui a RAMQAr: traz um único poluente por estação, ainda sem validação. Quando a planilha oficial sai, **o validado prevalece sobre o preliminar**.

## Unidades: o CO em ppm

O CO aparecia ora em µg/m³, ora em ppm. A regra do projeto é usar **a unidade oficial da norma**: ppm para o CO e µg/m³ para os demais. Um ppm de CO, a 25 °C e 760 mmHg, equivale a 1.145,6 µg/m³ ([ADR 0008](../decisoes/0008-unidades-e-padroes-oficiais.md)).

Comparar as duas colunas da planilha de 2026 revelou um erro na publicação: na RGV4, do fim de agosto a 31/10, o valor em µg/m³ está **dez vezes maior** do que deveria. A coluna em ppm está correta, e é ela que o projeto usa.

## Armadilhas que ficaram registradas

- **2022 não tem MP2,5 válido:** todas as 17.514 horas estão com flag de instrumento com defeito.
- **Rótulo errado:** de 2001 a 2016, a coluna do MP2,5 se chama "Partículas Inaláveis (< 2.5µm)".
- **Bloco repetido:** em 2017, as colunas de duas estações aparecem duas vezes.
- **Queda sem explicação:** o SO₂ da RGV9 cai de cerca de 21 para 5 µg/m³ em abr/2026. Fica como publicado, em apuração.

> **Para fixar.** Uma medição de MP10 de −0,5 µg/m³ com flag válida deve ser apagada?
>
> *Resposta:* não automaticamente. Perto de zero, o ruído do aparelho pode dar valores levemente negativos. Eles ficam como publicados. O que o projeto exclui é o número que o próprio IEMA marcou como inválido.
