# ADR 0007: Silver de internações do SIH/SUS

- **Status:** Aceito
- **Data:** 22/12/2026
- **Decisões de:** Renan Ricardo Silva (PO): período e faixas etárias
- **Issue:** #22

## Contexto

O DATASUS publica um arquivo RD (AIH reduzida) por UF e mês. Em 22/12/2026 havia 226 arquivos do ES, de `RDES0801.dbc` a `RDES2610.dbc`, sem nenhum mês faltando (345,9 MB).

Uma amostra de 39 arquivos (janeiro e julho de cada ano, mais setembro e outubro de 2026; 795.728 registros) mostrou:

- **Layout:** cresce de 86 para 114 colunas entre 2008 e 2026, mas as 15 colunas usadas aqui existem em todos os arquivos, com o mesmo tamanho.
- **O mês do arquivo é o do processamento, não o da internação:** 42% das internações aparecem no arquivo do próprio mês e 98,6% até três meses depois.
- **`IDENT` 5** é a continuação de uma internação de longa permanência, com o mesmo número de AIH. Entre os registros com `IDENT` 1, nenhum número se repetiu.
- **Idade:** vem em dias, meses ou anos, conforme `COD_IDADE` (2, 3, 4; 5 = anos acima de 100).

## Decisão

1. **Período:** 2001 em diante, o mesmo início da RAMQAr. Decidido em duas etapas: 2008 em diante na #22 e 2001 a 2007 na #46.
2. **Uma linha por internação**, com `IDENT` 1. Se a mesma AIH, com a mesma data de internação, se repetir entre meses, fica a competência mais recente.
3. **Recorte** pelo diagnóstico principal: J00–J99 (`respiratoria`) e I00–I99 (`circulatoria`).
4. **A data é a da internação**, nunca a do arquivo.
5. **`mes_incompleto`** marca as internações dos três últimos meses da série, que ainda vão receber registros, e as anteriores ao primeiro arquivo, que só aparecem em parte. A gold deve excluí-las das séries.
6. **Faixas etárias:** <1, 1–4, 5–9, 10–19, 20–39, 40–59, 60–69, 70–79 e 80+. O PO pediu para separar infância, adolescência e os mais idosos; os cortes acompanham os grupos de 5 anos em que a população municipal costuma ser publicada, para permitir taxas. Somadas, dão menores de 5, 5–19, 20–59 e 60+. A idade em anos também fica guardada.
7. **Eletivas ficam, marcadas** (`eletiva`, caráter 01): respondem menos à poluição do dia, e a decisão de incluí-las é da gold.
8. **A data de nascimento não vai para a silver:** a idade basta.

### Alternativas para as faixas

| Opção | Por que não |
| :--- | :--- |
| Quatro faixas (<5, 5–19, 20–59, 60+) | Mistura bebês com crianças de 4 anos e esconde a diferença entre os idosos |
| Cortes em 12, 34, 50 e 65 anos | Dividem os grupos de 5 anos da população; seria preciso estimar o denominador |
| De 5 em 5 anos | Poucos casos por dia em cada município |

Na amostra, 72% das internações respiratórias de 5 a 19 anos são de 5 a 11, e a proporção com óbito, no recorte, sobe de 7,0% (60–69) para 10,6% (70–79) e 18,4% (80+).

### Contrato

Parquet em `data/silver/internacao/ano=AAAA/` (ano da internação), refeito por inteiro a cada execução. Chave: `n_aih` e `data_internacao`.

| Coluna | Conteúdo |
| :--- | :--- |
| `fonte` | `sih` |
| `n_aih` | Número da AIH |
| `data_internacao`, `data_saida` | Datas |
| `municipio_residencia`, `municipio_internacao` | Código do IBGE com 6 dígitos (sem o verificador) |
| `cnes` | Hospital; vazio até meados de 2003 |
| `cid`, `grupo` | Diagnóstico principal e o grupo do recorte |
| `idade_anos`, `faixa_etaria`, `sexo` | Perfil; `sexo` é `M` ou `F` |
| `obito`, `eletiva` | Lógicos |
| `competencia` | Mês de processamento, `AAAA-MM` |
| `mes_incompleto` | Regra 5 |
| `arquivo_origem`, `carregado_em` | Rastreabilidade |

