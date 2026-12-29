# ADR 0012: Banco de dados no Azure

- **Status:** Aceito
- **Data:** 29/12/2026
- **Decisões de:** Renan Ricardo Silva (PO)
- **Issue:** #59

## Contexto

O banco `ambiental_es` roda no computador do PO. Em 29/12/2026 ele ocupa 2.601 MB, em PostgreSQL 18.1 com PostGIS 3.6.2. Enquanto estiver lá, painel e boletim dependem de uma máquina ligada, e o disco do PO tem pouco espaço. A [ADR 0006](0006-nuvem-para-a-bronze.md) já previa um PostgreSQL gerenciado.

Conferido antes de decidir, em 29/12/2026:

- **Região e tamanho:** `Standard_B1ms` aparece na lista de tamanhos do Chile Central para a assinatura Azure for Students (`az postgres flexible-server list-skus`).
- **Custo:** com a região Chile Central, a tela de criação do portal estima US$ 22,52 por mês (US$ 17,37 de computação e US$ 5,15 de disco) e marca como gratuitas 750 horas de B1ms e 32 GB por mês. O mês mais longo tem 744 horas. No Canada Central, a mesma configuração sairia por US$ 17,56.

## Decisão

1. **Azure Database for PostgreSQL, servidor flexível**, no Chile Central e no grupo `rg-ambiental-es`: PostgreSQL 18, `Standard_B1ms` (1 vCore, 2 GiB), 32 GiB de disco, sem alta disponibilidade.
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
| Ligar só quando usar | Sem cobrança, não economiza. Pagando, cerca de 80 h por mês sairiam por uns US$ 7, porque o disco é cobrado mesmo com o servidor parado; e o Azure religa sozinho um servidor parado há 7 dias |
| Liberar os serviços do Azure no firewall | Abriria a porta de rede para recursos de outros clientes do Azure; restaria só a senha |
| Rede privada | É a mais segura, mas exige VPN e pode ter custo extra |
| Canada Central | Sairia US$ 4,96 por mês mais barato sem a gratuidade, mas com ela o custo é o mesmo, e o banco ficaria longe da bronze e da silver, com cobrança pela transferência entre regiões |
| Manter o banco só no computador | Não serve painel nem boletim automático |

## Limites

- **A gratuidade ainda não está provada.** O aviso do portal é um indício; a prova é a análise de custos dos primeiros dias. Ela também tem prazo: 12 meses, segundo a página da oferta para estudantes.
- **O IP da casa do PO pode mudar.** A conexão passa a falhar por tempo esgotado, e a regra precisa ser atualizada no portal.
- **O GitHub Actions não alcança o servidor.** Automatizar a gold vai exigir rever o item 3.
- **PostGIS:** a documentação do Azure indica a versão 3.6.1, um pouco anterior à do computador. A cópia (#60) confere se há efeito.
- Este servidor ainda não substitui o banco local: a cópia e a conferência são da #60.

## Como verificar

`python -m src.database.servidor_azure` lê do próprio servidor a versão, o PostGIS, a criptografia e o tamanho, e reprova se faltar PostGIS ou criptografia.
