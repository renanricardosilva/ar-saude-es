# 7. O banco e a série diária

## Um banco para dois projetos

O ar-saude-es usa o mesmo banco do chuva-es, o `ambiental_es`, em PostgreSQL com PostGIS ([ADR 0005](../decisoes/0005-banco-compartilhado-com-o-chuva-es.md)). A ideia é que ele cresça até ser um banco ambiental do estado.

O modelo é **dimensional**: tabelas de **fatos** guardam as medições, e **dimensões** guardam o contexto, como estação, variável e município. O ar tem os seus fatos num esquema próprio, `ar`, e **compartilha as dimensões** com a chuva.

O ganho: a temperatura do IEMA e a do INMET são a mesma variável, e as estações das duas redes estão na mesma tabela, ligadas aos mesmos municípios. Cruzar poluição e chuva não pede tabela de correspondência. O custo é a dependência: este projeto precisa que o banco do outro exista.

### A carga conferida

De 2001 a jun/2025, a silver e o banco têm as mesmas 13.258.881 linhas, os mesmos 12.456.316 valores válidos e a **mesma soma**, até os centavos. Comparar só o número de linhas não bastaria: um valor trocado passaria despercebido.

## A série diária

A tabela principal é a `ar.mv_gold_dia`: **uma linha por dia**, com os poluentes e as internações lado a lado ([ADR 0009](../decisoes/0009-camada-gold-diaria.md)). São 9.343 dias, sem buraco no calendário.

Três decisões do PO a definem:

**1. Onde.** Vitória, Serra, Vila Velha e Cariacica, os quatro municípios com estação. Incluir outros aumentaria as internações, mas sem saber que ar aquelas pessoas respiravam.

**2. Quem.** Na análise, só as internações não eletivas (capítulo 4). Na série, são 144.276 respiratórias e 157.336 circulatórias; as 76.926 eletivas ficam em colunas separadas.

**3. Como resumir o dia.** Primeiro a média de cada estação, só se ela tiver pelo menos **16 das 24 horas** válidas; depois, a média entre as estações. Uma estação que só funcionou de madrugada não representa o dia.

Cada poluente é resumido como a norma pede: média de 24 horas para as partículas e o SO₂, maior hora do dia para o NO₂ e maior média de 8 horas para O₃ e CO.

### Quanto dado há

| Poluente | Dias com dado, de 9.343 | Estações por dia, em média |
|---|---:|---:|
| CO | 9.342 | 4,4 |
| SO₂ | 9.340 | 4,9 |
| NO₂ | 9.328 | 4,8 |
| O₃ | 9.194 | 3,2 |
| MP10 | 9.008 | 6,2 |
| PTS | 7.087 | 4,9 |
| MP2,5 | 3.841 | 2,9 |

Medido na carga de 25/12/2026.

### A defasagem pronta

Uma segunda visão, a `ar.vw_gold_defasagem`, traz para cada dia o valor do poluente **de 0 a 7 dias antes**. A defasagem conta dias do **calendário**, e não linhas: se faltar um dia, o valor fica vazio, em vez de escorregar para o dia vizinho. Há um teste só para isso.

## Conferir por outro caminho

As mesmas séries foram calculadas duas vezes: em SQL, no banco, e em Python, por um código independente. Foram 10.068 pares de poluente e dia e 122.166 combinações de dia, causa e faixa etária, **sem nenhuma diferença**. Dois caminhos diferentes dificilmente erram igual.

> **Para fixar.** Num dia, a RGV1 teve 10 horas válidas de MP10, e as outras estações, 24. A média da região usa a RGV1?
>
> *Resposta:* não. Com menos de 16 horas, ela fica fora naquele dia. A coluna com o número de estações mostra que uma faltou.
