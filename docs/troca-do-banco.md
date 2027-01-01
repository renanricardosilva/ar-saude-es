# Plano da troca do banco para o Azure

**Situação em 30/12/2026:** o servidor do Azure guarda uma cópia. O banco do computador do PO continua valendo, e só ele recebe cargas. **Decisão do PO (30/12/2026):** a troca acontece quando o chuva-es terminar a sprint dele e os dois projetos puderem mudar juntos. O banco local fica guardado por mais uma sprint antes de ser apagado.

O banco é compartilhado com o [chuva-es](https://github.com/renanricardosilva/chuva-es): a troca só vale quando os dois projetos mudarem juntos. Se um continuar gravando no computador, os bancos se separam.

## Antes da troca

- [ ] Nenhuma carga em andamento nos dois projetos
- [ ] Cópia refeita no dia (`python -m src.database.copia_azure copiar --refazer`), com "Cópia aprovada" no fim
- [ ] Custo do servidor conferido na análise de custos do Azure

## O que muda

| Onde | Hoje | Depois |
| :--- | :--- | :--- |
| **ar-saude-es** | `.env` aponta para `localhost`; `--azure` escolhe a nuvem | A conexão do Azure vira a padrão no código |
| **ar-saude-es, Power BI** | Parâmetro `Servidor` do modelo, com `localhost` | Trocar o parâmetro |
| **chuva-es, cargas** | `.env` com `PGHOST=localhost` | Endereço do servidor, usuário e `PGSSLMODE` |
| **chuva-es, dbt** | `dbt/profiles.yml` lê `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD` e `PGDATABASE` | As mesmas variáveis; falta acrescentar `sslmode` ao arquivo |
| **chuva-es, Power BI** | `PostgreSQL.Database("localhost", "ambiental_es")` escrito em cada tabela do modelo | Trocar o endereço em todas, de preferência por um parâmetro |
| **chuva-es, usuário de leitura** | `boletim` e `leitura_contrato`, criados por `sql/07_usuario_leitura.sql` | Rodar o arquivo no Azure e definir a senha: a cópia não leva usuários nem permissões |

O firewall só aceita o IP do PO. Qualquer coisa fora do computador dele, como o GitHub Actions ou o serviço do Power BI, exige rever o acesso ([ADR 0012](decisoes/0012-postgresql-no-azure.md)).

## Como voltar atrás

1. O banco do computador fica guardado, sem receber cargas, até o PO decidir apagá-lo.
2. Para voltar, basta desfazer as mudanças da tabela acima.
3. O que tiver sido carregado só no Azure depois da troca é recarregado no computador: as cargas são idempotentes e partem da bronze.

## Resultado da cópia (30/12/2026)

- **Cópia:** arquivo de 122 MB, restaurado em 10,5 minutos. As 31 tabelas e visões materializadas são iguais nos dois bancos, assim como as 33 visões, os 39 índices, as 137 restrições e as 8 sequências.
- **Gold montada no Azure:** 9.343 dias, 144.276 respiratórias, 157.336 circulatórias e 76.926 eletivas, os mesmos números de 25/12/2026.

| Tempo | Computador do PO | Azure |
| :--- | ---: | ---: |
| Montar a gold | 127 s | 1.165 s |
| Um mês de medições horárias | 16 ms | 164 ms |
| Série diária da gold (9.343 linhas) | 76 ms | 247 ms |

Para consultar, o Azure serve: a resposta vem em menos de meio segundo. Montar a gold leva cerca de nove vezes mais. Se isso incomodar, a saída é montar a gold no computador e copiar o resultado, ou aumentar o servidor só durante a carga, o que tem custo.

**Defeito corrigido no mesmo dia (#78):** uma medição com o código de falha `-9999` estava nos dois bancos como válida (MP10 em Cidade Continental, 04/05/2021). O banco do computador foi corrigido e aprovado contra a silver (14.319.291 linhas iguais), e a cópia foi refeita em 10,2 minutos e aprovada de novo.
