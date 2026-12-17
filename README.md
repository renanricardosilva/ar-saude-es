# ar-saude-es

[![Testes](https://github.com/renanricardosilva/ar-saude-es/actions/workflows/testes.yml/badge.svg)](https://github.com/renanricardosilva/ar-saude-es/actions/workflows/testes.yml)
[![Coleta horária do IQAr](https://github.com/renanricardosilva/ar-saude-es/actions/workflows/coleta-iqar.yml/badge.svg)](https://github.com/renanricardosilva/ar-saude-es/actions/workflows/coleta-iqar.yml)

Pipeline de dados que integra o monitoramento da qualidade do ar do Espírito Santo, publicado pelo [IEMA](https://iema.es.gov.br/qualidadedoar), com as internações hospitalares do SUS, para servir de base a análises sobre poluição atmosférica e saúde respiratória e cardiovascular.

Projeto irmão do [chuva-es](https://github.com/renanricardosilva/chuva-es), com o qual compartilha o banco de dados e as tabelas de municípios e regiões.

> **Status:** em construção.
> **Já funciona:** coleta horária automática da API do IQAr; leitura do histórico da RAMQAr da Grande Vitória (2001 a jun/2025) para a camada silver, com as regras de validade; testes e integração contínua.
> **Próximo passo:** carga no PostgreSQL compartilhado com o chuva-es.

## Pergunta que a base vai responder

Aumentos diários de material particulado (MP10 e MP2,5) na Grande Vitória estão associados a mais internações por doenças respiratórias nos dias seguintes, depois de considerar tendência, sazonalidade e clima?

A engenharia vem primeiro: as camadas de dados são desenhadas para que essa pergunta possa ser respondida com rastreabilidade. A análise estatística entra numa etapa posterior.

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

## Como executar

```powershell
git clone https://github.com/renanricardosilva/ar-saude-es.git
cd ar-saude-es
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Rodar os testes (não precisam de internet):

```powershell
python -m pytest -v
```

Fazer uma coleta manual (grava em `data/bronze/iqar_api/`, ignorada pelo Git na `main`):

```powershell
python -m src.ingestion.iqar
```

Ler as planilhas da RAMQAr e gravar a camada silver em Parquet (`data/silver/medicao_horaria/`). As planilhas não estão no Git: baixe-as da [página do IEMA](https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/automatica) para `data/bronze/ramqar/rgv/` (detalhes no [inventário de fontes](docs/fontes.md)):

```powershell
python -m src.transform.ramqar
```

O leitor identifica o formato pelo conteúdo, não pelo nome do arquivo, e recusa com aviso as planilhas do formato novo (desde julho de 2025), que terão leitor próprio.

Os testes rodam automaticamente em cada pull request, e a `main` só aceita mudanças com eles verdes.

## Método de trabalho

Scrum adaptado para uma pessoa, o mesmo método do [chuva-es](https://github.com/renanricardosilva/chuva-es):

- Sprints de seis dias de trabalho (segunda a sábado). Planejamento no domingo, com estimativa em pontos por *planning poker* e um plano por dia; *daily* no início de cada sessão; *review* e retrospectiva no sábado, registradas em [`docs/retrospectivas/`](docs/retrospectivas/).
- Cada sprint tem um objetivo, um compromisso e um desafio (pontos extras, se houver fôlego), e vira um *milestone*.
- Quadro no GitHub Projects (Todo → In Progress → Done), com campo de pontos e gráfico de velocidade por sprint.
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

## Limitações conhecidas

- A cobertura varia muito entre estações e poluentes. Em 2024, algumas estações da Grande Vitória não têm nenhum dado válido de material particulado.
- A API do IQAr traz um único poluente por estação (o que define o índice) e dado preliminar, sujeito a correção na publicação validada.
- O formato dos arquivos da RAMQAr muda ao longo dos anos (`.xls` até 2017, páginas web em 2018 e 2019, divisão por semestre em 2025).
- O SIH cobre apenas internações pelo SUS e informa o município de residência, não a localização exata.
- Em 2020 e 2021, a pandemia distorceu as internações respiratórias.
- A coleta horária do IQAr tem lacuna de 13 a 15/12/2026 (só 5 coletas), período em que dependia apenas do agendador do GitHub.

## Autor

**Renan Ricardo Silva**
Engenheiro agrônomo (ESALQ/USP), graduando em Tecnologia em Banco de Dados (Senac) e gestor público na área de gestão e qualidade ambiental no Espírito Santo.

- GitHub: [github.com/renanricardosilva](https://github.com/renanricardosilva)
