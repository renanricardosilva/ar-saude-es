# ADR 0002: Regra de validade dos dados da RAMQAr

- **Status:** Aceito
- **Data:** 16/12/2026
- **Decisões de:** Renan Ricardo Silva (PO)
- **Issue:** #16
- **Corrige:** a seção de flags do [ADR 0001](0001-arquitetura-medalhao-e-ingestao.md)

## Contexto

Cada medição horária da RAMQAr vem acompanhada de uma flag de validação. O ADR 0001 listou as flags inválidas sem fonte, com significados errados (por exemplo, IF como "invalidação por falha", quando a legenda oficial diz "instrumento com defeito"), e deixou IE e IR de fora.

A legenda oficial foi localizada no #15 ([inventário de fontes](../fontes.md#3-flags-de-validação)): é uma planilha enviada pelo IEMA em outubro de 2024, versionada em [`data/referencia/flags_ramqar.csv`](../../data/referencia/flags_ramqar.csv). Ela traz 31 códigos em três classes: **V** (válido), **I** (inválido) e **?** (suspeito).

Na planilha RGV 2024 (conferida em 15/12/2026):

- os 10 códigos presentes constam da legenda, e nenhum suspeito aparece;
- a flag em branco, que não está na legenda, acompanha 890.470 valores, sem nenhum negativo nem o valor 99999;
- mais de 23 mil valores numéricos estão sob flags inválidas, e todos os negativos e os 99999 estão sob essas flags.

## Decisão

### 1. A legenda é a fonte única da regra

O código lê a classe de cada flag de `data/referencia/flags_ramqar.csv`. Nenhuma lista de códigos fica escrita no código. Se o IEMA mudar a legenda, muda-se o CSV, num PR. As flags são comparadas como texto literal, sem espaços nas pontas, porque há códigos com `?`, `!` e `%`.

### 2. Colunas na camada silver

| Coluna | Conteúdo |
| :--- | :--- |
| `valor_bruto` | O número como veio da planilha, sempre preservado |
| `flag` | O código como veio, sem espaços nas pontas; vazio quando em branco |
| `classe_flag` | `V`, `I` ou `?`, segundo a legenda; `V` quando a flag está em branco |
| `valor_validado` | O valor que as análises usam; vazio quando a medição não é válida |
| `censurado` | Verdadeiro para VA e VO; o sentido da censura vem da própria flag |

### 3. Regras

| Situação | `classe_flag` | `valor_validado` | `censurado` | Decisão |
| :--- | :--- | :--- | :--- | :--- |
| Flag em branco, com número | V | o valor | não | PO, 15/12 |
| Flag da classe V (exceto VA e VO) | V | o valor | não | legenda |
| **VA** (abaixo do limite de detecção) ou **VO** (acima do range) | V | o valor | **sim** | PO, 16/12 |
| Flag da classe I | I | vazio | não | legenda |
| Flag da classe **?** (suspeita) | ? | vazio | não | PO, 16/12 |
| Flag que não consta da legenda | vazio | vazio | não | técnica |
| Valor 99999, qualquer que seja a flag | (a da flag) | vazio | não | técnica |
| Sem valor | (a da flag) | vazio | não | técnica |

Detalhes:

- **Suspeitas são provisórias.** Segundo o PO, a flag `?` só aparece nos primeiros dias ou meses depois da medição: a equipe do IEMA investiga e troca por uma flag definitiva. Por isso o valor bruto fica guardado para uma possível reanálise, e, quando o IEMA publicar a planilha com a flag definitiva, a nova versão do arquivo prevalece na carga.
- **Censurados não são o valor real.** VA e VO são válidos pela legenda, mas o número registrado é um limite, não a concentração verdadeira. A marcação impede que entrem nas médias como medição exata; o tratamento estatístico (por exemplo, substituir pela metade do limite de detecção) será decidido na etapa de análise de saúde.
- **Flag desconhecida** é tratada como inválida, e a carga registra um alerta com o código, para que a legenda seja atualizada.
- **Valor 99999** é sentinela de ausência. Em 2024, só aparece sob flags inválidas; a regra vale para qualquer flag, por segurança.
- **Valores negativos sob flag válida** não foram observados em 2024. Se aparecerem, serão investigados junto ao IEMA, sem regra automática.

### 4. Parâmetros excluídos

Os parâmetros da categoria **Controle Operacional** (linha 3 do cabeçalho) não entram na silver. Em 2024, a categoria tem só a **Temperatura Interna** (`Ar Interno`, 9 colunas, uma por estação): é a temperatura do abrigo dos equipamentos, um controle de funcionamento, e não uma medição ambiental. A regra é pela categoria, e não pelo nome, para cobrir parâmetros de controle que venham a aparecer.

### 5. API do IQAr

Nas respostas da API, estações com `DataHora` igual a `0001-01-01` não têm medição na hora: o registro é mantido na bronze, mas não gera linha com valor na silver.

## Alternativas consideradas

| Alternativa | Por que não |
| :--- | :--- |
| Manter a lista de códigos inválidos do ADR 0001 | Sem fonte, com significados errados e incompleta (sem IE e IR). |
| Descartar as linhas inválidas | Impede a auditoria: os números sob flags inválidas só foram encontrados porque estavam preservados. |
| Tratar suspeitas como válidas ou descartá-las | São provisórias; a classe própria guarda o dado até a flag definitiva. |
| Usar VA e VO como valores comuns | Puxaria as médias para um valor que não é a concentração real. |

## Consequências

- As análises usam só `valor_validado`; auditorias e reanálises usam `valor_bruto`, `flag` e `classe_flag`.
- O leitor da RAMQAr (#18) precisa de testes para cada linha da tabela de regras.
- Agregações (médias diárias, mensais e anuais) seguirão os critérios de representatividade do IEMA ([inventário](../fontes.md#critérios-de-representatividade-do-iema)), a definir no contrato da camada silver (ADR 0003, #17) ou na camada gold.
