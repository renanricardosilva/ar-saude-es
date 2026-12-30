"""Copia o banco ambiental_es do computador para o Azure e confere tabela por tabela (#60).

    python -m src.database.copia_azure copiar              # pg_dump daqui, pg_restore lá, e conferência
    python -m src.database.copia_azure copiar --refazer    # apaga a cópia anterior no Azure e copia de novo
    python -m src.database.copia_azure conferir            # só compara os dois bancos
    python -m src.database.copia_azure tempo               # compara o tempo de consultas típicas

O banco do computador só é lido. A cópia leva tudo que está no banco (esquemas do chuva-es
e do ar), menos os donos e as permissões, que são de cada servidor.
"""
import argparse
import logging
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psycopg
from psycopg import sql

from src.database.conexao import conectar, conectar_azure, parametros_azure
from src.database.servidor_azure import criar_banco, habilitar_postgis

log = logging.getLogger(__name__)

EXTENSOES_PREVISTAS = {"plpgsql", "postgis"}
NUMERICOS = {"smallint", "integer", "bigint", "numeric", "real", "double precision"}
# Objetos criados por extensões (as tabelas do PostGIS, por exemplo) são de cada servidor
FORA_DE_EXTENSAO = """NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid
                      AND d.classid = 'pg_class'::regclass AND d.deptype = 'e')"""
ESQUEMAS = "n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg\\_%'"

CONSULTAS = {
    "um mês de medições horárias": """
        SELECT count(*), avg(valor_validado) FROM ar.f_medicao_ar
        WHERE hora_inicio_utc >= '2024-06-01' AND hora_inicio_utc < '2024-07-01'""",
    "série diária da gold": "SELECT * FROM ar.mv_gold_dia ORDER BY data",
}


# ---------------------------------------------------------------- cópia

def programa(nome: str) -> str:
    """Acha o pg_dump ou o pg_restore: no PATH ou na pasta padrão do Windows (a versão mais nova)."""
    if achado := shutil.which(nome):
        return achado
    pasta = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
    instalados = sorted(pasta.glob(f"*/bin/{nome}.exe"), key=lambda p: float(p.parts[-3]))
    if not instalados:
        raise SystemExit(f"{nome} não encontrado; ele vem com a instalação do PostgreSQL.")
    return str(instalados[-1])


def versao_principal(caminho: str) -> int:
    saida = subprocess.run([caminho, "--version"], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"\) (\d+)", saida).group(1))


def rodar(comando: list[str], ambiente: dict[str, str]) -> None:
    """Roda um programa do PostgreSQL. A senha vai pelo ambiente, nunca na linha de comando."""
    if subprocess.run(comando, env={**os.environ, **ambiente}).returncode:
        raise SystemExit(f"{Path(comando[0]).stem} falhou; veja a mensagem acima.")


def ambiente_de(conn: psycopg.Connection) -> dict[str, str]:
    info = conn.info
    return {"PGHOST": info.host, "PGPORT": str(info.port), "PGDATABASE": info.dbname, "PGUSER": info.user,
            "PGPASSWORD": info.password or "", "PGCLIENTENCODING": "UTF8"}


def conferir_extensoes(conn: psycopg.Connection) -> None:
    extensoes = {nome for (nome,) in conn.execute("SELECT extname FROM pg_extension")}
    if a_mais := extensoes - EXTENSOES_PREVISTAS:
        raise SystemExit(f"O banco local usa extensões não previstas: {', '.join(sorted(a_mais))}. "
                         "Elas precisam ser liberadas no Azure antes da cópia.")


def copiar(origem: psycopg.Connection, destino: psycopg.Connection, tls: dict[str, str]) -> None:
    """Exporta o banco de origem para uma pasta temporária e restaura no destino."""
    if not relacoes(origem):
        raise SystemExit("O banco do computador não tem tabelas: confira o PGDATABASE do .env.")
    if relacoes(destino):
        raise SystemExit("O banco do Azure já tem tabelas. Para apagar aquela cópia e refazer: copiar --refazer")
    conferir_extensoes(origem)
    pg_dump, pg_restore = programa("pg_dump"), programa("pg_restore")
    servidor = origem.info.server_version // 10000
    if versao_principal(pg_dump) < servidor:
        raise SystemExit(f"O pg_dump ({pg_dump}) é mais antigo que o servidor local (PostgreSQL {servidor}).")

    with tempfile.TemporaryDirectory(prefix="ambiental_es_") as pasta:
        arquivo = Path(pasta) / "ambiental_es.dump"
        inicio = time.monotonic()
        rodar([pg_dump, "--format=custom", "--no-owner", "--no-privileges", "--exclude-extension=postgis",
               "--exclude-extension=plpgsql", f"--file={arquivo}"], ambiente_de(origem))
        log.info("exportado: %.0f MB em %.0f s", arquivo.stat().st_size / 1e6, time.monotonic() - inicio)

        inicio = time.monotonic()
        log.info("enviando e restaurando no Azure; esta é a parte demorada, deixe o computador ligado")
        rodar([pg_restore, "--no-owner", "--no-privileges", "--exit-on-error", "--jobs=2",
               f"--dbname={destino.info.dbname}", str(arquivo)], {**ambiente_de(destino), **tls})
        log.info("restaurado em %.1f min", (time.monotonic() - inicio) / 60)
    destino.execute("ANALYZE")


