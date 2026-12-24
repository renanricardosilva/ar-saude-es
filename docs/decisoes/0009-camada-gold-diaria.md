# ADR 0009: Camada gold com as séries diárias

- **Status:** Aceito
- **Data:** 23/12/2026
- **Decisões de:** Renan Ricardo Silva (PO): municípios, eletivas e cálculo da poluição do dia
- **Issue:** #23

## Contexto

A análise precisa de uma linha por dia, com a poluição e as internações da Grande Vitória lado a lado, sem buracos no calendário. Os painéis precisam das mesmas séries com o limite vigente (ADR 0008).

## Decisões do PO

1. **Municípios:** Vitória, Serra, Vila Velha e Cariacica, os quatro com estação. Viana, Guarapari e Fundão somariam 16% de internações não eletivas, mas a rede da Grande Vitória não mede lá.
2. **Eletivas em séries separadas; a análise usa as não eletivas.** Nos quatro municípios, sábado e domingo concentram 6% e 5% das eletivas da semana, contra 18% a 21% de segunda a quinta: elas seguem a agenda do hospital. Entre as não eletivas, a variação é de 11% e 12% para 15% a 16%.
3. **Poluição do dia:** valor por estação, só com pelo menos 2/3 das horas válidas (16 de 24), e depois a média entre as estações. Os 2/3 são o critério de média diária do [relatório anual do MMA de 2025](https://www.gov.br/mma/pt-br/centrais-de-conteudo/publicacoes/qualidade-ambiental-e-meio-ambiente-urbano/relatorio-anual-qualidade-do-ar-2025.pdf) (Tabela 4).

## Decisões técnicas

- **Onde:** visões no PostgreSQL, esquema `ar`, montadas por `python -m src.database.gold`. As internações entram já contadas por dia; a linha individual, com número de AIH, não vai para o banco compartilhado.
- **Média de cada poluente:** a do padrão. MP10, MP2,5, PTS e SO₂, média de 24 horas; NO₂, maior média de 1 hora; O₃ e CO, maior média móvel de 8 horas.
- **Janela de 8 horas:** exige 6 horas válidas (3/4) e pertence ao dia da sua última hora. **É uma escolha do projeto**: a fonte consultada não traz critério para a média de 8 horas.
- **Dia:** local, UTC−3 fixo (ADR 0003).
- **Limite:** o vigente na data da medição; havendo dois (PTS), o mais restritivo. Antes de 09/07/2024 fica nulo, porque os padrões anteriores não estão cadastrados.
- **O limite vale por estação.** A média regional serve à análise de saúde e traz quantas estações passaram do limite; não se compara a média regional com o padrão.
- **Precipitação e direção do vento** ficam fora: a soma de um dia incompleto subestima a chuva, e a direção pede média circular.

| Objeto | Uma linha por |
| :--- | :--- |
| `mv_gold_dia` | dia: internações e poluentes lado a lado, com o número de estações de cada um |
| `vw_gold_defasagem` | poluente e dia, com o valor de 0 a 7 dias antes |
| `vw_gold_internacao_dia` | dia, causa e faixa etária, com zeros |
| `mv_gold_ar_regional_dia` | dia e poluente, média da Grande Vitória |
| `vw_gold_ar_estacao_dia` | dia, poluente e estação, com o limite vigente |

## Conferência (23/12/2026)

Com as medições de 2024 a out/2026 e todas as internações, num banco de teste, as séries foram recalculadas em pandas, por um caminho independente do SQL: 10.068 pares de poluente e dia e 122.166 combinações de dia, causa e faixa, **sem nenhuma diferença**. De 01/01/2008 a 31/07/2026 são 6.787 dias e 274.523 internações: 98.172 respiratórias e 122.698 circulatórias não eletivas, e 53.653 eletivas.

## Limites

- **O conjunto de estações muda** ao longo dos anos, e a média regional muda com ele. As colunas `*_estacoes` mostram quantas entraram; o PTS tem uma só em 2025 e 2026.
- **Ultrapassagem aqui é um cálculo do projeto**, não uma declaração oficial do IEMA.
- **Contagens pequenas por faixa:** de 10 a 39 anos há menos de uma internação respiratória por dia em cada faixa. A análise deve agrupar.
- **O hospital que sai da base em 2013** (ADR 0007) afeta sobretudo as eletivas.
