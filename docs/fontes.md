# Inventário das fontes de dados

Onde está cada dado que o projeto usa, em que formato, como obter e o que já foi conferido. Cada afirmação marca se foi **conferida** (com data) ou se vem **segundo a fonte**.

Última revisão: 01/01/2027.

## 1. Visão geral

| Fonte | Papel no projeto | Frequência | Formato | Acesso | Situação |
| :--- | :--- | :--- | :--- | :--- | :--- |
| RAMQAr (rede automática) | Série histórica validada de poluentes e meteorologia | Horária, em arquivos anuais ou semestrais | `.xls`, `.xlsx`, páginas web | Download público no site do IEMA | Planilha RGV 2024 conferida em 15/12/2026 |
| API do IQAr | Dado preliminar da hora corrente | Horária | JSON | API pública, coleta automática | Em operação desde 13/12/2026 |
| RMPS (rede manual de poeira sedimentável) | Deposição de poeira, ocorrências e estações | Mensal | `.xlsx` | Download público no painel do IEMA | Planilha RGV consolidada baixada em 17/11/2026 |
| SIH/SUS | Internações hospitalares (desfecho de saúde) | Mensal | `.dbc` | Transferência de arquivos do DATASUS | Obtida: jan/2001 a out/2026 (25/12/2026) |
| Poeira sedimentável automática | Deposição horária, sem regulamentação | Horária | CSV/TXT | Não publicada | Conector com dados sintéticos |

## 2. RAMQAr: arquivos por região e ano

Página de origem: [Dados de monitoramento automático](https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/automatica), segundo a versão da página consultada em 18/11/2026 ("Atualizado em 06.07.2026"). A página diz que os dados são horários, "medidos e validados nas estações" e "sujeitos a alteração", e que as coordenadas estão em UTM, SIRGAS 2000.

### Grande Vitória (RGV)

| Anos | Formato | Observação |
| :--- | :--- | :--- |
| 2001 a 2017 | `.xls` | Um arquivo por ano, em `media/CQAI/Relatorios_diarios_anuais/` |
| 2018 e 2019 | `.xls` | A célula do ano aponta para páginas HTML (`mensal` e `mensal-2`), mas o PO conseguiu os arquivos `.xls` dos dois anos (baixados em 17/12/2026) |
| 2020 a 2024 | `.xlsx` | Um arquivo por ano, com nomes e pastas diferentes a cada ano |
| 2025 | `.xlsx` | Dividido em dois semestres (01/01 a 30/06 e 01/07 a 31/12) |
| 2026 | `.xlsx` | Parcial, de 01/01 a 31/10 |

As estações RGV7 e RGV10 estão desativadas, segundo a página.

**Atualização automática (Grande Vitória):** desde a #67, um workflow diário baixa as planilhas novas ou alteradas direto para o Azure ([ADR 0014](decisoes/0014-planilhas-do-iema-na-nuvem.md)).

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

### Formatos das planilhas da Grande Vitória (conferidos em 17/12/2026)

Os 27 arquivos de 2001 a out/2026 foram baixados pelo PO em 17/12/2026 para `data/bronze/ramqar/rgv/` (424 MB, fora do Git). Cada ano tem um nome de arquivo próprio, e o conteúdo também muda:

| Período | Arquivo | Cabeçalho | Data e hora | Nome da estação | Validação |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2001–2016 | `.xls` | 8 linhas, a partir da 1ª | número serial do Excel, minuto :30 | `RAMQAr 1 - Laranjeiras` | coluna `Flag` |
| 2017–2019 | `.xls` | 8 linhas, a partir da 7ª (5 linhas vazias e um título antes); uma coluna vazia depois da data | serial, :30 | `RAMQAr 1 - Laranjeiras` | `Flag` |
| 2020, 2023, 2024, 1º sem. 2025 | `.xlsx` | 8 linhas, a partir da 1ª | data e hora, :30 | `EMQAr - RGV1 (Laranjeiras)` | `Flag` |
| 2021 | `.xlsx` | 8 linhas; o arquivo declara ter 1 linha (metadado errado) | :30 | `Estação 1 - Laranjeiras` | `Flag` |
| 2022 | `.xlsx` | 8 linhas | :30 | `RAMQAr 2 - Carapina` | `Flag` |
| 2º sem. 2025, 2026 | `.xlsx` | **formato novo** "Multi-Estação", 3 linhas | texto, minuto **:00** | `EMQAr - RGV1 - Laranjeiras` | colunas `Status` |