def refazer(banco: str) -> None:
    """Apaga o banco do Azure, com confirmação digitada, para a cópia recomeçar do zero.

    A senha é pedida antes, escondida. Se a confirmação viesse primeiro, seria fácil
    digitar a senha nela, que aparece na tela.
    """
    with conectar_azure("postgres") as conn:
        print(f"Isto apaga o banco {banco} do servidor {parametros_azure()['host']}. O do computador não muda.")
        if input(f"Para confirmar, digite {banco} (não é a senha; o texto aparece na tela): ").strip() != banco:
            raise SystemExit("Nome diferente: nada foi apagado.")
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(banco)))
        criar_banco(conn, banco)
    with conectar_azure() as conn:
        habilitar_postgis(conn)


# ---------------------------------------------------------------- conferência

def relacoes(conn: psycopg.Connection) -> dict[str, str]:
    """Tabelas ('r') e visões materializadas ('m') do banco, fora as de extensões."""
    return {f"{esquema}.{nome}": tipo for esquema, nome, tipo in conn.execute(f"""
        SELECT n.nspname, c.relname, c.relkind::text FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind IN ('r', 'm') AND {ESQUEMAS} AND {FORA_DE_EXTENSAO} ORDER BY 1, 2""")}


def resumo(conn: psycopg.Connection, relacao: str, tipo: str) -> dict:
    """Linhas e soma de cada coluna numérica; nas tabelas, também a impressão digital do conteúdo.

    A impressão soma o hash de cada linha inteira, então não depende da ordem e pega
    qualquer diferença, até em texto, data e geometria. As visões materializadas são
    recalculadas no destino, e uma média pode mudar na última casa: nelas vale a soma.
    """
    esquema, nome = relacao.split(".", 1)
    colunas = [c for c, t in conn.execute("""
        SELECT a.attname, format_type(a.atttypid, NULL) FROM pg_attribute a
        WHERE a.attrelid = %s::regclass AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum""",
        (sql.Identifier(esquema, nome).as_string(conn),)) if t in NUMERICOS]
    # NaN não soma: conta como zero aqui, e a impressão digital continua a vê-lo
    somas = [sql.SQL("sum(CASE WHEN {c}::text IN ('NaN', 'Infinity', '-Infinity') THEN 0 ELSE {c}::numeric END)")
             .format(c=sql.Identifier(c)) for c in colunas]
    impressao = sql.SQL("sum(hashtextextended(t::text, 0)::numeric)") if tipo == "r" else sql.SQL("NULL")
    linha = conn.execute(sql.SQL("SELECT {} FROM {} t").format(
        sql.SQL(", ").join([sql.SQL("count(*)"), impressao, *somas]), sql.Identifier(esquema, nome))).fetchone()
    return {"linhas": linha[0], "impressao": linha[1], "somas": dict(zip(colunas, linha[2:]))}


def diferencas(local: dict, azure: dict, tipo: str) -> list[str]:
    """O que difere entre os dois resumos; lista vazia quando batem."""
    achados = [f"{campo}: {local[campo]} aqui, {azure[campo]} no Azure"
               for campo in ("linhas", "impressao") if local[campo] != azure[campo]]
    if local["somas"].keys() != azure["somas"].keys():
        return achados + ["as colunas numéricas não são as mesmas"]
    for coluna, aqui in local["somas"].items():
        la = azure["somas"][coluna]
        iguais = aqui == la or (tipo == "m" and None not in (aqui, la)
                                and math.isclose(aqui, la, rel_tol=1e-9, abs_tol=1e-6))
        if not iguais:
            achados.append(f"soma de {coluna}: {aqui} aqui, {la} no Azure")
    return achados


