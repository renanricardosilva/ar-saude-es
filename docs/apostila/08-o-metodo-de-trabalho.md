# 8. O método de trabalho

## Scrum para uma pessoa

O projeto segue o mesmo método do chuva-es, um Scrum adaptado para quem trabalha sozinho com uma IA ([`docs/processo.md`](../processo.md)). Ele virou uma skill pública, a [solo-scrumban](https://github.com/renanricardosilva/solo-scrumban).

- **Product Owner (PO):** Renan. Define prioridades e toma todas as decisões de produto.
- **Scrum Master e desenvolvedor:** um assistente de IA. Conduz os rituais, escreve código e textos, testa e registra. Só integra uma mudança ao código principal depois do "pode fazer o merge" do PO.

As sprints vão de segunda a sábado. Cada tarefa é uma **issue** com critérios de aceite, que vira um **pull request** com testes.

## O que os pontos medem

| Sprint | Pontos entregues | Sessões |
|---|---:|---:|
| 1 | 10 | 4 |
| 2 | 33 | 5 |
| 3 | 50 | 6 |

Na Sprint 3, o estimado somou 50 e o percebido, 40, com cerca de 5h35 do PO. Ficou claro que os pontos mediam um esforço de execução que já não era dele. Desde a Sprint 4, medem **o que cabe ao PO decidir e conferir, mais a incerteza**. Por isso, a velocidade daqui em diante não se compara com a de antes.

## Decisão escrita

Toda decisão importante vira uma **ADR**: contexto, decisão, alternativas descartadas e consequências. São dez até a Sprint 3. Elas respondem à pergunta que sempre volta: "por que fizeram assim?".

## Evidência, e não afirmação

- **Prever antes de rodar.** Antes de cada carga, o número esperado é escrito. Em 25/12/2026, a previsão das internações, 1.250.450, bateu na unidade. Quando não bate, há algo a aprender.
- **Conferir contra algo conhecido.** Silver com banco, SQL com Python, leitor próprio com biblioteca, relógio com o Sol.
- **Plantar o erro.** Um teste que nunca falhou ainda não provou nada: introduz-se o defeito e confere-se se o alarme toca.
- **Dizer o que não foi testado.** Tão importante quanto listar o que funcionou.

### Testar como alguém de fora

No fechamento da Sprint 3, a receita do README foi seguida num clone limpo, sem senhas nem dados locais. O download das internações trouxe **zero dos 310 arquivos**: o programa via no manifesto que eles já estavam no Azure e concluía que não precisava baixar. Funcionava para o PO e para mais ninguém. O teste agora faz parte de todo fechamento.

## Testes automáticos

No fim da Sprint 3, eram **157 testes**, 19 deles contra um PostgreSQL de verdade. Rodam a cada mudança, e o código principal só aceita mudanças com todos verdes. O banco de teste é criado com o SQL do próprio chuva-es: se algo mudar lá e quebrar aqui, o aviso vem antes do estrago.

## Segurança

O repositório é público. Senhas ficam fora do Git, os originais ficam no Azure, e a autenticação é sempre feita pelo PO, nunca pelo assistente.

> **Para fixar.** Todos os testes passaram. O dado está certo?
>
> *Resposta:* não necessariamente. Os testes provam que o código faz o que se espera dele. Que o dado está certo se prova comparando com a fonte.
