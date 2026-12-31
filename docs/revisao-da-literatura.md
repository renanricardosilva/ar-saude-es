# Poluição do ar e internações: o que outros estudos já fizeram

Revisão curta para apoiar o método da análise ([ADR 0013](decisoes/0013-metodo-da-analise.md)). Buscas em 31/12/2026, no PubMed e na web. Não é uma revisão sistemática: ela procura estudos na Grande Vitória, estudos brasileiros parecidos e referências de método.

## Em resumo

- **A pergunta já foi estudada em Vitória**, com dados de 2001 a 2010, e os estudos acharam associação entre MP10 e internações ou atendimentos respiratórios. O tamanho do efeito varia muito: de 2% a quase 10% por +10 µg/m³.
- **Fora daqui, os efeitos são menores.** Na Grande São Paulo, o conjunto dos municípios dá 1,4%.
- **As respiratórias respondem com mais clareza que as circulatórias**, nos estudos brasileiros lidos.
- **Sobre a poeira sedimentável, há um só estudo com internações em Vitória**, sem controle da estação do ano.
- **O que este projeto acrescenta:** período mais longo (2001 a jun/2025, sem a pandemia), método publicado antes do resultado, controles negativos, e a poeira com os mesmos controles.

## Estudos na Grande Vitória

| Estudo | Dados | Método | Resultado | Leitura |
| :--- | :--- | :--- | :--- | :--- |
| [Freitas 2016](https://doi.org/10.1590/S1518-8787.2016050005909) | Internações pelo SUS, 2001 a 2006; respiratórias em todas as idades e em menores de 5 anos; cardiovasculares acima de 39 | Poisson com curvas suaves (GAM); defasagens de 0 a 5 dias, isoladas e acumuladas; temperatura, umidade, dia da semana e feriados | Respiratórias, por +10 µg/m³ de MP10 acumulado em 0 a 5 dias: **+9,67%** (7,54 a 11,84); menores de 5: +6,60% (3,75 a 9,53); cardiovasculares: −0,49% (−2,46 a 1,52) | Inteiro |
| [Souza 2014](https://doi.org/10.1590/S0034-8910.2014048005078) | Atendimentos de menores de 6 anos num hospital infantil, 2005 a 2010 | GAM, com e sem componentes principais e autocorrelação | Por +10,49 µg/m³ de MP10: 2,0% no modelo usual e 3,0% no proposto; neste, o intervalo do risco vai de 0,991 a 1,09 | Inteiro |
| [Matos 2019](https://doi.org/10.1590/0102-311X00145418) | Atendimentos de emergência, 0 a 6 anos, 2005 a 2010 | GAM; médias móveis de 2 a 8 dias; por região e por estação | MP10 regional acumulado: +2,73% (0,00 a 5,53) em 6 dias e +3,29% (0,31 a 6,36) em 7 dias | Relato automático do texto |
| [Nascimento e Pereira 2019](https://estacio.periodicoscientificos.com.br/index.php/rbraf/article/download/742/664/900) | **Poeira sedimentável** de um ponto (Enseada do Suá) e internações respiratórias em Vitória, por mês, 2009 a 2018 | Correlação simples dentro de cada ano, sem controles | Correlações de −0,80 (2016) a +0,79 (2014), negativas em 6 dos 10 anos | Relato automático do texto |

**Leituras nossas, e não dos autores:**

- O intervalo do efeito acumulado de Freitas 2016 é bem mais estreito que o de um dia isolado do mesmo estudo (+4,40%, de 0,64 a 8,23, no próprio dia). Isso é incomum e pede cuidado ao comparar.
- Em Nascimento e Pereira 2019, os sinais trocados de um ano para o outro são o que se espera quando a estação do ano não é controlada: a poeira é maior de setembro a dezembro, e as internações respiratórias, em abril e maio ([retrato das séries](../notebooks/01-retrato-das-series.ipynb) e [desenho da análise](../notebooks/02-desenho-da-analise.ipynb)).

## Outros estudos

| Estudo | O que traz | Leitura |
| :--- | :--- | :--- |
| [Gouveia 2017](https://doi.org/10.11606/S1518-8787.2017051000223), Grande São Paulo, 9 municípios, entre 2000 e 2008 | Internações pelo SUS, MP10 acumulado em 0 a 5 dias, por +10 µg/m³: respiratórias **+1,4%** (0,9 a 1,9) no conjunto; menores de 5: +1,9% (1,2 a 2,5); cardiovasculares perto de zero | Métodos e resultados |
| [Liu 2019](https://doi.org/10.1056/NEJMoa1817364), 652 cidades | Mortes, média de 2 dias de MP10, por +10 µg/m³: +0,44% no total e +0,47% (0,35 a 0,58) nas respiratórias | Métodos e resumo |
| [Yu 2026](https://doi.org/10.1016/j.lanplh.2026.101526), 949 localidades, incluindo o Brasil | Internações respiratórias e MP2,5, por +10 µg/m³: risco 1,067 (1,060 a 1,074). A maior associação é com câncer (1,108), que não deveria responder em dias: para nós, um sinal de que sobra algo sem controle | Só o resumo |

## Referências de método

| Referência | O que usamos | Leitura |
| :--- | :--- | :--- |
| [Bhaskaran 2013](https://doi.org/10.1093/ije/dyt092) | Séries temporais em saúde ambiental: controle de tendência e estação, defasagens, dispersão extra, testes de sensibilidade; curva de tempo com cerca de 7 graus de liberdade por ano | Inteiro |
| [Armstrong 2014](https://doi.org/10.1186/1471-2288-14-122) | Poisson condicional por estrato de ano, mês e dia da semana. Dá a mesma estimativa do *case-crossover* e ainda admite dispersão extra e autocorrelação | Inteiro |
| [Flanders 2011](https://doi.org/10.1097/EDE.0b013e3181fdcabe) | Poluição do dia **seguinte** como sinal de confundimento que sobrou. Nas simulações dos autores, detecta bem alguns fatores e mal outros | Resumo e trechos do texto |

## Como ler esta página

- Os artigos indexados foram localizados pelo PubMed. Os DOIs foram conferidos no Crossref em 31/12/2026, e nenhum consta como retratado. O artigo de Nascimento e Pereira não tem DOI na página.
- "Relato automático" quer dizer que os números vieram de um resumo feito por ferramenta a partir do texto do artigo. Convém conferir no original antes de citar em outro lugar.
- **Abertos no PubMed Central:** [Freitas 2016](https://pmc.ncbi.nlm.nih.gov/articles/PMC4793970/), [Souza 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC4203070/), [Gouveia 2017](https://pmc.ncbi.nlm.nih.gov/articles/PMC5708266/), [Liu 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC7891185/), [Bhaskaran 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC3780998/), [Armstrong 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC4280686/) e [Flanders 2011](https://pmc.ncbi.nlm.nih.gov/articles/PMC3743227/).
