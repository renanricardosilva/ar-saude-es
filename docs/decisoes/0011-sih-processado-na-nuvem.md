# ADR 0011: Internações processadas na nuvem

- **Status:** Aceito
- **Data:** 28/12/2026
- **Decisões de:** Renan Ricardo Silva (PO)
- **Issues:** #54 (download, 28/12/2026) e #58 (silver, 29/12/2026)

## Contexto

Até a Sprint 3, os arquivos do SIH/SUS passavam pelo computador do PO antes de ir ao Azure, e atualizar a série dependia de alguém rodar três comandos. O disco do PO tem pouco espaço, e o DATASUS publica e republica meses.

Antes de desenhar, o risco maior foi testado: o GitHub Actions alcança o FTP do DATASUS (28/12/2026, [execução 52306943988](https://github.com/renanricardosilva/ar-saude-es/actions/runs/52306943988)). As duas pastas foram listadas, com 310 arquivos, e o `RDES2609.dbc` baixado lá tem o SHA-256 do manifesto.

## Decisão

1. **O download roda no GitHub Actions** (`.github/workflows/atualiza-sih.yml`), do DATASUS direto ao contêiner `bronze`, com o mesmo código usado no computador.
2. **O manifesto atualizado chega à `main` por um PR**, aberto pelo workflow e aprovado pelo PO.
3. **Execução diária**, embora a publicação seja mensal. O agendador do GitHub pula execuções ([ADR 0004](0004-gatilho-externo-da-coleta-iqar.md)); com uma tentativa por mês, um mês poderia se perder. Sem novidade, a execução só compara o tamanho dos arquivos.
4. **Falha não perde trabalho:** o que foi baixado sobe, o manifesto registra o que subiu, e só então a execução termina com erro. A seguinte retoma.
5. **Com um PR ainda aberto**, a execução seguinte parte do manifesto dele, para não baixar de novo os mesmos arquivos.
6. **Os testes do PR esperam um clique do PO** (*Approve workflows to run*). O GitHub segura os workflows de um PR aberto por robô, e o PR fica bloqueado até a autorização. Disparar os testes de outro jeito não desbloqueia (testado em 28/12/2026, no PR #72): o teste passa, mas a execução em espera continua segurando o merge.

### A silver na nuvem (29/12/2026, #58)

7. **A silver é refeita no GitHub Actions** (`.github/workflows/silver-sih.yml`) quando o manifesto ou as regras mudam na `main`: lê a bronze do Azure, confere cada arquivo com o manifesto e recusa rodar se faltar algum.
8. **Ela mora num contêiner próprio, `silver`** (decisão do PO). A bronze guarda originais que nunca mudam; a silver é refeita. Separadas, cada uma tem a sua permissão.
9. **Publicação por versões.** Cada execução grava numa pasta nova, confere o que ficou armazenado e só então troca o ponteiro `internacao/atual.json`. Uma falha no meio não afeta quem lê.
10. **Impressão digital.** O ponteiro guarda o SHA-256 do conteúdo, sem a hora da carga. Duas silvers iguais têm a mesma impressão, e uma igual à publicada não gera versão nova.
11. **A gold lê a silver do Azure**, direto para a memória. Para quem não tem acesso à conta, `--local` usa a pasta do computador.

## Alternativas consideradas

| Alternativa | Por que não |
| :--- | :--- |
| Rodar no computador, só pela memória | Não grava no disco, mas ainda depende da máquina e de alguém lembrar |
| Silver numa pasta do contêiner `bronze` | Dispensaria configuração, mas misturaria originais com o que é refeito, e daria ao processo da silver escrita sobre os originais |
| Sobrescrever a silver no lugar | Uma queda no meio deixaria anos novos misturados com antigos |
| Gravar o manifesto numa branch de dados, como a coleta do IQAr | Dispensaria a aprovação, mas o manifesto da `main` ficaria para trás, e é dele que o código depende |
| Commit direto na `main` | A `main` é protegida, e deve continuar assim |

## Permissões

- **No Azure:** a identidade `id-github-ar-saude-es`, que já existia, com papel só nos contêineres `bronze` e `silver` e entrada só a partir da `main`.
- **No GitHub:** o repositório precisa permitir que o GitHub Actions crie PRs (*Settings → Actions → General → Workflow permissions*). A mesma opção permite que ele aprove PRs. Hoje a `main` exige PR e teste verde, e não uma revisão, então a proteção não muda; se um dia exigir revisão, esta escolha precisa ser revista.

## Limites

- A comparação com o DATASUS é pelo **tamanho** do arquivo. Uma republicação com conteúdo diferente e exatamente o mesmo tamanho passaria despercebida. O disparo manual com um filtro baixa de novo e compara o SHA-256.
- Um arquivo republicado substitui o anterior no Azure. Desde 01/01/2027, a versão antiga fica guardada sem prazo, na pasta `anteriores` ([ADR 0014](0014-planilhas-do-iema-na-nuvem.md)); antes, só por 30 dias.
- Receber meses novos atualiza a silver sozinho, depois do merge do manifesto; a gold ainda é montada à mão, enquanto o banco estiver no computador do PO.
- As versões antigas da silver não são apagadas. Cada uma tem cerca de 20 MB.
