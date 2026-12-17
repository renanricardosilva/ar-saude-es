# Inventário das fontes de dados

Onde está cada dado que o projeto usa, em que formato, como obter e o que já foi conferido. Cada afirmação marca se foi **conferida** (com data) ou se vem **segundo a fonte**.

Última revisão: 15/12/2026.

## 1. Visão geral

| Fonte | Papel no projeto | Frequência | Formato | Acesso | Situação |
| :--- | :--- | :--- | :--- | :--- | :--- |
| RAMQAr (rede automática) | Série histórica validada de poluentes e meteorologia | Horária, em arquivos anuais ou semestrais | `.xls`, `.xlsx`, páginas web | Download público no site do IEMA | Planilha RGV 2024 conferida em 15/12/2026 |
| API do IQAr | Dado preliminar da hora corrente | Horária | JSON | API pública, coleta automática | Em operação desde 13/12/2026 |
| RMPS (rede manual de poeira sedimentável) | Deposição de poeira, ocorrências e estações | Mensal | `.xlsx` | Download público no painel do IEMA | Planilha RGV consolidada baixada em 17/11/2026 |
| SIH/SUS | Internações hospitalares (desfecho de saúde) | Mensal | `.dbc` | Transferência de arquivos do DATASUS | A obter (#22) |
| Poeira sedimentável automática | Deposição horária, sem regulamentação | Horária | CSV/TXT | Não publicada | Conector com dados sintéticos |

## 2. RAMQAr: arquivos por região e ano

Página de origem: [Dados de monitoramento automático](https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/automatica), segundo a versão da página consultada em 18/11/2026 ("Atualizado em 06.07.2026"). A página diz que os dados são horários, "medidos e validados nas estações" e "sujeitos a alteração", e que as coordenadas estão em UTM, SIRGAS 2000.

### Grande Vitória (RGV)

| Anos | Formato | Observação |
| :--- | :--- | :--- |
| 2001 a 2017 | `.xls` | Um arquivo por ano, em `media/CQAI/Relatorios_diarios_anuais/` |
| 2018 e 2019 | Página web | Não há arquivo: os dados estão em páginas HTML (`mensal` e `mensal-2`) |
| 2020 a 2024 | `.xlsx` | Um arquivo por ano, com nomes e pastas diferentes a cada ano |
| 2025 | `.xlsx` | Dividido em dois semestres (01/01 a 30/06 e 01/07 a 31/12) |
| 2026 | `.xlsx` | Parcial, de 01/01 a 31/10 |

As estações RGV7 e RGV10 estão desativadas, segundo a página.

### Sul (Anchieta e Guarapari)

| Anos | Formato | Observação |
| :--- | :--- | :--- |
| 2011 a 2026 | `.xlsx` | Rede operada pela Samarco, segundo a página |

Armadilhas da página:
- a célula de **2023** traz, além do arquivo do ano, um link sem rótulo para `RAMQArSul_2019.xlsx`;
- a célula de **2015** traz também um link para `RAMQArSul_2011[1].xlsx`;
- o arquivo de **2019** existe em dois endereços diferentes.

### Norte (Linhares)

| Anos | Formato | Observação |
| :--- | :--- | :--- |
| 2018 a 2022 | `.xlsx` | Um arquivo por ano |
| 2023 | `.xlsx` | Pelo nome, cobre só de 01/01 a 31/03/2023 |

### Estrutura da planilha RGV 2024 (conferida em 15/12/2026)

- Arquivo local: `data/bronze/ramqar/rgv_2024.xlsx`, uma única aba (`Sheet`), sem legenda.
- 8 linhas de cabeçalho e 8.774 linhas de dados horários.
- 281 colunas: data e hora mais 140 pares (valor, flag). A unidade vem no rótulo do valor, por exemplo `Valor [µg/m³]`.
- Horários carimbados no minuto :30 (01/01/2024 10:30, 11:30, …), sem duplicatas nem buracos internos. A série começa em 01/01 às 10:30: faltam as 10 primeiras horas do ano (conferido em 17/12/2026). A interpretação do carimbo está no [ADR 0003](decisoes/0003-contrato-da-silver-e-horario.md).

## 3. Flags de validação

### Legenda

A legenda dos códigos **não está publicada** no site do IEMA: a página de dados não traz códigos, e o Relatório Anual da Qualidade do Ar 2024 não tem legenda nem glossário com eles (conferido em 15/12/2026).

A legenda usada pelo projeto foi **enviada pelo IEMA ao autor em outubro de 2024**, como planilha. Ela está versionada em [`data/referencia/flags_ramqar.csv`](../data/referencia/flags_ramqar.csv), com o original fora do Git em `data/bronze/referencia/flags.xlsx` (SHA-256 `03215ac9801bee9ec3dbc36ae470de649542eeae44662b15d5289481cb069165`).

São 31 códigos em três classes (coluna `validacao`):

| Classe | Códigos |
| :--- | :--- |
| **V** (válido) | VO, VA, VQ, VE, VI, VM, VU, VC, VR, XX |
| **I** (inválido) | IG, IN, II, !, IF, IO, IC, I%, IL, IE, IS, IU, IM, IP, ID, IT, IR |
| **?** (suspeito) | ?S, ?E, ?G, ?U |

Cuidados para o código: há códigos com `?`, `!` e `%`, que precisam ser tratados como texto literal (sem expressão regular nem curinga).

### O que aparece nos dados (RGV 2024, conferido em 15/12/2026)

| Flag | Classe | Valores numéricos | Sem valor |
| :--- | :--- | ---: | ---: |
| *(em branco)* | não consta da legenda | 890.470 | 171.797 |
| IF | I | 6.667 | 59.113 |
| ID | I | 6 | 56.533 |
| IP | I | 143 | 14.332 |
| IT | I | 3.242 | 6.342 |
| VU | V | 6.374 | 0 |
| VR | V | 3.999 | 0 |
| IU | I | 3.409 | 1 |
| IC | I | 932 | 2.182 |
| IE | I | 1.845 | 0 |
| IR | I | 973 | 0 |

- Todos os 10 códigos presentes nos dados constam da legenda. Nenhum código suspeito (`?`) aparece em 2024.
- **Flag em branco:** não está na legenda. Nos 890.470 valores com flag em branco não há nenhum negativo nem o valor 99999; por isso o projeto trata o branco como "válido, sem marcação". **Decisão do PO (15/12/2026):** a planilha é a publicação oficial do IEMA, e os valores sem flag são aceitos como válidos; casos suspeitos que aparecerem na análise serão investigados junto ao IEMA.
- **Valores inválidos carregam número:** mais de 23 mil valores numéricos estão marcados com flags inválidas, e todos os negativos e os 99999 da planilha estão sob essas flags. Sem filtro, eles entrariam nas médias.
- A regra de validade do projeto está no [ADR 0002](decisoes/0002-regra-de-validade-dos-dados.md).

### Critérios de representatividade do IEMA

Segundo o Relatório Anual da Qualidade do Ar 2024 (seção 4.3, Tabela 11):

| Média | Critério |
| :--- | :--- |
| Horária | 75% de dados válidos na hora |
| 24 horas | 2/3 das médias horárias válidas |
| Mensal | 2/3 das médias diárias válidas |
| Anual | 1/2 das médias de 24 horas válidas em cada quadrimestre (jan–abr, mai–ago, set–dez) |

O relatório usa nas análises só resultados horários e de 24 horas válidos e representativos.

## 4. API do IQAr

- Endpoint: `https://qualidadedoarapi.es.gov.br/api/mapa` (GET, JSON, a mesma API do mapa do IEMA).
- Traz só a hora corrente e um único poluente por estação (o que define o índice). Dado preliminar.
- `DataHora` vem sem fuso, no horário local, e marca o fim da hora medida (inferido em 17/12/2026; ver o [ADR 0003](decisoes/0003-contrato-da-silver-e-horario.md)).
- Pode trazer concentrações negativas, sem flag (por exemplo, −0,99 µg/m³ de MP10 na estação 12, em 17/12/2026).
- Coleta automática descrita no [README](../README.md#coleta-horária-do-iqar) e no [ADR 0004](decisoes/0004-gatilho-externo-da-coleta-iqar.md).

**Lacuna de coleta:** até o gatilho externo assumir (15/12/2026, às 15:15), a coleta dependeu do agendador do GitHub, que quase não disparou. Entre 13/12 e 15/12, a branch `dados-iqar` tem só 5 coletas (horário de Brasília): duas manuais na implantação (13/12 às 11:29 e 11:58), duas agendadas (14/12 às 11:09 e 15/12 às 08:29) e o teste do gatilho externo (15/12 às 15:07). A partir de 15/12, às 15:15, o gatilho externo assumiu.

## 5. RMPS (rede manual de poeira sedimentável)

- Página: [Monitoramento manual](https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/manual_grafico) → painel da região → ícone de download do painel.
- Arquivo local: `data/bronze/rmps/rmps_rgv_consolidado.xlsx`, com 4 abas (série histórica, ocorrências, localização das estações e legenda de cores).
- A qualidade de cada medição está codificada na **cor da célula**, o que exige leitura de formatação (`openpyxl`), e não só de valores (#20).

## 6. SIH/SUS (internações hospitalares)

- Origem: serviço de Transferência de Arquivos do DATASUS, sistema SIHSUS, arquivos **RD** (AIH reduzida), um por UF e mês (`RDESaamm.dbc`).
- Pasta no FTP, segundo a documentação de pacotes de terceiros: `ftp://ftp.datasus.gov.br/dissemin/publicos/SIHSUS/200801_/Dados/`. A confirmar ao baixar (#22).
- Formato `.dbc`: DBF compactado, que precisa de descompactação específica.
- Recorte previsto: CID-10 J00–J99 (respiratórias) e I00–I99 (circulatórias), município de residência.

## 7. Poeira sedimentável automática

Os dados horários chegam ao IEMA, mas não são publicados. O conector será construído e testado com dados sintéticos; a publicação depende de pedido de acesso à informação.
