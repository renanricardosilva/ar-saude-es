# ADR 0013: Método da análise entre poluição e internações

- **Status:** Aceito
- **Data:** 31/12/2026
- **Decisões de:** Renan Ricardo Silva (PO)
- **Issue:** #61
- **Ajuste de período:** ainda em 31/12/2026, antes de qualquer resultado (PO): 2023 a jun/2025 passou de teste para o período principal, e a poeira vai até o dado mais recente

## Contexto

A primeira fase do projeto termina com uma primeira resposta à pergunta do README: nos dias seguintes a mais material particulado, há mais internações respiratórias na Grande Vitória?

Com muitas escolhas possíveis (poluente, dias, idade, controles), quem escolhe depois de ver os resultados acaba achando alguma associação. Por isso o método é **escrito e publicado antes** da primeira rodada. Até esta data, nenhuma associação entre poluição e internações foi calculada no projeto. O que sustenta as escolhas:

- o [retrato das séries](../../notebooks/01-retrato-das-series.ipynb), com cada série sozinha;
- a [revisão da literatura](../revisao-da-literatura.md);
- o [desenho da análise](../../notebooks/02-desenho-da-analise.ipynb), que mede o que os dados conseguem detectar, com internações simuladas.

## Decisões do PO

| Tema | Decisão |
| :--- | :--- |
| **Resultado principal** | MP10 × internações respiratórias não eletivas, todas as idades |
| **Secundários em destaque** | PTS e MP2,5, por dia; **poeira sedimentável, por mês**, com PTS e MP10 na mesma conta |
| **Período principal** | jan/2001 a fev/2020 **e** jan/2023 a jun/2025, com cada trecho também separado e a explicação sobre a pandemia (abaixo) |
| **Período da poeira** | abr/2009 a fev/2020 **e** jan/2023 até o mês mais recente com internações completas (hoje, jun/2026) |
| **Dias depois da poluição** | Média do dia e dos cinco anteriores (0 a 5) |
| **Dia 1º do mês** | Fora da análise diária. Na mensal, **conta no mês anterior** |
| **O que conta como associação** | Três exigências juntas: intervalo, testes de sensibilidade e controles negativos |

## Análise diária

**Internações:** não eletivas pelo SUS, de residentes em Vitória, Serra, Vila Velha e Cariacica (ADR 0009). Principal: respiratórias (CID J00 a J99). Secundárias: faixas de 0 a 4, 5 a 19, 20 a 59 e 60 anos ou mais; e circulatórias.

**Exposição:** em cada estação, o valor do dia menos a média dela naquele ano (com pelo menos 180 dias); depois, a média das estações; por fim, a média de 0 a 5 dias, com pelo menos cinco dos seis valores. Assim, uma estação que entra ou sai não cria um salto. A média é a do ano, e não a do mês, para que a conta não quebre na virada do mês.

| Poluente | Papel | Período |
| :--- | :--- | :--- |
| MP10 | Principal | jan/2001 a fev/2020 e jan/2023 a jun/2025 |
| PTS | Secundário em destaque | jan/2001 a dez/2018. Não há dado de 2019 a 2022, e depois sobra uma estação |
| MP2,5 | Secundário em destaque | jan/2015 a fev/2020 e jan/2023 a jun/2025 (2014 tem só 112 dias). O nível muda entre os trechos, mas dias de um nunca são comparados com os do outro |
| SO₂ | Secundário | jan/2001 a fev/2020 e jan/2023 a jun/2025 |

**Modelo:** Poisson condicional com dispersão extra. Cada dia é comparado com os outros do **mesmo ano, mês e dia da semana**.

| O que pode confundir | Como é tratado |
| :--- | :--- |
| Tendência, estação do ano e a queda de 2005 | Pelo estrato: só se comparam dias do mesmo mês |
| Dia da semana | Pelo estrato |
| Temperatura e umidade | Média de 0 a 3 dias, com curva suave de 3 graus de liberdade cada, medidas como a exposição |
| Feriados | Indicador: nacionais, segunda e terça de Carnaval, Sexta-feira Santa, N. S. da Penha e Corpus Christi |
| Datas administrativas | Sem o dia 1º |
| Pandemia | Mar/2020 a dez/2022 fora do período principal |

