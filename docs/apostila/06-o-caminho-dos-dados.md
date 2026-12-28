# 6. O caminho dos dados

## Três camadas

O projeto usa a **arquitetura medalhão** ([ADR 0001](../decisoes/0001-arquitetura-medalhao-e-ingestao.md)):

| Camada | O que guarda | Onde está (dez/2026) | Regra |
|---|---|---|---|
| **Bronze** | o arquivo original, como veio | Azure Blob Storage | nunca se altera |
| **Silver** | tabelas limpas e padronizadas, em Parquet | computador do PO | refaz-se a partir da bronze |
| **Gold** | séries prontas para a análise | PostgreSQL | refaz-se a partir da silver |

A vantagem aparece quando uma regra muda: corrige-se o código e refaz-se a silver. O original continua lá, intacto.

**Parquet** é um formato de arquivo que guarda a tabela por coluna, compactada. Ocupa muito menos do que a planilha e é lido muito mais rápido.

## Por que guardar o original

As fontes mudam. O IEMA troca flags suspeitas por definitivas; o DATASUS republica meses; endereços somem. Quem guarda só o resultado não consegue mais provar de onde ele veio.

O **manifesto** ([`manifesto_bronze.csv`](../../data/referencia/manifesto_bronze.csv)) registra cada arquivo: nome, tamanho, origem, data e **SHA-256**. O SHA-256 é uma impressão digital do conteúdo: se um único byte mudar, ela muda. Em 25/12/2026, eram 339 arquivos.

## A nuvem

Os originais ocupavam centenas de MB num computador com pouco espaço, e um defeito no disco levaria tudo. A decisão foi guardá-los no **Azure Blob Storage** ([ADR 0006](../decisoes/0006-nuvem-para-a-bronze.md)), pago com o crédito de estudante do PO. O Google Cloud ficou como laboratório do chuva-es, com uma avaliação das duas nuvens marcada para fev/2027.

### Apagar com segurança

"Enviei" não é o mesmo que "está lá". Antes de apagar a cópia local, o programa **baixa o arquivo inteiro do Azure e recalcula o SHA-256**. Só apaga se for idêntico. Na dúvida, fica. Do lado do Azure, uma exclusão pode ser desfeita por 30 dias.

### Entrar sem senha

O GitHub grava no Azure sozinho, sem nenhuma chave guardada. A técnica é a **credencial federada** (OIDC): a cada execução, o GitHub emite um crachá temporário dizendo "sou este repositório, nesta branch", e o Azure confere. Não há senha para vazar. A identidade só enxerga um contêiner, pelo princípio do **menor privilégio**.

## A coleta horária

A cada hora, um programa no **GitHub Actions** consulta a API do IQAr e guarda a resposta. Três lições vieram dela:

- **O agendador do GitHub não é um relógio.** Ele disparou em cerca de 5% das horas. Hoje, um serviço externo dá o gatilho, e o do GitHub ficou de reserva ([ADR 0004](../decisoes/0004-gatilho-externo-da-coleta-iqar.md)). Entre 13 e 15/12/2026, só há 5 coletas.
- **O que não se entende vai para a quarentena.** Uma resposta fora do formato é guardada à parte, e a execução falha de propósito. O erro aparece, e a prova não se perde.
- **Dados e código separados.** As coletas ficam numa branch própria, e a principal guarda só código.

## Rodar de novo sem medo

Todos os passos são **idempotentes**: repetir não duplica nem estraga. O download pula o que já existe, o envio compara o SHA-256 e a carga reconhece o arquivo já carregado. Se a internet cair no meio, basta rodar outra vez.

Há também travas. A silver **se recusa** a ser refeita se faltar algum original. Sem isso, os meses ausentes sumiriam em silêncio.

> **Para fixar.** O manifesto diz que o arquivo está no Azure, com o SHA-256 certo. Já posso apagar o meu?
>
> *Resposta:* ainda não. O manifesto diz o que foi **enviado**. É preciso baixar e conferir o que está **armazenado**.
