# ADR 0012: Banco de dados no Azure

- **Status:** Aceito
- **Data:** 29/12/2026
- **Decisões de:** Renan Ricardo Silva (PO)
- **Issue:** #59

## Contexto

O banco `ambiental_es` roda no computador do PO. Em 29/12/2026 ele ocupa 2.601 MB, em PostgreSQL 18.1 com PostGIS 3.6.2. Enquanto estiver lá, painel e boletim dependem de uma máquina ligada, e o disco do PO tem pouco espaço. A [ADR 0006](0006-nuvem-para-a-bronze.md) já previa um PostgreSQL gerenciado.

Conferido antes de decidir, em 29/12/2026:

- **Região e tamanho:** a primeira escolha foi o Chile Central, onde já estão a bronze e a silver. O tamanho `Standard_B1ms` aparece na lista da região (`az postgres flexible-server list-skus`), mas a criação falhou com `RegionalAllocationFailed`: não havia capacidade. Estar na lista mostra o que a região oferece, não o que ela tem disponível.
- **Custo:** a tela de criação do portal estima, por mês, US$ 17,56 no Canada Central (US$ 13,50 de computação e US$ 4,06 de disco) e US$ 22,52 no Chile Central. Nas duas, marca como gratuitas 750 horas de B1ms e 32 GB por mês. O mês mais longo tem 744 horas.

## Decisão

1. **Azure Database for PostgreSQL, servidor flexível**, no Canada Central (PO) e no grupo `rg-ambiental-es`: PostgreSQL 18, `Standard_B1ms` (1 vCore, 2 GiB), 32 GiB de disco, sem alta disponibilidade.
2. **Sempre ligado** (PO). Com a gratuidade, desligar não economiza, e painel e automações não dependem de alguém ligar o servidor.
3. **Acesso só do IP do PO**, por regra de firewall, com senha (PO). A opção "permitir serviços do Azure" fica desligada.
4. **Conexão criptografada e com o servidor conferido** (`sslmode=verify-full`): o certificado é verificado antes de a senha ser enviada. O código não aceita modo mais fraco.
5. **A senha não fica no repositório nem em arquivo.** O `.env.azure`, fora do Git, guarda só o endereço; a senha é pedida no terminal.
6. **Aumento automático do disco desligado.** O disco não pode ser reduzido depois, e passar de 32 GB gera cobrança.
7. **Backup automático de 7 dias**, sem redundância geográfica. O banco pode ser refeito a partir da bronze.
8. **Alerta de R$ 5 por mês mantido** (PO). Com gasto esperado perto de zero, ele avisa cedo se a gratuidade não valer. Se disparar, o servidor passa a ser ligado só quando usado.

## Alternativas consideradas

| Alternativa | Por que não |
| :--- | :--- |
| Ligar só quando usar | Sem cobrança, não economiza. Pagando, cerca de 80 h por mês sairiam por uns US$ 5,50, porque o disco é cobrado mesmo com o servidor parado; e o Azure religa sozinho um servidor parado há 7 dias |
| Liberar os serviços do Azure no firewall | Abriria a porta de rede para recursos de outros clientes do Azure; restaria só a senha |
| Rede privada | É a mais segura, mas exige VPN e pode ter custo extra |
| Esperar capacidade no Chile Central | Fica mais perto e junto da bronze e da silver, mas sem prazo, e a cópia do banco (#60) depende do servidor. Numa região no limite, um servidor desligado também pode ter dificuldade para voltar |
| Outro tamanho no Chile Central | O aviso de gratuidade é para o B1ms |
| Manter o banco só no computador | Não serve painel nem boletim automático |

## Limites

- **A gratuidade ainda não está provada.** O aviso do portal é um indício; a prova é a análise de custos dos primeiros dias. Ela também tem prazo: 12 meses, segundo a página da oferta para estudantes.
- **O IP da casa do PO pode mudar.** A conexão passa a falhar por tempo esgotado, e a regra precisa ser atualizada no portal.
- **O GitHub Actions não alcança o servidor.** Automatizar a gold vai exigir rever o item 3.
- **O banco e o Blob ficam em regiões diferentes.** Consultas pequenas e repetidas ficam mais lentas, e o que passar direto de uma região para a outra é cobrado. Hoje a gold passa pelo computador do PO, e a silver das internações tem cerca de 20 MB.
- **Versões mais novas que as do computador:** o servidor tem PostgreSQL 18.7 e PostGIS 3.6.4. A cópia (#60) confere se há efeito.
- Este servidor ainda não substitui o banco local: a cópia e a conferência são da #60.

## Como verificar

`python -m src.database.servidor_azure` lê do próprio servidor a versão, o PostGIS, a criptografia e o tamanho, e reprova se faltar PostGIS ou criptografia.

Do computador do PO, em 29/12/2026:

| Item | Resultado |
| :--- | :--- |
| PostgreSQL | 18.7 |
| PostGIS | 3.6.4 |
| Criptografia | TLSv1.3, com o certificado conferido |
| Codificação | UTF8 |
| Tamanho do banco vazio | 15 MB |