**Medida de efeito:** variação percentual das internações por dia, com intervalo de 95%, por +10 µg/m³ (para comparar com outros estudos) e pela oscilação típica do poluente (para comparar os poluentes entre si).

## Análise mensal: a poeira sedimentável

O PO pediu que a poeira entre, mesmo numa comparação mais grosseira: ela é a maior demanda da sociedade sobre a qualidade do ar na região.

- **Poeira:** cada ponto da RMPS dividido pela própria média do período; o valor do mês é a média dos pontos, com pelo menos cinco. Dois números, com todas as medições e só com as sem interferência (ADR 0010).
- **PTS e MP10:** a mesma conta, com pelo menos 20 dias válidos por estação no mês. O PTS vai até dez/2018 e o MP10, até jun/2025, como na análise diária.
- **Período:** abr/2009 a fev/2020 e jan/2023 a jun/2026. São 150 meses com poeira, temperatura e umidade. A RMPS já tem dados até set/2026, mas as internações dos últimos meses ainda chegam incompletas; quando fecharem, os meses novos entram, com a data da atualização registrada. A série da poeira sozinha é mostrada inteira, inclusive na pandemia.
- **Internações do mês:** do dia 2 ao **dia 1º do mês seguinte**, divididas pelo número de dias. Além da data administrativa, uma internação no dia 1º reflete o ar dos dias anteriores, que são do mês que acabou.
- **Modelo:** Poisson com dispersão extra, com controles de ano, mês do ano, temperatura e umidade. Sem o mês do ano, a conta sairia torta: a poeira é maior de setembro a dezembro, e as respiratórias, em abril e maio.
- **Intervalo calibrado por simulação** (1.000 séries, autocorrelação de 0,45 entre meses). Com o erro usual, o modelo acusaria um efeito inexistente em cerca de 10% das vezes, e não 5%.
- **Medida de efeito:** por +20% de poeira e pela oscilação típica.
- **Também se responde, só com dados do ar:** nos meses com mais poeira no chão, há mais partículas no ar? No desenho, a correlação já sem ano e estação foi de 0,23 com PTS (0,01 a 0,41) e de 0,33 com MP10 (0,14 a 0,53).

**O resultado mensal é sempre apresentado como indício**, mesmo que cumpra as exigências: um valor por mês não diz em que dia a poeira caiu, e meses diferem em muitas coisas além da poeira.

## O que conta como associação

O MP10 principal só é chamado de **associação** se cumprir as três:

1. o intervalo de 95% não inclui o zero, com efeito positivo;
2. o sinal se mantém em todos os testes de sensibilidade marcados com ● abaixo;
3. os dois controles negativos não mostram efeito (o intervalo de cada um inclui o zero).

| Resultado | Como se escreve |
| :--- | :--- |
| Cumpre as três | "Associação" |
| Cumpre a 1, mas não a 2 ou a 3 | "Indício, sem confirmação", com o que falhou |
| O intervalo inclui o zero | "Inconclusivo", com os efeitos que o intervalo ainda permite. **Nunca "sem efeito"** |
| Intervalo todo negativo | Relatado como está, com a busca do erro ou do confundimento que o explique |

Os secundários são **todos** publicados, com quantos foram testados. Sozinhos, não mudam a resposta à pergunta principal.

**Controles negativos**

