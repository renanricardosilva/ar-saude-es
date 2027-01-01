# ar-saude-es

[![Testes](https://github.com/renanricardosilva/ar-saude-es/actions/workflows/testes.yml/badge.svg)](https://github.com/renanricardosilva/ar-saude-es/actions/workflows/testes.yml)
[![Coleta horária do IQAr](https://github.com/renanricardosilva/ar-saude-es/actions/workflows/coleta-iqar.yml/badge.svg)](https://github.com/renanricardosilva/ar-saude-es/actions/workflows/coleta-iqar.yml)

Pipeline de dados que integra o monitoramento da qualidade do ar do Espírito Santo, publicado pelo [IEMA](https://iema.es.gov.br/qualidadedoar), com as internações hospitalares do SUS, para servir de base a análises sobre poluição atmosférica e saúde respiratória e cardiovascular.

Projeto irmão do [chuva-es](https://github.com/renanricardosilva/chuva-es), com o qual compartilha o banco de dados e as tabelas de municípios e regiões.

> **Status:** em construção.
> **Já funciona:** coleta horária automática da API do IQAr; leitura do histórico da RAMQAr da Grande Vitória (2001 a out/2026) para a camada silver, com as regras de validade; carga da silver no PostgreSQL compartilhado com o chuva-es; internações respiratórias e circulatórias do SIH/SUS (jan/2001 a out/2026) na silver; poeira sedimentável da rede manual (2009 a set/2026) na silver; séries diárias da Grande Vitória, com a poluição, as internações e os limites vigentes (camada gold); painel no Power BI, em duas páginas; primeira rodada da análise entre poluição e internações; testes e integração contínua, com banco de teste.
> **Para entender o projeto por dentro:** a [apostila](docs/apostila/README.md) explica os dados, os conceitos e as decisões, em oito capítulos curtos.
> **Próximo passo:** descobrir por que os controles negativos da análise falharam ([#89](https://github.com/renanricardosilva/ar-saude-es/issues/89)).

## A pergunta

Aumentos diários de material particulado (MP10 e MP2,5) na Grande Vitória estão associados a mais internações por doenças respiratórias nos dias seguintes, depois de considerar tendência, sazonalidade e clima?

### Primeira resposta (01/01/2027): indício, sem confirmação

Nos dias com mais MP10, e nos seguintes, houve mais internações respiratórias pelo SUS: **3,5% a mais por +10 µg/m³** (intervalo de 95%: 1,5 a 5,6). O sinal se manteve nos sete testes de sensibilidade, mas **os dois controles negativos falharam**: o mesmo cálculo mostra efeito nas internações eletivas e na poluição do dia seguinte, onde ele não deveria existir. Algum fator não controlado pode explicar parte do resultado, ou todo ele. Por isso, pela regra do projeto, ele não é chamado de associação.

![Variação das internações respiratórias por +10 µg/m³ de MP10: resultado principal de 3,5%, sete testes de sensibilidade entre 3,2% e 3,9%, e os dois controles negativos, eletivas com 9,2% e dia seguinte com 1,6%, todos com intervalo acima de zero](docs/img/rodada-1-mp10.png)

**Isso não quer dizer que a poluição não faz mal**, nem aponta quem polui. Com a poeira sedimentável, o "pó preto", a comparação mensal foi inconclusiva. Todos os resultados, com o que se pode e o que não se pode concluir, estão no notebook [`03-primeira-rodada`](notebooks/03-primeira-rodada.ipynb).

O método foi publicado antes dos resultados ([ADR 0013](docs/decisoes/0013-metodo-da-analise.md)), apoiado numa [revisão da literatura](docs/revisao-da-literatura.md).

## Painel

Duas páginas no Power BI, para a sociedade e a imprensa, cada uma com uma pergunta ([ADR 0015](docs/decisoes/0015-painel-no-power-bi.md)). Ar e internações ficam separados de propósito: a relação entre os dois é uma análise à parte, com método publicado antes dos resultados.

![Página do ar, com o MP10 em 2026: um dia acima do limite de 100 µg/m³, em 05/05/2026, na estação do Ibes, em Vila Velha; as outras sete estações ficaram abaixo](docs/img/painel-ar.png)

![Página das internações respiratórias em 2025: 6.064 no ano, 16,6 por dia, com mais em maio e menos em janeiro; por idade, menores de 5 anos e pessoas com 60 anos ou mais concentram a maior parte](docs/img/painel-internacoes.png)

Dados do ar até 31/10/2026 e das internações até jul/2026. "Acima do limite" é um cálculo do projeto com dados públicos, e não uma declaração oficial.

## Fontes de dados

Apenas dados públicos.

| Fonte | O que traz | Frequência | Formato | Como obter |
| :--- | :--- | :--- | :--- | :--- |
| **RAMQAr** (Rede Automática de Monitoramento da Qualidade do Ar) | Poluentes e meteorologia por estação, dado validado | Horária, publicada em arquivos anuais ou semestrais | `.xlsx` / `.xls` | [Página de dados do IEMA](https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/automatica), por região (Grande Vitória, Sul, Norte) |
| **API do IQAr** | Índice e poluente determinante por estação, dado preliminar | Horária, só a hora corrente | JSON | `https://qualidadedoarapi.es.gov.br/api/mapa` (a mesma usada pelo [mapa do IEMA](https://iema.es.gov.br/qualidadedoar/indicedequalidadedoar)) |
| **RMPS** (Rede Manual de Poeira Sedimentável) | Taxa de deposição (g/m²/30 dias), ocorrências e coordenadas das estações | Mensal | `.xlsx` | [Página da RMPS](https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/manual_grafico) → painel da região → ícone de download |
| **SIH/SUS** (Sistema de Informações Hospitalares) | Internações com data, município de residência, idade e diagnóstico (CID-10) | Mensal | `.dbc` | DataSUS |
| **Poeira sedimentável automática** | Deposição em resolução horária, sem regulamentação | Horária | CSV/TXT | Ainda não publicada pelo IEMA. O conector será testado com dados sintéticos |

## Arquitetura

Arquitetura medalhão, com custo zero de infraestrutura:

- **Bronze:** arquivos originais, intactos, com registro de cada arquivo recebido (hash, data e número de linhas).
- **Silver:** dados no formato longo (estação, parâmetro, horário, valor), com a regra de validade aplicada e a origem de cada valor (preliminar ou validado), em Parquet.
- **Gold:** séries agregadas para análise e painéis, em PostgreSQL compartilhado com o chuva-es.

Detalhes e alternativas consideradas estão nos [ADRs](docs/decisoes/).

## Coleta horária do IQAr

Um workflow do GitHub Actions consulta a API do IQAr no minuto 15 de toda hora e grava a resposta **exatamente como recebida** na branch [`dados-iqar`](https://github.com/renanricardosilva/ar-saude-es/tree/dados-iqar), em `data/bronze/iqar_api/AAAA/MM/mapa_AAAAMMDDTHHMMSSZ.json` (horário da coleta em UTC).

- **Gatilho externo:** quem dispara o workflow a cada hora é o [cron-job.org](https://cron-job.org), pela API do GitHub. O agendador do próprio GitHub falhou em cerca de 95% das janelas e ficou só como reserva ([ADR 0004](docs/decisoes/0004-gatilho-externo-da-coleta-iqar.md)).
- **Dados e código separados:** a `main` guarda só código e é protegida; a `dados-iqar` guarda só as coletas.
- **Bronze imutável:** o coletor nunca sobrescreve um arquivo.
- **Quarentena:** respostas fora do formato esperado vão para `_rejeitados/`, e a execução falha, gerando um alerta sem perder a prova.
- **Dado preliminar:** a API publica a hora corrente antes da validação; a planilha validada da RAMQAr prevalece quando chegar.

## Bronze na nuvem

Os arquivos originais ficam no Azure Blob Storage, na conta `stambientales`, contêiner `bronze`, com os mesmos caminhos de `data/bronze/` ([ADR 0006](docs/decisoes/0006-nuvem-para-a-bronze.md)). O manifesto [`data/referencia/manifesto_bronze.csv`](data/referencia/manifesto_bronze.csv) registra cada arquivo: caminho, fonte, tamanho, SHA-256, origem e data do envio. Com ele, qualquer pessoa confere se a cópia que tem é a mesma, mesmo sem acesso ao Azure. Em 25/12/2026, o manifesto tinha 339 arquivos; a cópia local da bronze foi apagada depois de conferida no Azure.

### Atualização automática das internações

O workflow [Atualização do SIH/SUS](.github/workflows/atualiza-sih.yml) roda todo dia: compara o DATASUS com o manifesto, baixa o que é novo ou foi republicado, grava no Azure e abre um PR com o manifesto atualizado ([ADR 0011](docs/decisoes/0011-sih-processado-na-nuvem.md)). Também pode ser disparado à mão, na aba *Actions*; o campo `filtro` baixa de novo os meses indicados e confere o SHA-256.

O workflow [Atualização das planilhas do IEMA](.github/workflows/atualiza-iema.yml) faz o mesmo com a RAMQAr da Grande Vitória e a poeira sedimentável ([ADR 0014](docs/decisoes/0014-planilhas-do-iema-na-nuvem.md)). Quando um arquivo é trocado, a versão anterior fica guardada na pasta `anteriores` do contêiner `bronze`.

Quando o manifesto muda na `main`, o workflow [Silver do SIH/SUS](.github/workflows/silver-sih.yml) refaz a silver das internações na nuvem e a publica no contêiner `silver`. Para ver a versão publicada:

```powershell
python -m src.nuvem.silver_azure mostrar
```

## Banco de dados

O banco é o `ambiental_es` (PostgreSQL/PostGIS) do [chuva-es](https://github.com/renanricardosilva/chuva-es#banco-de-dados), num modelo dimensional. O ar tem um esquema próprio, `ar`, e compartilha as dimensões ([ADR 0005](docs/decisoes/0005-banco-compartilhado-com-o-chuva-es.md)):

- **Fatos:** `ar.f_medicao_ar`, uma linha por estação, parâmetro e hora (início, em UTC), com o valor bruto, a flag, a classe da flag, o valor validado e a origem (validado ou preliminar).
- **Dimensões compartilhadas** (esquema `public`): as estações da RAMQAr ficam na `dim_estacao`, ao lado das do INMET, ligadas ao município e às regiões; os parâmetros ficam na `dim_variavel`, e a chuva e a temperatura usam as mesmas variáveis do INMET.
- **Extensões** (esquema `ar`): rede, região e período com medições de cada estação (`dim_estacao_ar`); código da silver, categoria e direção do vento marcada como circular (`dim_variavel_ar`).
- **Manifesto:** `ar.manifesto_ingestao` registra cada arquivo carregado, com SHA-256, linhas e período; cada medição aponta para a carga que a gravou.
- **Leitura:** a *view* `ar.vw_medicao_ar` traz os códigos da estação e do parâmetro e a hora e a data locais.

## Como executar

```powershell
git clone https://github.com/renanricardosilva/ar-saude-es.git
cd ar-saude-es
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Instalação e testes conferidos do zero em 26/12/2026: clone numa pasta nova, `.venv` limpo com Python 3.14, instalação do `requirements-dev.txt` e `pytest` (138 aprovados; 19 pulados, os que precisam de banco), em Linux; no Windows, a mesma receita foi conferida em 19/12/2026. Cada etapa abaixo rodou com os dados completos na máquina do PO entre 21 e 25/12/2026.

**Sem acesso ao Azure** (qualquer pessoa que clone o repositório), os originais vêm das fontes oficiais, e os comandos de envio, liberação e retorno da nuvem não se aplicam.

Rodar os testes (não precisam de internet):

```powershell
python -m pytest -v
```

Os testes da carga no banco precisam de um banco descartável e são pulados sem ele; no CI, rodam num PostgreSQL/PostGIS criado com o SQL do chuva-es.

Fazer uma coleta manual (grava em `data/bronze/iqar_api/`, ignorada pelo Git na `main`):

```powershell
python -m src.ingestion.iqar
```

Enviar a bronze ao Azure (só para quem tem acesso à conta; pede `az login` antes). O ensaio `--so-manifesto` calcula os hashes e lista o que seria enviado, sem acessar o Azure:

```powershell
python -m src.nuvem.bronze_azure --so-manifesto
```

```powershell
python -m src.nuvem.bronze_azure
```

O envio é idempotente: só sobe o que falta ou mudou (pelo SHA-256) e retoma de onde parou se a conexão cair.

Liberar o espaço dos originais no computador, depois do envio. O primeiro comando é um ensaio; o segundo confere cada arquivo no Azure e só então apaga a cópia local:

```powershell
python -m src.nuvem.copia_local liberar
```

```powershell
python -m src.nuvem.copia_local liberar --confirmar
```

Trazer de volta os originais de uma fonte (`ramqar`, `datasus`, `rmps` ou `referencia`), antes de refazer a silver:

```powershell
python -m src.nuvem.copia_local trazer --fonte ramqar
```

Ler as planilhas da RAMQAr e gravar a camada silver em Parquet (`data/silver/medicao_horaria/`). As planilhas não estão no Git. Quem tem acesso à conta as traz do Azure com o comando acima; sem acesso, baixe-as da [página do IEMA](https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/automatica) para `data/bronze/ramqar/rgv/` (detalhes no [inventário de fontes](docs/fontes.md)). Com só uma parte das planilhas, acrescente `--parcial`:

```powershell
python -m src.transform.ramqar
```

O leitor identifica o formato pelo conteúdo, não pelo nome do arquivo, e cobre os dois formatos do IEMA: o de coluna `Flag` (2001 a jun/2025) e o "Multi-Estação" (desde jul/2025). As concentrações ficam nas unidades oficiais: µg/m³, e ppm para o CO ([ADR 0008](docs/decisoes/0008-unidades-e-padroes-oficiais.md)).

Baixar as internações do SIH/SUS do ES (jan/2001 em diante, cerca de 420 MB) e gravar a silver em `data/silver/internacao/` ([ADR 0007](docs/decisoes/0007-silver-de-internacoes.md)). O download pula o que já está na pasta ou no Azure (pelo manifesto) e retoma se a conexão cair:

```powershell
python -m src.ingestion.sih
```

Sem acesso ao Azure, use `--baixar-tudo`, que ignora o manifesto e traz todos os meses do DATASUS:

```powershell
python -m src.ingestion.sih --baixar-tudo
```

```powershell
python -m src.transform.sih
```

Ler a planilha da poeira sedimentável (rede manual), salva como `data/bronze/rmps/rmps_rgv_consolidado.xlsx`, e gravar a silver em `data/silver/deposicao_mensal/` ([ADR 0010](docs/decisoes/0010-silver-da-poeira-sedimentavel.md)):

```powershell
python -m src.transform.rmps
```

Ler as coletas da API do IQAr e gravar a silver em `data/silver/medicao_horaria/fonte=iqar_api/`, com `origem` = `preliminar`. As respostas são lidas de dentro da branch de dados, sem copiar os arquivos para o computador:

```powershell
git fetch origin dados-iqar
```

```powershell
python -m src.transform.iqar
```

Preparar o servidor do Azure (só para quem tem acesso; [ADR 0012](docs/decisoes/0012-postgresql-no-azure.md)). Pré-requisitos: a extensão `POSTGIS` liberada no parâmetro `azure.extensions` do servidor e um arquivo `.env.azure`, copiado do [`.env.azure.example`](.env.azure.example), com o endereço. A senha é pedida no terminal. O comando cria o banco, habilita o PostGIS e confere a conexão; sem `--preparar`, só confere:

```powershell
python -m src.database.servidor_azure --preparar
```

Carregar a silver no banco. Pré-requisitos: o banco `ambiental_es` do chuva-es criado (com as tabelas e, para ligar as estações aos municípios, a malha municipal, conforme o [README de lá](https://github.com/renanricardosilva/chuva-es#como-executar)) e um arquivo `.env` com a conexão, copiado do [`.env.example`](.env.example) (as mesmas variáveis do chuva-es). Rode um comando de cada vez:

```powershell
psql -U postgres -d ambiental_es -f sql/01_esquema_ar.sql
```

```powershell
python -m src.database.carga_ramqar
```

A carga pula os arquivos que não mudaram na silver. Para comparar o banco com a silver, sem gravar medições:

```powershell
python -m src.database.carga_ramqar --conferir
```

Copiar o banco do computador para o Azure e conferir tabela por tabela (linhas, somas e impressão digital do conteúdo). O banco do computador só é lido; o plano para trocar um pelo outro está em [`docs/troca-do-banco.md`](docs/troca-do-banco.md):

```powershell
python -m src.database.copia_azure copiar
```

Quem carregou o banco antes de 23/12/2026 precisa converter o CO para ppm, uma única vez, antes da próxima carga:

```powershell
psql -U postgres -d ambiental_es -f sql/02_co_em_ppm.sql
```

A carga cadastra as estações e os parâmetros e carrega cada planilha de origem numa transação. É idempotente: rodar de novo pula os arquivos já carregados (mesmo SHA-256) e não duplica nada; `--forcar` recarrega, e `--filtro 2024` carrega só os arquivos com "2024" no nome. A carga completa (13.258.881 linhas, de 2001 a jun/2025) levou 14 minutos e ocupa 1,6 GB com os índices (medido em 18/12/2026).

Montar a camada gold, depois da carga e da silver das internações ([ADR 0009](docs/decisoes/0009-camada-gold-diaria.md)). Recria as séries diárias; se falhar, a versão anterior continua no lugar:

```powershell
python -m src.database.gold
```

As internações vêm da silver publicada no Azure (peça antes o `az login`). Sem acesso à conta, monte a silver no computador e use `--local`:

```powershell
python -m src.database.gold --local
```

Com `--azure`, a gold é montada no banco do Azure, e não no do computador.

A tabela principal é a `ar.mv_gold_dia`, com uma linha por dia.

Abrir o painel (Power BI Desktop, no Windows, com a gold montada) e clicar em *Atualizar*. O endereço do banco é o parâmetro `Servidor` do modelo:

```powershell
Invoke-Item powerbi\ar-saude-es.pbip
```

O notebook [`01-retrato-das-series`](notebooks/01-retrato-das-series.ipynb) mostra cada série sozinha, sem cruzar poluição e internações. Para rodá-lo de novo, é preciso a gold montada e a silver das internações no computador.

O notebook [`02-desenho-da-analise`](notebooks/02-desenho-da-analise.ipynb) mostra que tamanho de efeito os dados conseguem detectar, com internações simuladas. Ele usa a gold e a silver da poeira sedimentável.

O notebook [`03-primeira-rodada`](notebooks/03-primeira-rodada.ipynb) aplica o método às internações reais. Usa a gold, a silver das internações e a da poeira.

Os testes rodam automaticamente em cada pull request, e a `main` só aceita mudanças com eles verdes.

## Método de trabalho

Scrum adaptado para uma pessoa, o mesmo método do [chuva-es](https://github.com/renanricardosilva/chuva-es):

- Sprints de seis dias de trabalho (segunda a sábado). Planejamento no domingo, com estimativa em pontos por *planning poker* e um plano por dia; *daily* no início de cada sessão; *review* e retrospectiva no sábado, registradas em [`docs/retrospectivas/`](docs/retrospectivas/).
- Cada sprint tem um objetivo, um compromisso e um desafio (pontos extras, se houver fôlego), e vira um *milestone*.
- Quadro no GitHub Projects (Todo → In progress → In review → Done), com campo de pontos e gráfico de velocidade por sprint; o que é de cada sprint se distingue pelo milestone.
- Cada entrega entra por Pull Request, com commits no padrão Conventional Commits.

**Definição de Pronto:**
- O código roda do zero seguindo este README.
- Há pelo menos um teste para a regra principal da entrega.
- README e ADRs refletem o que foi feito.
- Nenhuma afirmação da documentação fica sem evidência no repositório.

## Decisões

- [ADR 0001: Arquitetura medalhão e estratégia de ingestão](docs/decisoes/0001-arquitetura-medalhao-e-ingestao.md)
- [ADR 0002: Regra de validade dos dados da RAMQAr](docs/decisoes/0002-regra-de-validade-dos-dados.md)
- [ADR 0003: Contrato da camada silver e convenção de horário](docs/decisoes/0003-contrato-da-silver-e-horario.md)
- [ADR 0004: Gatilho externo para a coleta horária do IQAr](docs/decisoes/0004-gatilho-externo-da-coleta-iqar.md)
- [ADR 0005: Banco compartilhado com o chuva-es](docs/decisoes/0005-banco-compartilhado-com-o-chuva-es.md)
- [ADR 0006: Bronze na nuvem](docs/decisoes/0006-nuvem-para-a-bronze.md)
- [ADR 0007: Silver de internações do SIH/SUS](docs/decisoes/0007-silver-de-internacoes.md)
- [ADR 0008: Unidades e padrões oficiais de qualidade do ar](docs/decisoes/0008-unidades-e-padroes-oficiais.md)
- [ADR 0009: Camada gold com as séries diárias](docs/decisoes/0009-camada-gold-diaria.md)
- [ADR 0010: Silver da poeira sedimentável](docs/decisoes/0010-silver-da-poeira-sedimentavel.md)
- [ADR 0011: Internações processadas na nuvem](docs/decisoes/0011-sih-processado-na-nuvem.md)
- [ADR 0012: Banco de dados no Azure](docs/decisoes/0012-postgresql-no-azure.md)
- [ADR 0013: Método da análise entre poluição e internações](docs/decisoes/0013-metodo-da-analise.md)
- [ADR 0014: Planilhas do IEMA direto na nuvem](docs/decisoes/0014-planilhas-do-iema-na-nuvem.md)
- [ADR 0015: Painel no Power BI](docs/decisoes/0015-painel-no-power-bi.md)

## Limitações conhecidas

- Os limites de qualidade do ar anteriores a 09/07/2024 ainda não estão cadastrados; nos anos anteriores, o painel não diz se houve ultrapassagem.
- A cobertura varia muito entre estações e poluentes. Em 2024, algumas estações da Grande Vitória não têm nenhum dado válido de material particulado.
- A API do IQAr traz um único poluente por estação (o que define o índice) e dado preliminar, sujeito a correção na publicação validada.
- O formato dos arquivos da RAMQAr muda ao longo dos anos (`.xls` até 2017, páginas web em 2018 e 2019, divisão por semestre e formato novo em 2025).
- O SIH cobre apenas internações pelo SUS, em hospitais do ES, e informa o município de residência, não a localização exata.
- Hospitais entram e saem da base do SIH ao longo dos anos; o caso mais forte é o de fevereiro de 2013 ([ADR 0007](docs/decisoes/0007-silver-de-internacoes.md)).
- As internações dos três últimos meses da série ainda estão incompletas (`mes_incompleto`).
- As internações não eletivas do recorte caem 12% de 2004 para 2005, em 90% dos municípios, sem explicação nos dados ([ADR 0007](docs/decisoes/0007-silver-de-internacoes.md)).
- Na série diária da Grande Vitória (9.343 dias), o MP2,5 tem dado em só 3.841.
- Em 2020 e 2021, a pandemia distorceu as internações respiratórias.
- O banco do ar depende do banco do chuva-es: as tabelas compartilhadas são criadas por lá.
- A direção do vento está na `dim_variavel` com agregação "média" (a restrição do chuva-es só aceita soma ou média), mas não pode ser agregada por média aritmética: a camada gold precisa usar a média vetorial.
- A coleta horária do IQAr tem lacuna de 13 a 15/12/2026 (só 5 coletas), período em que dependia apenas do agendador do GitHub.

## Autor

**Renan Ricardo Silva**
Engenheiro agrônomo (ESALQ/USP), graduando em Tecnologia em Banco de Dados (Senac) e gestor público na área de gestão e qualidade ambiental no Espírito Santo.

- GitHub: [github.com/renanricardosilva](https://github.com/renanricardosilva)
