# Plano da troca do banco para o Azure

**Situação em 30/12/2026:** o servidor do Azure guarda uma cópia. O banco do computador do PO continua valendo, e só ele recebe cargas. A troca acontece quando o PO decidir (#60).

O banco é compartilhado com o [chuva-es](https://github.com/renanricardosilva/chuva-es): a troca só vale quando os dois projetos mudarem juntos. Se um continuar gravando no computador, os bancos se separam.

## Antes da troca

- [ ] Nenhuma carga em andamento nos dois projetos
- [ ] Cópia refeita no dia (`python -m src.database.copia_azure copiar --refazer`), com "Cópia aprovada" no fim
- [ ] Custo do servidor conferido na análise de custos do Azure

## O que muda

| Onde | Hoje | Depois |
| :--- | :--- | :--- |
| **ar-saude-es** | `.env` aponta para `localhost`; `--azure` escolhe a nuvem | A conexão do Azure vira a padrão no código |
| **chuva-es, cargas** | `.env` com `PGHOST=localhost` | Endereço do servidor, usuário e `PGSSLMODE` |
| **chuva-es, dbt** | `dbt/profiles.yml` lê `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD` e `PGDATABASE` | As mesmas variáveis; falta acrescentar `sslmode` ao arquivo |
| **chuva-es, Power BI** | `PostgreSQL.Database("localhost", "ambiental_es")` escrito em cada tabela do modelo | Trocar o endereço em todas, de preferência por um parâmetro |
| **chuva-es, usuário de leitura** | `boletim` e `leitura_contrato`, criados por `sql/07_usuario_leitura.sql` | Rodar o arquivo no Azure e definir a senha: a cópia não leva usuários nem permissões |

O firewall só aceita o IP do PO. Qualquer coisa fora do computador dele, como o GitHub Actions ou o serviço do Power BI, exige rever o acesso ([ADR 0012](decisoes/0012-postgresql-no-azure.md)).

## Como voltar atrás

1. O banco do computador fica guardado, sem receber cargas, até o PO decidir apagá-lo.
2. Para voltar, basta desfazer as mudanças da tabela acima.
3. O que tiver sido carregado só no Azure depois da troca é recarregado no computador: as cargas são idempotentes e partem da bronze.
