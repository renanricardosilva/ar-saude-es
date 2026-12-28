# 5. A poeira sedimentável

## O que é

É a poeira grossa, que **cai** em vez de ficar suspensa, conhecida na Grande Vitória como **pó preto**. O incômodo é visível, na varanda e no chão da casa. Por ser grande, ela tem um papel diferente do das partículas inaláveis do capítulo 2, que são as que interessam mais à pergunta de saúde.

Mede-se quanto cai numa área, durante um mês: **g/m² em 30 dias**. O limite estadual é de 10 desde 12/06/2025.

## A rede manual

A **RMPS** é a rede manual do IEMA. O projeto lê a planilha consolidada da Grande Vitória: **2.061 medições em 15 pontos**, de abr/2009 a set/2026 ([ADR 0010](../decisoes/0010-silver-da-poeira-sedimentavel.md)).

## Quando a cor é o dado

Na planilha, a situação de cada medição está na **cor da célula**: obras perto do ponto, área não pavimentada, valor abaixo do limite do método. Para quem lê, é claro; para um programa que só pega os números, some.

O leitor lê as cores a partir da **legenda da própria planilha** e as cruza com a aba de ocorrências. Se aparecer uma cor ou um ponto desconhecido, ele **para**, em vez de passar em branco. Foi assim que apareceu um segundo tom de amarelo, fora da legenda, em 40 células. As ocorrências mostraram que todas eram de obras.

## Os dois números

Uma medição com obra ao lado é válida, porque aquela poeira caiu mesmo. Mas ela conta também a obra, e não só a poluição da região. Decisão do PO: essas medições **ficam, marcadas**, e todo painel mostra **os dois números**, com e sem interferência.

A diferença aparece na comparação com o limite. De jul/2025 a set/2026, 17 das 142 medições passaram de 10 g/m², e só 9 delas não tinham interferência marcada. Dizer "17" ou "9" sem explicar seria contar meia história. É um cálculo do projeto, e não uma declaração oficial.

## Mesmo nome, outro lugar

A planilha chama os pontos de "RGV1", "RGV2"..., como as estações automáticas. A partir do 9, porém, os números **não coincidem**: o 9 da poeira é a Ilha do Boi, e o 9 da rede automática é a Cidade Continental. Por isso, aqui, os pontos têm código próprio, de `PMPS1` a `PMPS14`, mais o `PMPS_BC`.

> **Para fixar.** Por que não juntar a poeira sedimentável à série diária das internações?
>
> *Resposta:* porque ela é mensal. Um valor por mês não diz em que dia a poeira caiu, e a pergunta do projeto é sobre dias.
