# ADR 0015: Painel no Power BI

- **Status:** Aceito
- **Data:** 01/01/2027
- **Decisões de:** Renan Ricardo Silva (PO)
- **Issue:** #64

## Contexto

O projeto tem 25 anos de séries diárias e não tinha onde vê-las. A análise entre poluição e internações ainda não rodou ([ADR 0013](0013-metodo-da-analise.md)), e o painel não pode antecipar a resposta.

## Decisões do PO

1. **Público principal:** a sociedade e a imprensa, com linguagem simples.
2. **Duas páginas, uma pergunta em cada:** "O ar passou do limite?" e "Quando as pessoas mais se internam?". O pó preto fica para depois, com a análise mensal (#81).
3. **Identidade visual:** a mesma do chuva-es (fundo escuro, azul e âmbar), pensando numa plataforma única.

## Decisões técnicas

- **Ar e internações em páginas separadas**, sem gráfico, filtro ou texto que junte os dois. O ⓘ da página das internações explica por quê.
- **Sem estação escolhida, o gráfico mostra a mais alta de cada dia.** O limite vale por estação, e a média regional esconderia uma ultrapassagem.
- **O limite vem do banco, pela data da medição** (ADR 0008), com norma, etapa e período de média no subtítulo.
- **Antes de 09/07/2024, o painel diz "não cadastrado"**, e não "sem limite": havia norma, que o projeto ainda não tem (#85).
- **Linhas retas entre um dia e outro.** O traço curvo, padrão do Power BI, sugere valores que não foram medidos.
- **Duas séries na mesma medida usam o mesmo eixo.** Na primeira versão, a média de 2015 a 2019 saía numa escala à direita e parecia muito menor do que era; viraram colunas lado a lado.
- **Internações por dia**, e não por mês, para comparar meses de 28 e de 31 dias. Só não eletivas e só meses completos.
- **Arquivo em texto (`.pbip`)**, versionado. Os dados ficam fora do Git. O endereço do banco é um parâmetro do modelo, num lugar só, para a troca para o Azure.

## Conferência (01/01/2027)

Valores lidos nos prints do painel, no computador do PO, e calculados em SQL por fora dele, na cópia do banco usada pelo assistente:

| Página e filtro | Item | Painel | SQL |
| :--- | :--- | ---: | ---: |
| MP10, 2026 | Dias acima do limite | 1 | 1 |
| | Maior valor (Ibes, 05/05/2026) | 115,8 | 115,76 |
| | Estações com dado, por dia | 0 a 7 | 0 a 7 |
| | Enseada do Suá, maior valor | 99,0 | 99,0 |
| NO₂, 2010 | Maior valor (Vila Capixaba) | 220,3 | 220,3 |
| Respiratórias, 2025 | Internações no ano | 6.064 | 6.064 |
| | Por dia, em média | 16,6 | 16,61 |
| | Por dia, de 2015 a 2019 | 14,5 | 14,49 |
| | Mês com mais (maio) | 23,5 | 23,52 |
| | Menores de 5 anos, por dia | 6,2 | 6,17 |

As outras seis estações do MP10 e as demais faixas de idade também batem.

## Limites

- **"Acima do limite" é um cálculo do projeto**, com dados públicos, e não uma declaração oficial.
- **MP10 e MP2,5 desde jul/2025** têm quedas exatas de 20% e 30% sem explicação; o ⓘ avisa.
- **Nem todo bairro tem estação**, e o painel ainda não mostra onde elas ficam (#86).
- **A opção escolhida nas listas é pouco visível** no tema escuro (#86).
- **Atualização manual**, no computador do PO. O painel não está publicado na internet.
