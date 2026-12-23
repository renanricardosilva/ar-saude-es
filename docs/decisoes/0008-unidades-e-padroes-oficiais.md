# ADR 0008: Unidades e padrões oficiais de qualidade do ar

- **Status:** Aceito
- **Data:** 23/12/2026
- **Decisão de:** Renan Ricardo Silva (PO)
- **Issue:** #38

## Contexto

As planilhas da RAMQAr mudam de unidade: o CO vem em µg/m³ até o 1º semestre de 2025, só em ppm no 2º semestre de 2025 e nas duas em 2026; a RGV9 traz SO₂ e NOx em ppb e em µg/m³. Era preciso escolher uma unidade por poluente.

O PO definiu a regra: **as unidades e os limites são os oficiais**, da Resolução Conama 506/2024 e da política estadual (Lei 12.059/2024 e Decreto 6.076-R/2025), e **os painéis devem sinalizar os limites vigentes**.

O que as normas dizem (consultadas em 23/12/2026):

- **Unidades:** µg/m³ para os poluentes em geral e **ppm para o CO**, tanto na [Conama 506/2024](https://www.normasbrasil.com.br/norma/resolucao-506-2024_467326.html) (art. 3º, § 4º) quanto no [Decreto 6.076-R/2025](https://www.normasbrasil.com.br/norma/decreto-6076-2025-es_479548.html) (art. 4º, § 3º). Poeira sedimentável em g/m² por período.
- **Condições de referência:** 25 °C e 760 mmHg.
- **Padrões:** o estado adota os da Conama e acrescenta PTS (parâmetro auxiliar) e poeira sedimentável (PS).
- **Etapas:** PI-2 desde 01/01/2025, PI-3 em 2033, PI-4 em 2044; o padrão final não tem data. CO, PTS e chumbo seguem o padrão final desde a publicação.

## Decisão

1. **CO em ppm na série inteira**, de 2001 em diante. Os demais poluentes ficam em µg/m³.
2. **Planilhas com `Flag` (até jun/2025):** converter o CO de µg/m³ para ppm, dividindo por **1.145,6** (1 ppm a 25 °C e 760 mmHg). A cópia em ppm do 1º semestre de 2025 não serve: é calculada e perde as flags de dado inválido.
3. **Planilhas novas (desde jul/2025):** usar a coluna `CO_ppm`, publicada. A coluna em µg/m³ de 2026 é descartada, porque tem erros de escala (abaixo).
4. **RGV9:** usar as colunas em µg/m³, já publicadas. Pela razão entre as colunas, o IEMA usa 2,62 para SO₂, 1,88 para NO₂ e 1,23 para NO, os fatores a 25 °C.
5. **`valor_bruto` do CO também fica em ppm**; o original em µg/m³ continua na bronze. As sentinelas (99999 e −9999) não são convertidas.
6. **Tabela de padrões** em [`data/referencia/padroes_qualidade_ar.csv`](../../data/referencia/padroes_qualidade_ar.csv): norma, parâmetro, média, estatística, etapa, valor, unidade e vigência. A gold e os painéis leem os limites dela, pela data da medição, em vez de repetir números no código.
7. **Regra para os painéis:** todo gráfico de concentração de um poluente com padrão mostra o limite vigente, com a norma, a etapa e o período de média. O limite só é comparado com a média correspondente (por exemplo, MP10 de 24 horas com a média de 24 horas, nunca com o valor horário).

### Limites vigentes em 23/12/2026

| Poluente | Média | Limite | Norma |
| :--- | :--- | ---: | :--- |
| MP10 | 24 horas / anual | 100 / 35 µg/m³ | Conama, PI-2 |
| MP2,5 | 24 horas / anual | 50 / 17 µg/m³ | Conama, PI-2 |
| SO₂ | 24 horas / anual | 50 / 30 µg/m³ | Conama, PI-2 |
| NO₂ | 1 hora / anual | 240 / 50 µg/m³ | Conama, PI-2 |
| O₃ | 8 horas | 130 µg/m³ | Conama, PI-2 |
| CO | 8 horas | 9 ppm | Conama, final |
| PTS | 24 horas / anual (geométrica) | 170 / 63 µg/m³ | Estado, PI-2 (Conama: 240 / 80) |
| Poeira sedimentável | 30 dias | 10 g/m² | Estado, PI-2 |

Os números do Anexo I da Conama foram conferidos na Tabela 5 do [relatório anual do MMA de 2025](https://www.gov.br/mma/pt-br/centrais-de-conteudo/publicacoes/qualidade-ambiental-e-meio-ambiente-urbano/relatorio-anual-qualidade-do-ar-2025.pdf), porque a cópia da resolução consultada não traz a tabela. Os do estado vêm de uma cópia do decreto; o texto por extenso de alguns valores do PTS anual não bate com os algarismos, e valem aqui os algarismos.

### Níveis de episódio crítico (Conama 518/2026)

A [Conama 518/2026](https://www.lex.com.br/resolucao-conama-no-518-de-6-de-novembro-de-2026/), em vigor desde 12/11/2026, revogou a Conama 491/2018 e fixou novos níveis. Estão em [`data/referencia/niveis_episodios_criticos.csv`](../../data/referencia/niveis_episodios_criticos.csv), transcritos do Anexo I, cuja imagem o PO forneceu em 23/12/2026:

| Nível | MP10 (24 h) | MP2,5 (24 h) | O₃ (8 h) | CO (8 h) | NO₂ (1 h) | SO₂ (24 h) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Atenção | 100 | 50 | 130 | 11 ppm | 260 | 125 |
| Alerta | 200 | 105 | 190 | 13 ppm | 600 | 200 |
| Emergência | 300 | 150 | 250 | 17 ppm | 1.000 | 315 |

Em µg/m³, menos o CO. Dois cuidados para os painéis:

- **Passar do valor não é o mesmo que haver um episódio declarado.** A declaração cabe ao órgão ambiental e depende também da previsão de permanência das emissões e de tempo desfavorável à dispersão nas 24 horas seguintes. O painel deve dizer "acima do valor de atenção", nunca "estado de atenção", sem a declaração oficial.
- **Para MP10, MP2,5 e O₃, a atenção coincide com o padrão vigente (PI-2)**; para NO₂ e SO₂, é igual ao antigo PI-1; para o CO, fica acima do padrão. Nos três primeiros, uma linha só representa os dois limites.

**Fora das tabelas:** os padrões anteriores a jul/2024 e os níveis críticos anteriores a 12/11/2026.

## Erros de escala do CO em µg/m³ (planilha de 01/01 a 31/10/2026)

| Estação | Período | Razão µg/m³ ÷ ppm | Esperado |
| :--- | :--- | ---: | ---: |
| RGV4 (Enseada do Suá) | fim de ago a 31/10 (cerca de 1.350 horas) | 11.456 | 1.145,6 |
| RGV1, RGV6 e RGV8 | 02 a 04/09 (84 horas) | 1,1456 | 1.145,6 |

A coluna em ppm é contínua nesses períodos (na RGV4, mediana mensal de 0,18 a 0,35 ppm em 2026), então o erro está na coluna convertida. **A informar ao IEMA.**

## Consequências

- O banco precisa de uma migração, uma única vez: [`sql/02_co_em_ppm.sql`](../../sql/02_co_em_ppm.sql) converte os valores e a unidade da `dim_variavel`. Sem ela, a carga para com aviso. No banco do PO (23/12/2026), converteu 978.853 linhas; em 2005, 2007, 2024 e 2026, contagem, soma e máximo do CO ficaram iguais aos da silver.
- Quem compara com relatórios antigos em µg/m³ precisa multiplicar por 1.145,6.
- Quando mudar a etapa ou a norma, muda-se a tabela, não o código.
