# 3. Os limites oficiais

## O que é um padrão de qualidade do ar

É a concentração que a norma aceita, **num certo período de média**. As duas partes são inseparáveis: "100 µg/m³ de MP10" não diz nada; "100 µg/m³ de MP10 em média de 24 horas" é um padrão.

Os padrões vêm de duas normas ([ADR 0008](../decisoes/0008-unidades-e-padroes-oficiais.md)):

- **Conama 506/2024**, nacional;
- **Decreto Estadual 6.076-R/2025**, que adota os da Conama e acrescenta partículas totais (PTS) e poeira sedimentável.

## Um limite que aperta com o tempo

A norma prevê **padrões intermediários (PI)**, cada vez mais exigentes, até o **padrão final (PF)**. O PI-2 vale desde 01/01/2025, o PI-3 começa em 2033 e o PI-4, em 2044. O padrão final ainda não tem data.

| Poluente | Média | Limite vigente |
|---|---|---:|
| MP10 | 24 horas / anual | 100 / 35 µg/m³ |
| MP2,5 | 24 horas / anual | 50 / 17 µg/m³ |
| SO₂ | 24 horas / anual | 50 / 30 µg/m³ |
| NO₂ | 1 hora / anual | 240 / 50 µg/m³ |
| O₃ | 8 horas | 130 µg/m³ |
| CO | 8 horas | 9 ppm |
| PTS | 24 horas / anual | 170 / 63 µg/m³ (norma estadual) |
| Poeira sedimentável | 30 dias | 10 g/m² (norma estadual) |

Vigentes em 28/12/2026. Quando há dois limites, como no PTS, vale o mais restritivo.

Esses números **não ficam no código**. Estão numa tabela de referência, [`padroes_qualidade_ar.csv`](../../data/referencia/padroes_qualidade_ar.csv), com a norma e as datas de vigência. Cada medição é comparada com o limite **do seu próprio dia**. Quando a etapa mudar, em 2033, a virada já está escrita.

## Três regras para comparar sem errar

1. **Média com média.** Um valor horário de MP10 acima de 100 não ultrapassa nada: o limite é da média de 24 horas.
2. **O limite vale por estação.** A média das estações serve para a análise de saúde, e não para dizer se a norma foi cumprida. Uma estação ruim some na média das boas.
3. **Todo painel mostra o limite vigente**, com a norma, a etapa e o período. É uma regra do PO para tudo o que o projeto publicar.

De 09/07/2024, quando os limites cadastrados começam, a 31/07/2026, o projeto contou **10 ultrapassagens** na Grande Vitória, somando os dias de cada estação: 6 de MP10, 3 de NO₂ e 1 de MP2,5. É um **cálculo do projeto**, e não uma declaração do IEMA.

## Padrão não é episódio crítico

A **Conama 518/2026**, em vigor desde 12/11/2026, fixa os níveis de **atenção, alerta e emergência**. Eles são outra coisa: tratam de situações agudas.

Passar do valor de atenção **não é o mesmo que haver um episódio de atenção**. A declaração cabe ao órgão ambiental e depende também da previsão do tempo e das emissões para as horas seguintes. Por isso, o projeto escreve "acima do valor de atenção", e nunca "estado de atenção".

> **Para fixar.** A média de MP10 da Grande Vitória num dia foi de 60 µg/m³. O limite foi respeitado?
>
> *Resposta:* não dá para saber. Uma estação pode ter passado de 100 enquanto as outras ficaram em 50. O limite se confere estação por estação.
