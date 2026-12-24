# ADR 0010: Silver da rede manual de poeira sedimentável (RMPS)

- **Status:** Aceito
- **Data:** 24/12/2026
- **Decisões de:** Renan Ricardo Silva (PO): medições com interferência e pontos desativados
- **Issue:** #20

## Contexto

A planilha consolidada do IEMA (`rmps_rgv_consolidado.xlsx`, baixada em 17/11/2026; em 24/12/2026 o mês mais recente publicado continuava sendo setembro) traz a deposição mensal em 15 pontos da Grande Vitória, de jan/2009 a set/2026, com 2.061 valores a partir de abr/2009. A situação de cada medição está na **cor da célula**, e o motivo, na aba de ocorrências.

## Decisões do PO

1. **Medições com interferência** (obras ou área não pavimentada) ficam válidas e marcadas, como o IEMA as publica. Painéis e análises mostram os dois números: com todas as medições e só com as sem interferência.
2. **Data de fim dos pontos desativados** = último mês com valor:

| Ponto | Fim | Evidência |
| :--- | :--- | :--- |
| PMPS13, Praia do Canto | 2025-03 | Ocorrência "Ponto de monitoramento desativado" em abr/2025 |
| PMPS14, Carapebus | 2025-05 | A mesma ocorrência, em jun/2025 |
| PMPS7, Vila Velha Centro | 2022-10 | Valores param nesse mês; desativação confirmada pelo PO em 24/12/2026 |
| PMPS12, Jardim da Penha | 2022-03 | Valores param nesse mês; desativação confirmada pelo PO em 24/12/2026 |
| PMPS_BC, Banca Cultura (Centro) | 2013-01 | Valores param nesse mês; desativação confirmada pelo PO em 24/12/2026 |

## Decisões técnicas

- **Cores lidas da legenda da própria planilha.** Uma cor, um texto de legenda ou um ponto desconhecido para a leitura, em vez de passar em branco.
- **Segundo amarelo:** 40 células, quase todas da Enseada do Suá (2015 a 2020), usam um tom que não está na legenda. Nas 40, a ocorrência do mês é de obras; a marca é `obras`.
- **Ocorrências ligadas pelo mês, não pela data.** Na aba, parte das datas foge do dia 1º (02/01/2015, 11/05/2021). Pela data exata, 59 ocorrências se perderiam; pelo mês, todas as 2.390 linhas casam.
- **Cor e texto se completam:** 8 células sem cor têm ocorrência de obras ou de área não pavimentada. `obras` e `area_nao_pavimentada` valem pela cor **ou** pelo texto; `marca` guarda só a cor.
- **Abaixo do limite de quantificação:** 9 valores de jan e fev/2023, entre 1,00 e 1,04. Ficam com `censurado` verdadeiro: o valor real é menor ou igual ao publicado.
- **Identificação própria (`PMPS1` a `PMPS14` e `PMPS_BC`).** A planilha chama os pontos de "RGV", mas a numeração não é a da RAMQAr a partir do 9: aqui, o 9 é a Ilha do Boi; lá, é a Cidade Continental. A coluna `estacao_ramqar` da referência liga os pontos a menos de 100 m de uma estação automática.

### Contrato

Parquet em `data/silver/deposicao_mensal/rmps.parquet`, uma linha por ponto e mês com valor, marca ou ocorrência. Pontos em [`data/referencia/pontos_rmps.csv`](../../data/referencia/pontos_rmps.csv).

| Coluna | Conteúdo |
| :--- | :--- |
| `fonte`, `id_ponto`, `mes` | `rmps`, ponto e primeiro dia do mês |
| `valor`, `unidade` | Deposição em g/m²/30 dias; nulo quando a amostra se perdeu |
| `marca` | Cor da célula: `obras`, `abaixo_lq`, `area_nao_pavimentada` ou `outros` |
| `censurado` | Abaixo do limite de quantificação |
| `obras`, `area_nao_pavimentada` | Interferência, pela cor ou pelo texto |
| `ocorrencia` | Texto do IEMA |
| `arquivo_origem`, `carregado_em` | Rastreabilidade |

## Limites

- **Meses sem valor em quase todos os pontos:** set a dez/2013, jul/2016 a mar/2017 e mai e jun/2023. A planilha não diz o motivo.
- A planilha diz que a rede começa em 2000, mas os valores publicados começam em abr/2009.
- **Limite estadual** (ADR 0008): 10 g/m² em 30 dias, desde 12/06/2025. De jul/2025 a set/2026, 17 das 142 medições passam de 10, 9 delas sem interferência marcada. É um cálculo do projeto, não uma declaração oficial.