def objetos(conn: psycopg.Connection) -> dict[str, set[str]]:
    """Visões, índices, restrições, funções e sequências, pelo nome (e a posição das sequências)."""
    consultas = {
        "visões": f"""SELECT n.nspname || '.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE c.relkind = 'v' AND {ESQUEMAS} AND {FORA_DE_EXTENSAO}""",
        "índices": f"""SELECT n.nspname || '.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            JOIN pg_index i ON i.indexrelid = c.oid WHERE i.indisvalid AND {ESQUEMAS}
            AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = i.indrelid AND d.classid = 'pg_class'::regclass
                            AND d.deptype = 'e')""",
        "restrições": f"""SELECT n.nspname || '.' || c.relname || ': ' || r.conname || ' ' || pg_get_constraintdef(r.oid)
            FROM pg_constraint r JOIN pg_class c ON c.oid = r.conrelid JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE {ESQUEMAS} AND {FORA_DE_EXTENSAO}""",
        "funções": f"""SELECT p.oid::regprocedure::text FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE {ESQUEMAS} AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid
                                             AND d.classid = 'pg_proc'::regclass AND d.deptype = 'e')""",
        "sequências": f"""SELECT schemaname || '.' || sequencename || ' em ' || coalesce(last_value::text, 'início')
            FROM pg_sequences n WHERE {ESQUEMAS.replace('n.nspname', 'n.schemaname')}""",
    }
    return {tipo: {nome for (nome,) in conn.execute(consulta)} for tipo, consulta in consultas.items()}


def preparar_sessao(conn: psycopg.Connection) -> None:
    """Mesmo formato de texto nos dois lados: sem isso, a mesma data daria impressões diferentes."""
    for parametro, valor in (("TimeZone", "UTC"), ("DateStyle", "ISO, YMD"), ("extra_float_digits", "1"),
                             ("IntervalStyle", "postgres"), ("bytea_output", "hex")):
        conn.execute("SELECT set_config(%s, %s, false)", (parametro, valor))


def conferir(local: psycopg.Connection, azure: psycopg.Connection) -> int:
    """Compara os dois bancos e mostra uma linha por tabela. Devolve quantos itens diferem."""
    for conn in (local, azure):
        preparar_sessao(conn)
    aqui, la = relacoes(local), relacoes(azure)
    if not aqui:
        raise SystemExit("O banco do computador não tem tabelas: confira o PGDATABASE do .env. Nada a comparar.")
    reprovados = 0
    for relacao in sorted(aqui.keys() | la.keys()):
        if aqui.get(relacao) != la.get(relacao):
            achados = ["existe só no computador" if relacao not in la else
                       "existe só no Azure" if relacao not in aqui else "o tipo é diferente"]
        else:
            antes = resumo(local, relacao, aqui[relacao])
            achados = diferencas(antes, resumo(azure, relacao, la[relacao]), aqui[relacao])
        if achados:
            reprovados += 1
            log.error("DIFERE  %s: %s", relacao, "; ".join(achados))
        else:
            log.info("igual   %-45s %12s linhas", relacao, f"{antes['linhas']:,}".replace(",", "."))
    objetos_aqui, objetos_la = objetos(local), objetos(azure)
    for tipo, nomes in objetos_aqui.items():
        if faltam := nomes ^ objetos_la[tipo]:
            reprovados += 1
            log.error("DIFERE  %s: %s", tipo, "; ".join(sorted(faltam)[:10]))
        else:
            log.info("igual   %-45s %12d", tipo, len(nomes))
    if reprovados:
        log.error("Cópia reprovada: %d itens diferem", reprovados)
    else:
        log.info("Cópia aprovada: %d tabelas e visões materializadas iguais", len(aqui))
    return reprovados


def tempo(conn: psycopg.Connection, consulta: str, vezes: int = 5) -> float:
    """Mediana do tempo da consulta em milissegundos, com os dados já trazidos para cá."""
    medidas = []
    for _ in range(vezes + 1):
        inicio = time.perf_counter()
        conn.execute(consulta).fetchall()
        medidas.append((time.perf_counter() - inicio) * 1000)
    return statistics.median(medidas[1:])  # a primeira só aquece a memória


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("acao", choices=["copiar", "conferir", "tempo"])
    parser.add_argument("--refazer", action="store_true", help="com copiar: apaga antes a cópia que está no Azure")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.refazer and args.acao != "copiar":
        parser.error("--refazer só vale com copiar")
    if args.refazer:
        refazer(parametros_azure()["dbname"])

    if args.acao == "copiar":
        tls = {f"PG{nome.upper()}": parametros_azure()[nome] for nome in ("sslmode", "sslrootcert")}
        with conectar() as local, conectar_azure() as azure:
            copiar(local, azure, tls)
    with conectar() as local, conectar_azure() as azure:
        if args.acao == "tempo":
            for nome, consulta in CONSULTAS.items():
                log.info("%-30s %8.0f ms aqui  %8.0f ms no Azure", nome, tempo(local, consulta), tempo(azure, consulta))
            return 0
        return 1 if conferir(local, azure) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