## Primeira execução completa (22/12/2026, na máquina do PO)

- 226 arquivos, 4.595.409 registros lidos e **920.478 internações**: 495.981 circulatórias e 424.497 respiratórias; 140.928 eletivas; 14.510 em meses incompletos; nenhuma sem idade. A projeção a partir da amostra era de 916 mil.
- `n_aih` é único, e todos os dias de 01/01/2008 a 31/07/2026 têm internações.
- A regra dos três meses se confirma na série inteira: 98,7% das internações de jan/2008 a out/2025 aparecem até três meses depois.
- As respiratórias têm o pico em maio (média de 2.307 no mês) e o mínimo em fevereiro (1.327), e caem em 2020 (15.461, contra 22.029 em 2019), o que é compatível com a sazonalidade e com a pandemia.
- **Quebra em 2013:** o hospital de CNES 2358050, com 6.366 internações do recorte em 2012, some da base depois de fevereiro de 2013. Isso explica a maior parte da queda de 2012 para 2013 (de 49.964 para 42.902). Em 2012, 89% das internações dele no recorte eram eletivas; só com as não eletivas, a queda do estado é de 4% (de 38.756 para 37.354). A causa não está nos dados; a gold e a análise precisam tratar a entrada e a saída de hospitais.

## Extensão a 2001–2007 (25/12/2026, #46)

Os arquivos de jan/2001 a dez/2007 ficam na pasta `SIHSUS/199201_200712/Dados`: 84 arquivos, nenhum mês faltando, 1.410.143 registros. As regras acima valem para eles, com estas diferenças:

| Diferença | Tratamento |
| :--- | :--- |
| 60 colunas em jan/2001 e 75 em dez/2007, contra 86 em jan/2008 | As colunas usadas existem em todos, menos o `CNES`, que falta no início |
| `CNES` vazio até meados de 2003 | `cnes` nulo |
| AIH com 10 dígitos até 2005 e 13 desde 2006 | Texto, como publicado; nenhum número de 2001–2007 aparece nos arquivos de 2008 em diante |
| Quatro números de 2006 reaproveitados em outra pessoa, com outra data | A chave passa a ser a AIH **e** a data de internação |
| Códigos de caráter: a urgência era quase sempre `05` e vira `02` em 2008; havia `11`, eletiva em hospital-dia | `eletiva` vale para `01` e `11`, conforme a [tabela do DATASUS](http://siab.datasus.gov.br/DATASUS/index.php?area=0901&item=1&acao=13&noticia=7771) |

O significado do `01` se confirma nos dados: em jan/2001, 7% dessas internações começaram no fim de semana e 0,1% terminou em óbito, contra 20% e 2,8% no código `05`.

**Virada de 2007 para 2008, sem quebra:** as internações do recorte por mês passam de 2.719 (dez/2007) para 2.709 (jan/2008). O arquivo de jan/2008 é pequeno (9.502 registros, contra 18.836 em dez/2007), mas as internações daquele mês aparecem nos arquivos seguintes.

**Queda em 2005, sem explicação nos dados:** as internações não eletivas do recorte caem 12% de 2004 para 2005 (de 42.716 para 37.663), em 90% dos municípios e em muitos hospitais ao mesmo tempo. Não é a saída de um hospital, como em 2013. A análise precisa controlar a tendência de longo prazo.

## Leitura do `.dbc`

As bibliotecas `pyreaddbc` 2.0.4 e `datasus-dbc` 0.1.3 não têm versão pronta para o Python 3.14 no Windows. O projeto tem um leitor próprio, em Python puro (`src/ingestion/dbc.py`), com o algoritmo do `blast.c` (Mark Adler, licença zlib). Em 22/12/2026, a saída foi idêntica à do `datasus-dbc` em cinco arquivos de teste públicos, dois deles do DATASUS.

## Consequências

- O DATASUS republica arquivos: rodar de novo a ingestão e a silver atualiza os meses recentes.
- **Limites:** só internações pagas pelo SUS, em hospitais do ES. Capixabas internados em outros estados e na rede privada não aparecem. Há residentes de outros estados na silver; a gold filtra pelo município.
- Os códigos de município têm 6 dígitos; a ligação com a dimensão do banco, que usa a malha do IBGE, precisa tratar o dígito verificador.
