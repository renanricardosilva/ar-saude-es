# ADR 0003: Contrato da camada silver e convenção de horário

- **Status:** Aceito
- **Data:** 17/12/2026
- **Decisões de:** Renan Ricardo Silva (PO)
- **Issue:** #17
- **Complementa:** o [ADR 0002](0002-regra-de-validade-dos-dados.md), que definiu as colunas de validade

## Contexto

As medições horárias chegam de fontes com convenções diferentes, e a camada silver precisa juntá-las numa única tabela longa, comparável hora a hora.

O que foi conferido em 17/12/2026:

- **Planilha RAMQAr RGV 2024:** a coluna "Data e Hora" carimba as horas no minuto **:30** (01/01/2024 10:30, 11:30, …), de hora em hora, sem duplicatas nem buracos internos. A série começa em 01/01 às 10:30: faltam as 10 primeiras horas do ano (8.774 linhas, contra 8.784 esperadas).
- **API do IQAr:** o campo `DataHora` vem sem fuso. Na coleta de 17/12 às 13:15 (horário de Brasília), as estações da Grande Vitória traziam `13:00` e as do Sul `11:30` ou antes. Logo, o carimbo está no horário local, e o `13:00` das estações da Grande Vitória só pode marcar o **fim** da hora das 12h às 13h, porque já estava publicado às 13:15.
- **API do IQAr, valores:** a API devolve concentrações negativas sem nenhuma flag (por exemplo, −0,99 µg/m³ de MP10 na estação 12, em 17/12).
- **Horário de verão:** o Espírito Santo adotou horário de verão até fevereiro de 2019. Não se sabe ainda se as planilhas antigas usam a hora legal (com horário de verão) ou a hora padrão.

## Decisão

### 1. Tabela longa de medições horárias

Uma linha por estação, parâmetro e hora. Vale para as fontes horárias: RAMQAr, API do IQAr e, no futuro, a poeira sedimentável automática. A RMPS (mensal) e o SIH/SUS (internações) terão tabelas próprias, porque não são medições horárias.

| Coluna | Tipo | Conteúdo |
| :--- | :--- | :--- |
| `fonte` | texto | `ramqar`, `iqar_api` (e, no futuro, `poeira_auto`) |
| `origem` | texto | `validado` (RAMQAr) ou `preliminar` (API do IQAr) |
| `id_estacao` | texto | Código padronizado da estação, por exemplo `RGV1` |
| `parametro` | texto | Código padronizado do parâmetro, por exemplo `MP10` |
| `unidade` | texto | Unidade oficial do parâmetro (ADR 0008): `µg/m³` para os poluentes, `ppm` para o CO |
| `hora_inicio_utc` | data e hora com fuso | Início do intervalo de uma hora, em UTC |
| `data_local` | data | Data de `hora_inicio_utc` em UTC−3 |
| `valor_bruto` | número | ADR 0002 |
| `flag` | texto | ADR 0002 |
| `classe_flag` | texto | ADR 0002 |
| `valor_validado` | número | ADR 0002 |
| `censurado` | lógico | ADR 0002 |
| `arquivo_origem` | texto | Arquivo da bronze de onde a linha veio |
| `carregado_em` | data e hora com fuso | Momento da carga |