- **Internações respiratórias eletivas:** são marcadas com antecedência e não deveriam responder à poluição da semana.
- **Poluição do dia seguinte**, no mesmo modelo da exposição real: não pode causar internação da véspera. Se aparecer associada, sobrou algo sem controle ([Flanders 2011](https://doi.org/10.1097/EDE.0b013e3181fdcabe)). O teste falha em alguns casos: passar nele não prova que não há confundimento.

**Testes de sensibilidade**

| | Teste |
| :--- | :--- |
| ● | Curva suave de tempo (7 graus de liberdade por ano) e dia da semana, no lugar do estrato |
| ● | Média de 0 a 1 dia |
| ● | Com o dia 1º |
| ● | Sem os hospitais 2465752 e 2486199, onde se concentra o excesso do dia 1º |
| ● | Temperatura com 6 graus de liberdade |
| ● | MP10 ajustado por SO₂ |
| ● | Só jan/2001 a fev/2020 |
| | Só jan/2023 a jun/2025. É sempre publicado, mas não entra na regra do sinal: com 778 dias, o sinal pode virar por acaso |
| | Cada defasagem de 0 a 5 dias, separada |
| | Com a pandemia no período |
| | Só 2001 a 2006, para comparar com Freitas 2016 |
| | Média regional simples, sem corrigir a troca de estações |
| | Com o resíduo da véspera, se a autocorrelação passar de 0,1 |
| | Mensal: dia 1º no próprio mês e fora; só pontos sem interferência; poeira do mês seguinte como controle negativo |

## Detalhes da conta, fixados antes da rodada

Escritos em 01/01/2027, na #63, antes de qualquer resultado. Não mudam o método; dizem como fazer o que o texto deixava em aberto. O código está em [`src/analise/metodo.py`](../../src/analise/metodo.py), testado com internações simuladas.

| Ponto | Como foi feito |
| :--- | :--- |
| **Curva suave de tempo** | B-splines cúbicas, 7 graus de liberdade por ano, uma curva para cada trecho (até fev/2020 e de 2023 em diante), nos mesmos dias do modelo principal |
| **Poluição do dia seguinte** | O valor só do dia seguinte entra na mesma conta que a média de 0 a 5 dias; olha-se o coeficiente dele |
| **MP10 ajustado por SO₂** | Os dois na mesma conta, cada um com a média de 0 a 5 dias |
| **Cada defasagem separada** | Um modelo por dia, de 0 a 5, com o valor só daquele dia |
| **Resíduo da véspera** | Zero quando a véspera não está na conta. O teste só roda se a autocorrelação passar de 0,1 |
| **Com a pandemia** | 2001 a jun/2025 sem interrupção; 2022 cai sozinho, por não ter temperatura nem umidade |
| **Sem os dois hospitais** | Contagem refeita a partir da silver das internações, com as mesmas regras da gold |
| **Poeira do mês seguinte** | Na mesma conta que a do próprio mês; olha-se o coeficiente dela |
| **Trechos separados** | Também para MP2,5, SO₂ e poeira, sempre que o trecho tiver dados |
| **Oscilação típica** | Distância entre o primeiro e o terceiro quartil da exposição, nos dias de cada modelo |

## Registro das rodadas

| Data | O que rodou | Desvios | Resultado |
| :--- | :--- | :--- | :--- |
| 01/01/2027 (#63) | Tudo o que está previsto aqui, diário e mensal | Nenhum | [Indício, sem confirmação](../../notebooks/03-primeira-rodada.ipynb): +3,5% por +10 µg/m³ de MP10 (1,5 a 5,6), com os dois controles negativos mostrando efeito. Poeira mensal: inconclusivo |

## A pandemia

O período principal pula de março de 2020 a dezembro de 2022, porque a pandemia mudou as internações por motivos que não são a poluição:

- **Primeiro caíram, depois dispararam.** Contra a média do mesmo mês em 2015 a 2019, as respiratórias não eletivas foram de −35% em maio de 2020 a +109% em dezembro de 2020, com novo pico entre dez/2021 e jan/2022.
- **O ar e a rotina mudaram juntos.** Circulação de pessoas, busca por hospital e vírus em circulação variaram nas mesmas semanas. O modelo não tem como separar cada um.
- **2022 também fica fora por falta de dados:** não há temperatura, umidade nem MP2,5.

**O buraco no meio não atrapalha a conta:** cada dia só é comparado com dias do mesmo mês e ano, e, na análise mensal, cada ano tem o seu próprio nível.

**Por que parar em jun/2025:** desde jul/2025, MP10 e MP2,5 têm quedas exatas de 20% e 30% ainda sem explicação. A poeira vem de outra rede e segue até o dado mais recente.

**Consequência:** só 11% dos dias do resultado principal são de 2023 em diante. Ele junta as duas épocas e pesa mais para o passado; sozinho, não prova o que acontece hoje. Por isso os trechos também são publicados separados.

## O que os dados conseguem detectar

Menor efeito que seria reconhecido em 80% das vezes:

| Desenho | Dias ou meses | Por +10 µg/m³ | Na oscilação típica |
| :--- | ---: | ---: | ---: |
| MP10 × respiratórias | 6.859 dias | 2,9% | 1,6% (5,7 µg/m³) |
| MP10, só 2001 a fev/2020 | 6.081 dias | 3,1% | 1,8% (5,7 µg/m³) |
| MP10, só 2023 a jun/2025 | 778 dias | 8,9% | 4,9% (5,6 µg/m³) |
| PTS | 5.680 dias | 1,8% | 2,0% (10,7 µg/m³) |
| MP2,5 | 2.482 dias | 12,1% | 2,6% (2,3 µg/m³) |
| Poeira, por mês | 150 meses | não se aplica | 6,8% (de −19% a +21%) |

- **Um efeito como o de Freitas 2016** em Vitória (9,7%) seria reconhecido praticamente sempre.
- **Um como o da Grande São Paulo** (1,4%, Gouveia 2017), em cerca de um quarto das vezes. Um resultado inconclusivo é, portanto, bem possível, e será publicado do mesmo jeito.
- **O MP2,5 é secundário por falta de dados, e não de importância:** quanto menor a partícula, mais fundo ela chega no sistema respiratório ([relatório do IEMA sobre partículas sedimentadas](https://iema.es.gov.br/Media/iema/CQAI/Documentos/Relatorio_Final_Particulas_Sedimentaveis_RGV_revisado.pdf)), mas a série é curta e, até 2020, vem de duas estações.

## Regras da rodada

1. O modelo só roda com este documento na `main`.
2. Qualquer desvio é registrado aqui, com data e motivo, e o resultado do método original também é publicado.
3. Todos os resultados previstos são publicados, inclusive os que não mostrarem nada.

## Alternativas consideradas

| Alternativa | Por que não |
| :--- | :--- |
| MP10 e MP2,5 com o mesmo peso | O MP2,5 tem pouco mais de um terço dos dias; sozinho, quase sempre daria inconclusivo |
| Parar em fev/2020 | Foi a primeira escolha. Deixaria de fora os anos recentes sem ganho: a comparação é sempre dentro do mesmo mês. Fica como teste |
| Média de 0 a 1 dia | Mais precisa, mas perde os efeitos tardios e não se compara com os estudos de Vitória |
| Manter o dia 1º na análise diária | A mesma precisão, com internações comparadas com o ar do dia errado; fica como teste |
| Só o intervalo de 95% como critério | Mais simples, mas aceita com facilidade um resultado causado por outro fator |
| Curva suave de tempo como modelo principal | É o mais usado, mas exige escolher o quanto a curva se dobra; o estrato é mais fácil de explicar. Fica como teste |
| Poeira automática, por hora | Ainda não publicada pelo IEMA (#21) |

## Limites

- **Associação não é causa.** Mesmo cumprindo as três exigências, o estudo mostra que as duas coisas andam juntas depois dos controles.
- **A região, e não a pessoa.** Todos recebem o mesmo valor de poluição do dia; quem mora perto da fonte pode respirar outra coisa.
- **Só internações pelo SUS**, em hospitais do estado: casos leves e a rede privada ficam de fora.
- **Poucos fatores controlados.** Epidemias de gripe e outros vírus respiratórios, chuva e vento não entram; o estrato absorve só o que muda devagar.
- **Sem resposta sobre quem polui.** A análise não separa fontes.
