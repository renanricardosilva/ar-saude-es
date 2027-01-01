# ADR 0014: Planilhas do IEMA direto na nuvem

- **Status:** Aceito
- **Data:** 01/01/2027
- **Decisões de:** Renan Ricardo Silva (PO): os dados brutos vão direto para a nuvem (25/12/2026)
- **Issue:** #67

## Contexto

As planilhas da RAMQAr e da poeira sedimentável eram baixadas à mão, no computador do PO. Uma publicação nova só entrava quando alguém lembrava de olhar. O IEMA também troca arquivos: corrige dados já publicados e muda o nome da planilha parcial do ano a cada atualização.

Conferido antes de desenhar, em 01/01/2027:

- **Acesso:** o GitHub Actions alcança as páginas e baixa as planilhas, identificando-se como este projeto. Nenhum dos dois endereços tem `robots.txt`.
- **Poeira:** a página da RMPS não traz link de planilha. O botão "Download de dados" do painel do IEMA leva a um endereço fixo, e o arquivo de lá tem o mesmo SHA-256 do que o PO baixou em novembro.
- **Data de alteração:** o site das planilhas da RAMQAr devolve a hora da consulta, e não a da publicação. Não serve para saber se algo mudou.

## Decisão

1. **Um workflow diário** (`.github/workflows/atualiza-iema.yml`), com o mesmo desenho da [ADR 0011](0011-sih-processado-na-nuvem.md): baixa, grava no contêiner `bronze` e abre um PR com o manifesto.
2. **RAMQAr:** lê a tabela da Grande Vitória e compara o **tamanho** de cada planilha com o manifesto. Só baixa o que é novo ou mudou.
3. **Poeira:** a planilha tem 0,25 MB. É baixada sempre e comparada pelo conteúdo.
4. **Nenhuma versão se perde.** Antes de um arquivo ser trocado, o antigo é copiado para `anteriores/<início do SHA-256>/<caminho>`, com a cópia conferida e registrada no manifesto. Vale para todas as fontes, inclusive o SIH. Se a cópia falha, nada é sobrescrito.
5. **Planilha substituída por outra de nome diferente** (a parcial de 2026 a cada publicação) também vai para os anteriores, e a leitura a ignora. As duas cobrem as mesmas horas; lidas juntas, a antiga poderia prevalecer.
6. **Mudança inesperada termina em erro:** tabela que some, link que não leva a uma planilha, planilha que desaparece sem outra do mesmo ano no lugar, ou página de erro no lugar do arquivo. Nada é adivinhado.
7. **As recusas do site são respeitadas:** um acesso negado não é repetido nem contornado, e a execução falha.
8. **Cada workflow só mexe nas suas linhas do manifesto.** Com dois abrindo PRs, um poderia desfazer o que o outro já levou à `main`.

## Conferência (01/01/2027)

[Execução 53162154060](https://github.com/renanricardosilva/ar-saude-es/actions/runs/53162154060), no GitHub Actions, com o site real:

- **Rodada normal:** nenhuma novidade, e nada baixado além da planilha da poeira.
- **Conteúdo de tudo:** as 25 planilhas da RAMQAr e a da poeira têm o SHA-256 do manifesto. Nada mudou no site desde as baixadas à mão.
- **Troca simulada:** com a parcial de 2026 registrada sob outro nome, a atual foi baixada e a registrada passou para os anteriores.

## Alternativas consideradas

| Alternativa | Por que não |
| :--- | :--- |
| Baixar tudo todo dia e comparar o conteúdo | 420 MB por dia do site do IEMA para quase nunca achar novidade. Fica como opção manual |
| Ler a poeira direto do painel do Power BI | Perderia a cor das células, que diz a situação de cada medição |
| Confiar só nos 30 dias de recuperação do Azure | Depois do prazo, a versão antiga some |
| Apagar a planilha substituída | O projeto deixaria de conseguir refazer um resultado antigo |

## Limites

- **Uma correção que não mude o tamanho do arquivo passa despercebida** na RAMQAr. É improvável nos `.xlsx`, que são comprimidos, e possível nos `.xls` de 2001 a 2017. O disparo manual com `conferir` baixa tudo e compara o conteúdo.
- **2018 e 2019** não têm planilha na página, só páginas com os dados por mês. As duas que o projeto usa foram obtidas pelo PO.
- **As redes Sul e Norte** ficam fora, como no resto do projeto.
- **Depois do merge do manifesto, a silver, o banco e a gold são refeitos à mão**, enquanto o banco estiver no computador do PO.
- **Ainda não exercitado com uma publicação real:** a troca de uma planilha por outra foi testada com o manifesto alterado de propósito.
