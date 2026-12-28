# Glossário

| Termo | Definição | Capítulo |
|---|---|---|
| **ADR** | *Architecture Decision Record*: registro de uma decisão, com contexto, alternativas e consequências | [8](08-o-metodo-de-trabalho.md) |
| **AIH** | Autorização de Internação Hospitalar: o registro de uma internação paga pelo SUS | [4](04-as-internacoes.md) |
| **Arquitetura medalhão** | Organização dos dados em três camadas: bronze, silver e gold | [6](06-o-caminho-dos-dados.md) |
| **Associação** | Duas coisas que variam juntas; não prova que uma causa a outra | [1](01-o-projeto.md) |
| **Blob** | Arquivo guardado no armazenamento do Azure | [6](06-o-caminho-dos-dados.md) |
| **Bronze** | Camada dos arquivos originais, que nunca se alteram | [6](06-o-caminho-dos-dados.md) |
| **Censurado** | Valor conhecido só como limite ("menor que" ou "maior que") | [2](02-os-dados-do-ar.md) |
| **CID-10** | Classificação internacional de doenças, 10ª revisão | [4](04-as-internacoes.md) |
| **CNES** | Cadastro nacional que identifica cada hospital | [4](04-as-internacoes.md) |
| **Competência** | Mês em que a AIH foi processada; não é o da internação | [4](04-as-internacoes.md) |
| **Credencial federada (OIDC)** | Entrada por crachá temporário, sem senha guardada | [6](06-o-caminho-dos-dados.md) |
| **DATASUS** | Departamento de informática do SUS, que publica os dados | [4](04-as-internacoes.md) |
| **`.dbc`** | Formato comprimido das tabelas do DATASUS | [4](04-as-internacoes.md) |
| **Defasagem** | Número de dias entre a exposição e a internação | [1](01-o-projeto.md), [7](07-o-banco-e-a-serie-diaria.md) |
| **Dimensão** | Tabela com o contexto dos fatos: estação, variável, município | [7](07-o-banco-e-a-serie-diaria.md) |
| **Eletiva** | Internação marcada com antecedência | [4](04-as-internacoes.md) |
| **Episódio crítico** | Situação aguda de poluição, declarada pelo órgão ambiental | [3](03-os-limites-oficiais.md) |
| **Fato** | Tabela com as medições ou contagens | [7](07-o-banco-e-a-serie-diaria.md) |
| **Flag** | Código que diz se uma medição é válida, inválida ou suspeita | [2](02-os-dados-do-ar.md) |
| **Formato longo** | Uma linha por estação, parâmetro e hora, em vez de uma coluna para cada | [2](02-os-dados-do-ar.md) |
| **Gold** | Camada das séries prontas para a análise | [6](06-o-caminho-dos-dados.md), [7](07-o-banco-e-a-serie-diaria.md) |
| **Idempotência** | Rodar de novo dá o mesmo resultado, sem duplicar nada | [6](06-o-caminho-dos-dados.md) |
| **IEMA** | Instituto Estadual de Meio Ambiente e Recursos Hídricos do ES | [2](02-os-dados-do-ar.md) |
| **IQAr** | Índice de Qualidade do Ar | [2](02-os-dados-do-ar.md) |
| **Manifesto** | Lista dos arquivos originais, com origem, data e SHA-256 | [6](06-o-caminho-dos-dados.md) |
| **Média móvel de 8 horas** | Média das últimas 8 horas, recalculada a cada hora | [7](07-o-banco-e-a-serie-diaria.md) |
| **Menor privilégio** | Dar a cada identidade só o acesso de que ela precisa | [6](06-o-caminho-dos-dados.md) |
| **MP10, MP2,5** | Partículas de até 10 e de até 2,5 micrômetros | [2](02-os-dados-do-ar.md) |
| **Padrão intermediário (PI)** | Etapa de um limite que aperta com o tempo, até o padrão final | [3](03-os-limites-oficiais.md) |
| **Parquet** | Formato de arquivo compactado, que guarda a tabela por coluna | [6](06-o-caminho-dos-dados.md) |
| **Poeira sedimentável** | Poeira grossa que cai, medida em g/m² por 30 dias; o "pó preto" | [5](05-a-poeira-sedimentavel.md) |
| **ppm** | Partes por milhão; a unidade oficial do CO | [2](02-os-dados-do-ar.md) |
| **Preliminar** | Dado da API, ainda sem validação do IEMA | [2](02-os-dados-do-ar.md) |
| **PTS** | Partículas totais em suspensão | [2](02-os-dados-do-ar.md) |
| **RAMQAr** | Rede Automática de Monitoramento da Qualidade do Ar | [2](02-os-dados-do-ar.md) |
| **RMPS** | Rede Manual de Poeira Sedimentável | [5](05-a-poeira-sedimentavel.md) |
| **SHA-256** | Impressão digital do conteúdo de um arquivo | [6](06-o-caminho-dos-dados.md) |
| **SIH/SUS** | Sistema de Informações Hospitalares do SUS | [4](04-as-internacoes.md) |
| **Silver** | Camada das tabelas limpas e padronizadas | [6](06-o-caminho-dos-dados.md) |
| **Ultrapassagem** | Média de uma estação acima do limite vigente no dia | [3](03-os-limites-oficiais.md) |
| **UTC** | Horário universal, 3 horas à frente de Vitória | [2](02-os-dados-do-ar.md) |
