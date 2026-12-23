# ADR 0006: A bronze na nuvem — Azure como casa do ecossistema ambiental

- **Status:** Aceito
- **Data:** 21/12/2026
- **Decisão de:** Renan Ricardo Silva (PO)
- **Issue:** #37

## Contexto

Os arquivos originais (bronze) do ar-saude-es e do chuva-es estão no computador do PO, que tem pouco espaço livre. Os dados são públicos, mas o IEMA republica arquivos (flags suspeitas viram definitivas) e links somem: guardar os originais é o que garante a reprodutibilidade. Em 21/12/2026, a bronze do ar-saude-es tinha 434 MB em 33 arquivos; o SIH/SUS (#22) e a bronze do chuva-es vão somar a isso.

O PO também quer um **banco ambiental do estado** que sirva boletins automatizados, painéis (Power BI) e outros projetos. Um boletim automatizado precisa de um banco sempre ligado; o `ambiental_es` ([ADR 0005](0005-banco-compartilhado-com-o-chuva-es.md)) roda hoje no computador do PO.

Contas disponíveis em 21/12/2026:

- **Google Cloud:** período de teste com crédito de R$ 1.830,55 e 67 dias restantes (até o fim de fevereiro de 2027). Ao fim do teste, manter recursos exige o upgrade para uma conta paga; o nível gratuito permanente inclui 5 GB-mês de armazenamento regional, só nas regiões us-east1, us-west1 e us-central1 (documentação do Google Cloud, consultada em 21/12/2026).
- **Azure for Students** (conta institucional do Senac): US$ 587 de crédito, válido até 29/11/2027, sem cartão. Quando o crédito acaba ou expira, a assinatura é desativada (não há cobrança); a oferta pode ser renovada a cada ano enquanto o PO for aluno (documentação da Microsoft, consultada em 21/12/2026).

## Alternativas consideradas

| Opção | Grátis | A favor | Contra |
| :--- | :--- | :--- | :--- |
| Google Cloud Storage | 5 GB-mês em regiões dos EUA, sem prazo (exige conta paga depois do teste) | Créditos do teste; BigQuery | Prazo curto do teste; depois do upgrade, o excedente vai para o cartão |
| **Azure Blob Storage** | 5 GB LRS por 12 meses; na prática, coberto pelo crédito de estudante | Prazo longo, sem cartão nem cobrança surpresa; ecossistema do Power BI; PostgreSQL gerenciado para o banco | Conta ligada à matrícula no Senac |
| Cloudflare R2 | 10 GB-mês, saída gratuita | Mais espaço, sem custo de saída | Sem banco analítico junto; pouco valor de portfólio para dados |
| Ficar local, com manifesto | — | Custo zero | Não libera espaço nem protege contra a perda do computador |

## Decisão

1. **O Azure é a casa do ecossistema ambiental** e a **fonte única da verdade**: a bronze no Azure Blob Storage (#37) e, numa issue própria, o banco `ambiental_es` num PostgreSQL gerenciado do Azure (mesmo motor e PostGIS, sem reescrever SQL, carga ou dbt). Tudo que serve pessoas (boletins, Power BI, painéis da SEAMA, outros projetos) lê do Azure.
2. **O Google Cloud é um laboratório independente**, usado pelo chuva-es enquanto durar o teste: o chuva-es construído inteiro lá, a partir dos mesmos arquivos originais. Nenhum produto lê do GCP.
3. **Os arquivos de chuva ficam nas duas nuvens** (redundância): integrados ao banco no Azure e como base do laboratório no GCP.
4. **Avaliação das duas nuvens** até a retrospectiva da primeira semana de fevereiro de 2027, antes do fim do teste do GCP, com o mesmo conjunto de dados (chuva) e critérios definidos antes: custo no volume real, esforço (o tempo do PO registrado nas calibrações), integração com o Power BI e os boletins, banco e geografia (PostgreSQL/PostGIS × BigQuery GIS) e o que continua grátis ou barato depois dos créditos. Se o GCP se mostrar claramente superior e o custo couber, ele pode virar a nuvem principal.
5. **Portabilidade como regra:** arquivos com manifesto, PostgreSQL padrão, dbt e Python, para que mudar de nuvem seja mudar de endereço, não reescrever o projeto.
6. **Alerta de orçamento antes de qualquer recurso:** `orcamento-ecossistema-ambiental`, criado em 21/12/2026 na assinatura Azure for Students, de R$ 5 por mês (o portal usa o real como moeda), com avisos em 50% e 100% do custo real e 100% do previsto, por e-mail. O alerta só avisa; quem bloqueia o gasto, na conta de estudante, é o limite do crédito.
7. **GitHub Actions sem chave guardada:** a coleta horária do IQAr copia cada JSON novo para o Blob Storage, autenticando por credencial federada (OIDC) numa identidade do Azure. A cópia não derruba a coleta se o Azure falhar: a branch `dados-iqar` continua sendo gravada.
8. **BigQuery:** não entra no ecossistema por enquanto; a camada gold fica no PostgreSQL. O uso do BigQuery é parte do laboratório do chuva-es e da avaliação do item 4.

## Configuração (21/12/2026)

- **Grupo de recursos** `rg-ambiental-es`; **conta de armazenamento** `stambientales`; **contêiner** `bronze`, com os caminhos iguais aos de `data/bronze/` (por exemplo, `ramqar/rgv/RAMQAr_Dados_2001.xls`).
- **Região Chile Central:** a assinatura de estudante tem uma política do diretório do Senac (*Allowed resource deployment regions*) que recusou Brazil South, East US, East US 2, Central US e South Central US. A lista permitida inclui North Central US, South Africa North, Canada Central e Chile Central; o Chile ficou por ser a mais próxima.
- **Standard, LRS, camada Hot**, sem namespace hierárquico; só HTTPS, TLS 1.2, sem acesso anônimo, chaves gerenciadas pela Microsoft.
- **Sem chave de acesso compartilhada:** o acesso por chave da conta está desativado e a autorização padrão é pelo Entra ID. O PO tem o papel *Colaborador de Dados do Storage Blob* na conta; o script autentica pela sessão do `az login`.
- **Defender for Storage desligado** (custo; dados públicos).
- **Login do PO vence a cada 12 horas:** o acesso condicional do diretório do Senac exige novo `az login` depois desse prazo (erro `AADSTS70043`). Não afeta o GitHub Actions, que entra por crachá próprio a cada execução.
- **Identidade do GitHub (22/12/2026):** identidade gerenciada atribuída pelo usuário `id-github-ar-saude-es` (no mesmo grupo, em Chile Central), em vez de registro de aplicativo no diretório do Senac. Credencial federada `github-ar-saude-es-main`, emissor `https://token.actions.githubusercontent.com`, sujeito `repo:renanricardosilva@353871967/ar-saude-es@1460756074:ref:refs/heads/main`: só o workflow rodando a partir da `main` deste repositório entra. O GitHub passou a incluir no sujeito os números fixos do usuário e do repositório (renomear um deles não transfere o acesso a quem herdar o nome); a primeira regra, sem os números, nunca bateu. Isso foi descoberto no teste pela branch (execução 51073611079, erro `AADSTS700213`), não na documentação do `azure/login`, que ainda mostra o formato antigo. Papel *Colaborador de Dados do Storage Blob* **só no contêiner `bronze`** (menor privilégio: a identidade não enxerga mais nada da assinatura). O ID do cliente e o do diretório ficam em variáveis do repositório (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`); não são segredos, e nenhuma chave existe.
- **Teste antes do merge (22/12/2026):** com uma regra temporária para a branch `feat/bronze-nuvem`, a execução 51075173393 subiu os 199 JSON acumulados desde 11/12 (em 33 s), e a seguinte (51075693500) achou 199 no Azure e 200 na branch e subiu só o que faltava. Antes disso, a execução sem regra válida (51073611079) gravou a coleta normalmente e só deixou o aviso: a cópia não derruba a coleta.
- **Cópia do IQAr:** depois de gravar a coleta na `dados-iqar`, o workflow entra no Azure (`azure/login@v3`, OIDC) e sobe todo JSON de `iqar_api/` que ainda não está no contêiner, sem sobrescrever. Uma falha numa hora é recuperada na seguinte; a cópia nunca derruba a coleta, mas deixa um aviso na execução.
- **Envio** com `python -m src.nuvem.bronze_azure`: idempotente pelo SHA-256 gravado nos metadados de cada blob, em blocos de 4 MiB (um envio de arquivo inteiro estourou o tempo numa conexão doméstica). O manifesto `data/referencia/manifesto_bronze.csv` fica no Git.
- **Primeira carga, conferida em 21/12/2026:** 29 arquivos, 444.754.807 bytes, iguais no manifesto e na listagem do próprio contêiner (`az storage blob list`). A cópia duplicada `ramqar/rgv_2024.xlsx` (mesmo SHA-256 da planilha de 2024 em `rgv/`) saiu da bronze antes do envio.

## Cópia local sob demanda (23/12/2026, #47)

O envio copia, mas não libera espaço no computador do PO. `src/nuvem/copia_local.py` resolve isso sem perder a segurança:

- **`liberar`** apaga a cópia local de um arquivo só depois de **baixar o blob inteiro e recalcular o SHA-256**. O hash dos metadados diz o que foi enviado, não o que está armazenado. Se o blob falta ou difere, ou se o arquivo local difere do manifesto, ele fica. Sem `--confirmar`, é só um ensaio.
- **`trazer --fonte`** baixa o que está no manifesto e falta na pasta, conferindo o SHA-256 antes de gravar.
- **A silver se recusa a ser refeita** quando faltam originais do manifesto. A do SIH é refeita por inteiro, e meses ausentes se perderiam; a da RAMQAr aceita `--parcial`, porque cada planilha tem arquivo próprio.
- **O download do SIH e a carga da RAMQAr** consultam o manifesto quando o original não está na pasta: o primeiro não baixa de novo o que já está no Azure, e a segunda não recarrega o banco inteiro.

Com a cópia local liberada, o Azure passa a ser o único lugar com todos os originais. As defesas são a exclusão reversível de blobs e de contêineres (**30 dias**, ajustada pelo PO em 23/12/2026; o padrão era 7), o manifesto no Git e a possibilidade de baixar de novo da fonte (menos a planilha de flags, recebida por e-mail).

Conferido em 23/12/2026, na máquina do PO: o ensaio listou 255 arquivos (790,6 MB), e a fonte `rmps` foi conferida no Azure, liberada e trazida de volta.

## Consequências

### Positivas

- A bronze sai do computador do PO e fica protegida contra a perda dele, por pelo menos um ano, sem custo esperado.
- Um caminho claro para o banco na nuvem, que destrava os boletins automatizados.
- O PO aprende as duas nuvens com projetos reais, e a escolha da principal passa a ser baseada em medidas.

### Riscos e cuidados

- **Matrícula:** a conta do Azure depende de o PO ser aluno do Senac. Ao se formar, a oferta não é renovada. Defesa: o manifesto (nome, origem, data e SHA-256 de cada arquivo) versionado no Git e a receita para baixar de novo do IEMA; antes do fim, migrar ou fazer o upgrade.
- **Diretório institucional:** o Senac pode não permitir registrar aplicativos no Entra ID. Nesse caso, a credencial federada do GitHub fica numa identidade gerenciada atribuída pelo usuário, que vive dentro da assinatura do PO.
- **Dois lugares com os mesmos dados de chuva:** sem a regra da fonte única, surgiriam dois números para a mesma chuva. Nenhum produto lê do GCP.
- **Fim do teste do GCP:** em fevereiro de 2027, o PO decide entre o upgrade (com orçamento) e encerrar o laboratório. Nada público depende dele.
- **Créditos do plano Google:** ainda não confirmado se cobrem o Cloud Storage e o BigQuery depois do teste, nem se exigem a conta paga.