- **Chave:** `fonte`, `id_estacao`, `parametro`, `hora_inicio_utc`.
- **Coletas repetidas da API na mesma hora** (o gatilho externo e a reserva do agendador): fica a coleta mais recente.
- **Nova versão de um arquivo da RAMQAr** (por exemplo, quando suspeitas viram flags definitivas): a versão mais recente prevalece, como diz o ADR 0002.
- Os códigos padronizados de estação e de parâmetro ficarão em tabelas de referência em `data/referencia/`, criadas com o leitor da RAMQAr (#18), incluindo a correspondência do `IdEstacao` numérico da API.
- Formato: Parquet, particionado por fonte e ano; a carga no PostgreSQL fica no #19.

### 2. Convenção de horário

| Fonte | Carimbo | Interpretação | `hora_inicio_utc` |
| :--- | :--- | :--- | :--- |
| RAMQAr | `HH:30`, sem fuso | Meio da hora (hipótese) | carimbo − 30 min, convertido de UTC−3 para UTC |
| API do IQAr | `HH:00` ou `HH:30`, sem fuso | Fim da hora (inferido na coleta) | carimbo − 1 h, convertido de UTC−3 para UTC |

- Todo horário é guardado em **UTC**; a conversão parte do horário local das fontes.
- **`data_local`** é a data em **UTC−3 fixo** (hora padrão de Brasília). Nos anos com horário de verão, isso desloca no máximo uma hora em volta da meia-noite, o que é desprezível para cruzar com internações registradas por dia.
- **Planilhas anteriores a 2019:** o leitor (#18) vai procurar horas duplicadas ou faltando nos dias de início e fim do horário de verão. Se houver, a planilha usa a hora legal e a conversão passa a usar o fuso `America/Sao_Paulo`; se não houver, usa UTC−3 fixo. O resultado do teste será registrado no inventário de fontes.

**A convenção da RAMQAr é hipótese.** Há duas formas de confirmá-la:

1. **Pergunta ao IEMA:** o PO vai fazê-la, com resposta esperada só em 2027.
2. **Comparação direta:** quando o IEMA publicar a planilha de novembro e dezembro de 2026, ela vai cobrir horas que também estão na coleta da API. Comparar os valores das mesmas estações e parâmetros mostra qual deslocamento faz as séries coincidirem.

Se a confirmação contrariar a hipótese, muda-se a regra no leitor e recarrega-se a silver a partir da bronze, que é imutável.

#### Evidência: radiação solar (17/12/2026)

Se o carimbo `HH:30` marca o meio da hora, o centro da curva diária de radiação solar global, calculado com os horários convertidos por esta regra, tem de cair perto do meio-dia solar de Vitória (longitude 40,3° O, com a equação do tempo). Com os dados da silver:

| Período | Dias × estações | Desvio do centro da curva em relação ao meio-dia solar (mediana) |
| :--- | ---: | ---: |
| 2010 | 343 | −2 min |
| 2024 | 1.020 | −6 min |
| 20/09 a 19/10/2019 | 28 | +16 min |
| 21/10 a 30/11/2019 | 41 | +12 min |
| mar–abr/2020 | 60 | +8 min |

Se o carimbo marcasse o início da hora, o desvio ficaria perto de +30 min; se marcasse o fim, perto de −30 min. **A hipótese do meio da hora se confirma para as planilhas com carimbo `:30`.** O mesmo teste mostra que não há deslocamento de uma hora em nenhum dos períodos, o que confirma a hora padrão (sem horário de verão). Nuvens à tarde, comuns no litoral, puxam o centro da curva um pouco para a manhã, o que explica desvios negativos pequenos.

#### Formato novo, carimbo `:00` (23/12/2026)

Nas planilhas "Multi-Estação" (desde julho de 2025), o carimbo é `HH:00`. O mesmo teste, com o carimbo tratado como **início** da hora:

| Período | Dias × estações | Desvio do centro da curva em relação ao meio-dia solar (mediana) |
| :--- | ---: | ---: |
| 2º semestre de 2025 | 207 | −4 min |
| jan–out/2026 | 479 | −2 min |
| 1º semestre de 2025 (formato antigo, `:30`), para comparar | 384 | −3 min |

Se o `:00` marcasse o fim da hora, o desvio ficaria perto de −60 min. **O `:00` marca o início da hora**, e `hora_inicio_utc` é o próprio carimbo convertido de UTC−3 para UTC. A API do IQAr continua como hipótese, a confirmar na #35.

#### API do IQAr: o valor é horário (28/12/2026)

A API traz o índice (`Iqa`) e um `Valor`. Como o índice usa médias longas, faltava provar que o valor é da hora, e não já uma média. Com 368 coletas, o índice dividido pela média das 24 horas anteriores do próprio `Valor` é constante: 2,6667 para o MP2,5, 0,8889 para o MP10 e 1,0000 para o SO₂ (faixa "Boa"), com desvio zero na maioria das séries. **O `Valor` é a medição horária**, e o índice é calculado sobre ela. O carimbo como fim da hora continua como hipótese, a confirmar na #35.

### 3. Preliminar e validado

- A silver guarda os dois.
- Nas análises, para cada estação, parâmetro e hora, usa-se o valor **validado** quando existe; o **preliminar** só preenche horas sem dado validado.
- O dado preliminar não tem flag. Por isso, na API, `flag` e `classe_flag` ficam vazios, e **concentrações negativas** ficam com `valor_validado` vazio (valor bruto preservado).
- Registros com `DataHora` igual a `0001-01-01` não geram linha (ADR 0002).

### 4. Completude para agregações

Seguem os critérios de representatividade do IEMA (Relatório Anual da Qualidade do Ar 2024, seção 4.3; ver o [inventário](../fontes.md#critérios-de-representatividade-do-iema)), para que os números do projeto sejam comparáveis aos oficiais:

| Agregação | Critério |
| :--- | :--- |
| Média de 24 horas | Pelo menos 2/3 das horas com valor válido (16 de 24) |
| Média mensal | Pelo menos 2/3 dos dias com média diária válida |
| Média anual | Pelo menos metade das médias diárias válidas em cada quadrimestre (jan–abr, mai–ago, set–dez) |

- Contam como válidas as horas com `valor_validado` preenchido, incluindo os censurados (VA e VO).
- Uma agregação que não cumpre o critério fica vazia, e não é calculada com as horas disponíveis.

## Alternativas consideradas

| Alternativa | Por que não |
| :--- | :--- |
| Guardar o carimbo como vem e decidir depois | Adiaria para o leitor (#18) o problema de juntar fontes com convenções diferentes. |
| Guardar no horário local | O horário de verão até 2019 cria horas repetidas e horas que não existem. |
| Data do dia pelo fuso `America/Sao_Paulo` | Dias de 23 e de 25 horas nos anos com horário de verão; ganho desprezível para dados diários de saúde. |
| Critérios de completude próprios | Os números deixariam de bater com os relatórios oficiais do IEMA. |

## Consequências

- O leitor da RAMQAr (#18) e o da API precisam de testes para a conversão de horário de cada fonte, incluindo a virada do ano em UTC.
- A comparação entre a planilha de novembro e dezembro de 2026 e a coleta da API vira uma tarefa do backlog, para quando o arquivo for publicado.
- Uma correção na convenção custa uma recarga, e não perda de dados.