Todas são lidas por `src/transform/ramqar.py`. Nas planilhas com `Flag` (#18), o cabeçalho é localizado pela primeira célula `Flag`; o formato novo (#38) é reconhecido pelo título. Nada depende do nome do arquivo.

Particularidades do formato novo (conferidas em 23/12/2026, de 01/07/2025 a 31/10/2026):

- **Sem horas faltando:** 4.416 horas em 2025 e 7.296 em 2026, 8 estações. A RGV10 não aparece mais.
- **Unidades:** os nomes e as unidades de cada coluna estão em [`data/referencia/parametros_multiestacao.csv`](../data/referencia/parametros_multiestacao.csv). Em 2025, a direção do vento está rotulada "(Y/N)", mas os valores são graus.
- **CO e RGV9:** colunas repetidas em duas unidades; a escolha e os erros de escala do CO de 2026 estão no [ADR 0008](decisoes/0008-unidades-e-padroes-oficiais.md).
- **Vazio é `-`** no valor e no status (5.475 vezes); não informa nada e fica de fora.
- **Linha fora da hora:** 31/07/2026 às 09:37, descartada com aviso.
- **−9999 com status `VI`** (válido) em um valor de O₃ da RGV1, em 2026: tratado como sentinela, inválido.
- **Status `7`** em um valor de MP10 da RGV5 (05/01/2026 às 12h): fora da legenda, inválido.
- **Negativos pequenos com status válido:** 104, contando todas as colunas (por exemplo, NO de −0,5 µg/m³). Ficam como publicados.
- **Velocidade e direção do vento:** o formato novo não diz se são escalares ou vetoriais. **Hipótese:** escalares.
- **A investigar com o IEMA:** o SO₂ da RGV9 cai de uma mediana mensal de 21 a 22 µg/m³ (out/2025 a mar/2026) para cerca de 5 a partir de abril de 2026. Mantido como publicado, por decisão do PO, que vai apurar.

Particularidades encontradas ao ler os 25 arquivos da família antiga:

- **Estações:** o número é estável (`RAMQAr 1`, `Estação 1` e `RGV1` são a mesma estação). A RGV8 se chamava "Cariacica" e passou a "Vila Capixaba". A RGV10 só aparece a partir de 2023. A RGV11 está na API, mas em nenhuma planilha.
- **Rótulo errado de 2001 a 2016:** "Partículas Inaláveis (< 2.5µm)". Pelo tamanho, é MP2,5; as médias anuais ficam sempre abaixo das de MP10. As colunas só têm dados a partir de 2014.
- **Variações de nome:** "Hidrocarbonetos Não-Metano" e "Partículas Respiráveis (< 2,5µm)". Todas estão em [`data/referencia/parametros_nomes.csv`](../data/referencia/parametros_nomes.csv).
- **"Indíce de Qualidade do Ar"** aparece em um arquivo como coluna: é índice calculado, não medição, e fica de fora.
- **2017 tem blocos repetidos:** as colunas das estações RGV4 e RGV6 aparecem duas vezes, com conteúdo idêntico; o leitor mantém uma cópia.
- **1º semestre de 2025:** o CO aparece em µg/m³ e numa cópia calculada em ppm (flag VC). O leitor usa a de µg/m³, que tem as flags originais, e converte para ppm ([ADR 0008](decisoes/0008-unidades-e-padroes-oficiais.md)).
- **2022:** todas as 17.514 horas de MP2,5 estão com flag IF (instrumento com defeito); não há MP2,5 válido no ano.
- **Fim das estações desativadas:** a RGV7 não tem nenhum valor válido depois de 30/10/2021, embora o relatório anual de 2024 diga que ela foi desativada "durante 2024"; a RGV10 tem valores válidos até 18/03/2025 (conferido no banco em 18/12/2026).
- **Horas faltando:** 2 em 2004 (05/04 às 12h e 17/06 às 16h), 1 em 2019 (20/10 às 00h) e as 10 primeiras de 2024.
- **Horário de verão:** nenhum ano tem hora repetida, e os anos de 2001 a 2018, quando o ES adotava horário de verão, têm o número completo de horas. As planilhas estão em hora padrão. A hora que falta em 20/10/2019 coincide com a regra antiga de início do horário de verão (terceiro domingo de outubro), mas a curva de radiação solar não mostra deslocamento depois dela ([ADR 0003](decisoes/0003-contrato-da-silver-e-horario.md#evidência-radiação-solar-17122026)).

### Quedas exatas de 20% e 30% no material particulado (28/12/2026)

Desde **julho de 2025**, quando começa o formato "Multi-Estação", o MP2,5 e o MP10 da Grande Vitória caem muitas vezes **exatamente** 20% ou 30% de uma hora para a outra. A API do IQAr mostra o mesmo (por exemplo, 1,87 → 1,50 → 1,20 → 0,96 µg/m³).

| Horas seguidas em que o valor é o anterior vezes... | 0,80 | 0,70 | 0,75 (comparação) |
| :--- | ---: | ---: | ---: |
| MP2,5, jul/2025 a out/2026 | 28,9% | 3,6% | 0,2% |
| MP10, jul/2025 a out/2026 | 8,1% | 8,9% | 0,4% |
| PTS, jul/2025 a out/2026 | 0,4% | 0,2% | 0,3% |

- **Quando começa:** nas estações que medem MP2,5 dos dois lados da mudança (RGV2, RGV4 e RGV9), a queda de 20% passa de 5–9% das horas em jun/2025 para 30–41% em jul/2025. De 2023 a jun/2025 ela já existia, em proporção bem menor.
- **O que não tem:** o PTS e os gases.
- **Hipótese:** alguma suavização ou um limite de queda, no equipamento ou no sistema que gera os dados. **A perguntar ao IEMA.**
- **Tratamento:** os valores ficam como publicados. O índice oficial usa esses mesmos valores. Para a análise de saúde, o cuidado é não tratar o MP de antes e o de depois de jul/2025 como a mesma medida sem testar.

### Coordenadas das estações

As coordenadas estão em [`data/referencia/estacoes.csv`](../data/referencia/estacoes.csv), em latitude e longitude (SIRGAS 2000), com a origem de cada uma na coluna `fonte_coordenada`:

- **`api_iqar`:** as 15 estações da API do IQAr (`/api/mapa`).
- **`relatorio_anual_2024`:** a RGV7 (Vila Velha-Centro, desativada em 2024) e a RGV10, que não estão na API. As coordenadas vêm da Tabela 6 do [Relatório Anual da Qualidade do Ar 2024](https://iema.es.gov.br/Media/iema/CQAI/Relatorios_anuais/Relat%C3%B3rio_Anual_da_Qualidade_do_Ar%202024%20-%20Final.pdf) do IEMA, em UTM SIRGAS 2000. A tabela não diz o fuso; com o fuso 24S (EPSG:31984), o da Grande Vitória, seis das oito estações que aparecem nas duas fontes ficam a 25–82 m das coordenadas da API, o que confirma o fuso (conferido em 18/12/2026).

O relatório chama a RGV10 de "Centro de Treinamento Dom João Batista", no bairro Praia do Canto, e as planilhas, de "Ponta Formosa", bairro vizinho; o ponto é o mesmo.

Duas estações têm coordenadas diferentes nas duas fontes: a **RGV3** (600 m) e a **RGV9** (535 m). Pode ser mudança de lugar da estação ou erro numa das fontes; mantivemos as da API, que é a fonte mais recente. Se a diferença muda o município, a carga no banco mostra (a RGV3 fica perto da divisa entre Vitória e Serra).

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

### Códigos fora da legenda (planilhas de 2001 a 2025, conferido em 17/12/2026)

| Código | Ocorrências | Anos | Tratamento |
| :--- | ---: | :--- | :--- |
| `<` | 332 | 2003–2008 | inválido, com alerta |
| `>` | 1 | 2011 | inválido, com alerta |
| `VS` | 4 | 2002, 2012, 2023 | inválido, com alerta |
| `VG` | 2 | 2020 | inválido, com alerta |
| `IZ` | 1 | 2020 | inválido, com alerta |

Pela aparência, `<` e `>` seriam os equivalentes antigos de VA e VO (censurados), e `VS` e `VG` seriam válidos. **Decisão do PO (17/12/2026):** manter a regra do ADR 0002 (código fora da legenda é inválido) até o IEMA confirmar o significado; o PO incluiu esses códigos na consulta ao IEMA. São 340 valores em cerca de 12,7 milhões.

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
- Lida por `src/transform/iqar.py`, direto da branch `dados-iqar`. `Valor` é a medição horária (conferido em 28/12/2026, [ADR 0003](decisoes/0003-contrato-da-silver-e-horario.md#api-do-iqar-o-valor-é-horário-28122026)).
- Coleta automática descrita no [README](../README.md#coleta-horária-do-iqar) e no [ADR 0004](decisoes/0004-gatilho-externo-da-coleta-iqar.md).

**Lacuna de coleta:** até o gatilho externo assumir (15/12/2026, às 15:15), a coleta dependeu do agendador do GitHub, que quase não disparou. Entre 13/12 e 15/12, a branch `dados-iqar` tem só 5 coletas (horário de Brasília): duas manuais na implantação (13/12 às 11:29 e 11:58), duas agendadas (14/12 às 11:09 e 15/12 às 08:29) e o teste do gatilho externo (15/12 às 15:07). A partir de 15/12, às 15:15, o gatilho externo assumiu.

## 5. RMPS (rede manual de poeira sedimentável)

- Página: [Monitoramento manual](https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/manual_grafico) → painel da região → ícone de download do painel. O ícone leva a um endereço fixo, conferido em 01/01/2027, com o mesmo arquivo baixado em novembro.
- **Atualização automática:** desde a #67, um workflow diário compara o arquivo publicado com o guardado no Azure ([ADR 0014](decisoes/0014-planilhas-do-iema-na-nuvem.md)).
- Arquivo local: `data/bronze/rmps/rmps_rgv_consolidado.xlsx`, com 4 abas (série histórica, ocorrências, localização das estações e legenda de cores).
- A situação de cada medição está na **cor da célula**; lida por `src/transform/rmps.py`, com as regras e o contrato no [ADR 0010](decisoes/0010-silver-da-poeira-sedimentavel.md).
- Em 24/12/2026, o PO conferiu a página: o mês mais recente continuava sendo setembro de 2026, o mesmo do arquivo local.

## 6. SIH/SUS (internações hospitalares)

- Origem: serviço de Transferência de Arquivos do DATASUS, sistema SIHSUS, arquivos **RD** (AIH reduzida), um por UF e mês (`RDESaamm.dbc`).
- Pasta no FTP: `ftp://ftp.datasus.gov.br/dissemin/publicos/SIHSUS/200801_/Dados/`, conferida em 22/12/2026: 226 arquivos do ES, de `RDES0801.dbc` a `RDES2610.dbc`, sem mês faltando, 345,9 MB. Os anos de 2001 a 2007 vêm de `SIHSUS/199201_200712/Dados/`, conferida em 25/12/2026: 84 arquivos do ES, de `RDES0101.dbc` a `RDES0712.dbc`, sem mês faltando.
- **Diferenças de layout antes de 2008** (sem CNES até meados de 2003, AIH de 10 dígitos até 2005, outros códigos de urgência): tabela no [ADR 0007](decisoes/0007-silver-de-internacoes.md).
- **Atualização automática:** desde a #54, um workflow diário baixa os meses novos ou republicados direto para o Azure ([ADR 0011](decisoes/0011-sih-processado-na-nuvem.md)).
- O arquivo é do mês de **processamento**, não o da internação; regras e contrato no [ADR 0007](decisoes/0007-silver-de-internacoes.md).
- Formato `.dbc`: DBF compactado, lido por `src/ingestion/dbc.py`.
- Recorte: CID-10 J00–J99 (respiratórias) e I00–I99 (circulatórias), município de residência.

## 7. Poeira sedimentável automática

Os dados horários chegam ao IEMA, mas não são publicados. O conector será construído e testado com dados sintéticos; a publicação depende de pedido de acesso à informação.
