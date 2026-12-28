# 4. As internações

## O SIH e a AIH

Toda internação paga pelo SUS gera uma **AIH** (Autorização de Internação Hospitalar). O DATASUS publica esses registros no **SIH/SUS**, um arquivo por estado e mês, com data, município de residência, idade, sexo e diagnóstico, sem nome.

O projeto usa 310 arquivos do ES, de jan/2001 a out/2026: **6.005.552 registros**, dos quais saem **1.250.450 internações** do recorte ([ADR 0007](../decisoes/0007-silver-de-internacoes.md)).

## O recorte: CID-10

O diagnóstico vem codificado na **CID-10**, a classificação internacional de doenças. O projeto usa dois capítulos:

| Grupo | Códigos | Internações |
|---|---|---:|
| Respiratórias | J00 a J99 | 591.705 |
| Circulatórias | I00 a I99 | 658.745 |

As circulatórias entram porque as partículas finas também são estudadas pelos efeitos no coração e nos vasos.

## Quatro armadilhas

**1. A data do arquivo não é a da internação.** O arquivo de março traz o que foi *processado* em março, inclusive internações de janeiro. Na amostra inicial, só 42% apareciam no arquivo do próprio mês. A data usada é sempre a da internação.

**2. Os meses recentes estão incompletos.** Pelo mesmo motivo, as internações de outubro continuam chegando nos arquivos de novembro, dezembro e janeiro. De 2008 em diante, 98,7% aparecem em até três meses. Por isso os três últimos meses são marcados como incompletos e ficam fora da série. Sem essa regra, todo gráfico terminaria com uma queda falsa.

**3. A mesma internação pode ocupar várias linhas.** Uma internação longa gera registros de continuação (`IDENT` 5). O projeto conta só o registro inicial (`IDENT` 1).

**4. O número da AIH não basta como chave.** Em 2006, quatro números foram reaproveitados em outras pessoas. A chave é o número **e** a data; só com o número, quatro internações legítimas sumiriam.

## Eletiva ou não

A internação **eletiva** é marcada com antecedência, como uma cirurgia programada. A **não eletiva** é a urgência.

A diferença importa: ninguém agenda uma cirurgia porque o ar piorou ontem. As eletivas seguem a agenda do hospital, com só 11% delas caindo no sábado e no domingo, na Grande Vitória. Elas ficam na base, em séries separadas, e **a análise usa as não eletivas**.

## Idade

São nove faixas, com mais detalhe nos extremos da vida, que são os mais frágeis: menos de 1 ano, 1 a 4, 5 a 9, 10 a 19, 20 a 39, 40 a 59, 60 a 69, 70 a 79 e 80 ou mais. Os cortes acompanham os grupos usados na estatística de população, para permitir calcular taxas depois.

## Vinte e cinco anos não são todos iguais

| Quando | O que muda | Cuidado |
|---|---|---|
| Até meados de 2003 | O código do hospital (CNES) vem vazio | Análise por hospital só vale para todos os registros a partir de 2004 |
| 2005 | As não eletivas caem 12%, em 90% dos municípios, sem explicação nos dados | Controlar a tendência de longo prazo |
| 2008 | Muda a pasta, o layout e o código de urgência | Conferido: não há quebra (2.719 internações em dez/2007 e 2.709 em jan/2008) |
| 2013 | Um hospital grande sai da base | Afeta sobretudo as eletivas |
| 2020 e 2021 | A pandemia distorce as respiratórias | Tratar à parte na análise |

As respiratórias têm estação: na série de 2008 em diante, o pico médio é em maio e o mínimo, em fevereiro. É essa onda que a análise precisa separar do efeito da poluição.

## O arquivo que ninguém lia

O DATASUS usa um formato próprio, o `.dbc`, uma tabela antiga comprimida por um método antigo. As bibliotecas prontas não funcionavam na versão de Python do projeto, no Windows. A saída foi escrever um **leitor próprio**, em Python puro, conferido com uma dessas bibliotecas: saída idêntica nos cinco arquivos de teste.

## Privacidade

Os arquivos são públicos e não têm nome. Ainda assim, o projeto descarta a data de nascimento, porque a idade basta, e não leva a linha individual para o banco compartilhado: lá só entram **contagens por dia**.

> **Para fixar.** O gráfico das internações cai 60% em outubro de 2026. O que aconteceu na saúde do estado?
>
> *Resposta:* provavelmente nada. As internações de outubro ainda não terminaram de chegar. A queda é do processamento, e não da doença.
