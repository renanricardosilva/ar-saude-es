# ADR 0005: Banco compartilhado com o chuva-es (esquema `ar`, dimensões conformadas)

- **Status:** Aceito
- **Data:** 18/12/2026
- **Decisão de:** Renan Ricardo Silva (PO)
- **Issue:** #19

## Contexto

O [chuva-es](https://github.com/renanricardosilva/chuva-es) mantém o banco `ambiental_es` (PostgreSQL/PostGIS), pensado desde o início como um banco ambiental geral do ES. A ADR 0003 de lá define um modelo dimensional com:

- uma tabela de fatos de medições horárias em formato longo (`f_medicao`);
- dimensões de estação, variável, fonte, município e regionalização, todas no esquema `public`.

A mesma ADR prevê dois caminhos para dados novos:

- variáveis da mesma natureza (medições em pontos de monitoramento) entram como linhas novas da `dim_variavel`;
- processos diferentes ganham uma tabela de fatos própria, que compartilha as dimensões de geografia e de fonte.

A RAMQAr fica no meio. É a mesma natureza (estação, parâmetro, hora), mas a silver ([ADR 0002](0002-regra-de-validade-dos-dados.md) e [ADR 0003](0003-contrato-da-silver-e-horario.md)) tem atributos que a `f_medicao` não tem: `valor_bruto`, `flag`, `classe_flag`, `censurado` e `origem` (validado ou preliminar).

O volume também pesa. A silver de 2001 a jun/2025 tem 13.258.881 linhas (conferido em 18/12/2026), mais de três vezes as cerca de 3,6 milhões de medições do chuva-es.

## Decisão

1. **Esquema próprio `ar`, com fatos próprios:** `ar.f_medicao_ar`, com as colunas da silver, chave estação + variável + hora de início (UTC) e uma referência à carga que gravou cada linha.
2. **Dimensões conformadas:** as estações da RAMQAr entram na `public.dim_estacao` (fonte IEMA na `public.dim_fonte`), e os parâmetros na `public.dim_variavel`. Variáveis que o chuva-es já tem são reaproveitadas: a chuva da RAMQAr usa `precipitacao` e a temperatura usa `temperatura_ar`. As outras 20 entram como variáveis novas.
3. **Extensões no esquema `ar`** para o que é só do ar:
   - `ar.dim_estacao_ar`: rede, região, código na API, origem da coordenada e período com medições válidas;
   - `ar.dim_variavel_ar`: código da silver, categoria e se a variável é circular (direção do vento).
4. **Manifesto de ingestão** (`ar.manifesto_ingestao`): uma linha por carga de um arquivo de origem, com nome, SHA-256, linhas e período. O hash é o da planilha original na bronze; sem ela (no CI, por exemplo), é o das partes da silver, e a coluna `hash_de` diz qual foi usado.
5. **Carga idempotente e transacional,** por arquivo de origem (`python -m src.database.carga_ramqar`):
   - COPY para uma tabela temporária, conferência contra as dimensões e upsert pela chave;
   - estação, parâmetro ou unidade que não batem com as dimensões fazem a carga daquele arquivo parar sem gravar nada;
   - o dado validado nunca é substituído pelo preliminar (ADR 0003);
   - um arquivo é pulado quando a planilha original **e o conteúdo da silver** são os da última carga dele, e `--forcar` recarrega. Até 30/12/2026, só a planilha contava: quando a regra de leitura mudou, em 23/12, o banco ficou com dois `-9999` que a silver já descartava (#78);
   - só são gravadas as linhas novas ou diferentes, e as que saíram da silver saem do banco;
   - o banco recusa `99999` e `-9999` como valor validado;
   - `--conferir` faz a mesma carga e a desfaz no fim, o que mostra quantas linhas do banco diferem da silver.
6. **Carga completa** da silver (decisão do PO), com o tamanho medido antes numa carga de um ano.

## Alternativas consideradas

- **Esquema `ar` isolado,** com estações e parâmetros próprios ligados ao `public` só pelos municípios. É o mais simples e não toca nas tabelas do chuva-es. Foi descartado porque a mesma variável (chuva, temperatura) e o mesmo lugar ficariam em cadastros diferentes, o que dificulta cruzar chuva e poluição e contraria as dimensões conformadas da ADR 0003 do chuva-es.
- **Tudo na `f_medicao`:** exigiria colunas de flag na tabela do chuva-es, que nunca as usaria, e mudaria outro repositório.
- **Carregar só os poluentes e a meteorologia da análise de saúde:** economizaria cerca de metade do espaço (os parâmetros fora dessa lista somam 6,3 milhões de linhas), mas o banco deixaria de espelhar a silver, e a seleção precisaria de justificativa. O espaço em disco será tratado com o armazenamento em nuvem (#37), prioridade da Sprint 3.

## Consequências

### Positivas

- Chuva do INMET e chuva da RAMQAr estão na mesma variável, e as estações dos dois projetos estão na mesma tabela, com o mesmo município. Os cruzamentos por lugar e por tempo saem em SQL, sem tabela de correspondência.
- As views e o painel do chuva-es não mudam: eles leem a `f_medicao`, que a carga do ar não toca.
- Cada linha de medição aponta para a carga que a gravou, e cada carga para o arquivo original e seu hash: dá para saber de onde veio cada número.

### Riscos e cuidados

- **Acoplamento:** o ar-saude-es depende de o banco do chuva-es existir. O `sql/01_esquema_ar.sql` para com uma mensagem clara se as tabelas de lá não existirem. O CI cria o banco de teste com o SQL do próprio chuva-es (branch `main`): uma mudança de esquema lá que quebre a carga do ar aparece aqui.
- **Restrição da agregação:** a `dim_variavel` só aceita `soma` ou `media`, e a direção do vento não pode ser agregada por média aritmética. Ela entra como `media`, marcada como `circular` na `ar.dim_variavel_ar`; a camada gold (#23) precisa usar a média vetorial. Uma terceira opção na restrição do chuva-es fica como sugestão para lá.
- **Variável existente com outra unidade:** se a `precipitacao` ou a `temperatura_ar` do chuva-es mudarem de unidade, a carga para com um erro, em vez de misturar unidades.
- **Espaço:** a carga completa ocupa 1.649 MB com os índices (medido em 18/12/2026). Recargas forçadas deixam linhas mortas, e a carga roda `VACUUM (ANALYZE)` no fim.
- **Estações na orla:** o município é o polígono que contém a estação, como no chuva-es. Se a estação cair fora da malha do IBGE (aterros, ilhas), vale o município mais próximo até 2 km. As que sobrarem sem município são listadas no fim da carga.
- **Coordenadas:** a RGV7 e a RGV10 não estão na API; as coordenadas delas vêm da Tabela 6 do Relatório Anual da Qualidade do Ar 2024 do IEMA (UTM, SIRGAS 2000, fuso 24S), convertidas para latitude e longitude ([inventário de fontes](../fontes.md#coordenadas-das-estações)).

## Como verificar

**Carga completa no banco do PO** (18/12/2026): 25 arquivos, de 2001 a jun/2025, em 14 minutos.

| Conferência | Silver | Banco |
| :--- | ---: | ---: |
| Linhas | 13.258.881 | 13.258.881 |
| Valores válidos | 12.456.316 | 12.456.316 |
| Flag inválida | 802.225 | 802.225 |
| Flag fora da legenda | 340 | 340 |
| Soma dos valores validados | 1.084.707.932,17 | 1.084.707.932,17 |

- Nenhuma hora aparece em dois arquivos: a soma das linhas de cada carga é igual ao total.
- As 17 estações ficaram ligadas a um município. As da Grande Vitória batem com a Tabela 6 do relatório anual de 2024 do IEMA.
- O período com medições válidas bate com o início de operação do relatório: RGV5 desde 2005, RGV9 desde 2011 e RGV10 desde 2023.
- O manifesto registrou o SHA-256 da planilha original (`hash_de = bronze`), e a segunda carga de 2024 foi pulada.

**Desenvolvimento** (num PostgreSQL 16 com PostGIS 3.4, com as tabelas criadas pelo SQL do chuva-es, carregando 2023 e 2024):

- linhas no banco = linhas da silver (1.906.097), valores válidos = 1.452.657 nos dois, e a soma dos `valor_validado` é a mesma (121.019.361,15);
- a segunda carga foi pulada pelo SHA-256; a carga forçada substituiu as linhas sem duplicar;
- os testes de `tests/test_carga_ramqar.py` cobrem idempotência, validado × preliminar, recusa de dados fora das dimensões (sem gravar nada), conflito de unidade com o chuva-es, município na orla e período das estações; dois deles foram conferidos introduzindo o erro e vendo o teste falhar.
