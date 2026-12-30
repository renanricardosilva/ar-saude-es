"""Carga da silver da RAMQAr no banco ambiental_es, esquema ar (ADR 0005).

Passos:
1. cadastra estações e parâmetros nas dimensões compartilhadas com o chuva-es
   (public.dim_estacao e public.dim_variavel) e nas extensões do esquema ar;
2. carrega cada arquivo de origem (as partes da silver que vieram dele) numa
   transação: registra o arquivo no manifesto e faz o upsert das medições;
3. atualiza o período com medições de cada estação.

A carga é idempotente: a chave é estação + parâmetro + hora, e rodar de novo
não duplica nada. Um arquivo é pulado quando a planilha original e o conteúdo da
silver são os da última carga dele; se a regra de leitura mudou, ele é recarregado.
Só são gravadas as linhas novas ou diferentes, e saem as que a silver deixou de ter.

    python -m src.database.carga_ramqar              # carrega o que mudou
    python -m src.database.carga_ramqar --conferir   # compara o banco com a silver, sem gravar
"""
import argparse
import csv
import hashlib
import io
import logging
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

import psycopg
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from src.database.conexao import conectar
from src.nuvem.bronze_azure import ler_manifesto

log = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parents[2]
REFERENCIA = RAIZ / "data" / "referencia"
SILVER = RAIZ / "data" / "silver" / "medicao_horaria" / "fonte=ramqar"
SQL_PREPARO = RAIZ / "sql" / "05_banco_igual_a_silver.sql"
BRONZE = RAIZ / "data" / "bronze" / "ramqar" / "rgv"
FONTE = "IEMA"

# Colunas da silver que vão para o banco, na ordem da tabela temporária
COLUNAS = ["id_estacao", "parametro", "unidade", "hora_inicio_utc", "valor_bruto", "flag",
           "classe_flag", "valor_validado", "censurado", "origem"]


class Mudancas(NamedTuple):
    """O que uma carga fez: linhas lidas da silver e quantas mudaram o banco."""
    linhas: int
    novas: int
    alteradas: int
    apagadas: int

    @property
    def total(self) -> int:
        return self.novas + self.alteradas + self.apagadas


class ErroDeCarga(Exception):
    """A carga encontrou dados que não batem com as dimensões; nada foi gravado."""


# --- leitura das referências e da silver -------------------------------------

def ler_estacoes(pasta: Path = REFERENCIA) -> list[dict]:
    with open(pasta / "estacoes.csv", encoding="utf-8") as f:
        estacoes = list(csv.DictReader(f))
    sem_coordenada = [e["id_estacao"] for e in estacoes if not (e["latitude"] and e["longitude"])]
    if sem_coordenada:
        raise ErroDeCarga(f"Estações sem coordenadas: {sem_coordenada}")
    return estacoes


def ler_parametros(pasta: Path = REFERENCIA) -> list[dict]:
    with open(pasta / "parametros.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def agrupar_partes(silver: Path = SILVER, filtro: str | None = None) -> dict[str, list[Path]]:
    """Junta as partes de cada arquivo de origem, espalhadas pelas pastas ano=.

    A partição é pelo ano em UTC, então as últimas horas de cada ano local caem
    na pasta do ano seguinte, com o mesmo nome de arquivo.
    """
    grupos = defaultdict(list)
    for parte in sorted(silver.glob("ano=*/*.parquet")):
        if filtro is None or filtro in parte.stem:
            grupos[parte.stem].append(parte)
    return dict(sorted(grupos.items()))


def ler_partes(partes: list[Path]) -> pa.Table:
    """Lê as partes só com as colunas do banco, num esquema único.

    Arquivos gravados por versões diferentes do pandas trazem string ou
    large_string; tudo vira string antes de juntar.
    """
    tabelas = []
    for parte in partes:
        t = pq.read_table(parte, columns=COLUNAS + ["arquivo_origem"])
        t = t.cast(pa.schema([
            (c.name, pa.string() if pa.types.is_large_string(c.type) else c.type) for c in t.schema
        ]))
        tabelas.append(t)
    return pa.concat_tables(tabelas)


def sha256(caminhos: list[Path]) -> str:
    h = hashlib.sha256()
    for caminho in caminhos:
        with open(caminho, "rb") as f:
            for bloco in iter(lambda: f.read(1 << 20), b""):
                h.update(bloco)
    return h.hexdigest()


def sha_do_original(arquivo: str, partes: list[Path], bronze: Path, manifesto: dict) -> tuple[str, str]:
    """(SHA-256, de onde veio): da planilha local; se ela só está no Azure, do manifesto; senão, da silver."""
    if (bronze / arquivo).exists():
        return sha256([bronze / arquivo]), "bronze"
    if registro := manifesto.get(f"ramqar/rgv/{arquivo}"):
        return registro["sha256"], "bronze"
    return sha256(partes), "silver"


def para_csv(tabela: pa.Table) -> bytes:
    """Serializa para o COPY: sem cabeçalho, nulos como campo vazio sem aspas."""
    buffer = io.BytesIO()
    opcoes = pacsv.WriteOptions(include_header=False, quoting_style="all_valid")
    pacsv.write_csv(tabela.select(COLUNAS), buffer, write_options=opcoes)
    return buffer.getvalue()


# --- dimensões ---------------------------------------------------------------

def id_da_fonte(conn: psycopg.Connection) -> int:
    linha = conn.execute("SELECT id_fonte FROM public.dim_fonte WHERE sigla = %s", (FONTE,)).fetchone()
    if linha is None:
        raise ErroDeCarga("Fonte IEMA não cadastrada. Rode antes o sql/01_esquema_ar.sql.")
    return linha[0]


def cadastrar_estacoes(conn: psycopg.Connection, estacoes: list[dict]) -> list[str]:
    """Cadastra as estações e as liga ao município; devolve as que ficaram sem município."""
    id_fonte = id_da_fonte(conn)
    for e in estacoes:
        id_estacao = conn.execute("""
            INSERT INTO public.dim_estacao (codigo, nome, id_fonte, geom)
            VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4674))
            ON CONFLICT (id_fonte, codigo) DO UPDATE SET nome = EXCLUDED.nome, geom = EXCLUDED.geom
            RETURNING id_estacao
        """, (e["id_estacao"], e["nome"], id_fonte, float(e["longitude"]), float(e["latitude"]))).fetchone()[0]
        conn.execute("""
            INSERT INTO ar.dim_estacao_ar (id_estacao, rede, regiao, id_api, nome_ramqar, fonte_coordenada)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (id_estacao) DO UPDATE SET
                rede = EXCLUDED.rede, regiao = EXCLUDED.regiao, id_api = EXCLUDED.id_api,
                nome_ramqar = EXCLUDED.nome_ramqar, fonte_coordenada = EXCLUDED.fonte_coordenada
        """, (id_estacao, e["rede"], e["regiao"], int(e["id_api"]) if e["id_api"] else None,
              e["nome_ramqar"] or None, e["fonte_coordenada"]))

    # Município: o polígono que contém a estação (como no chuva-es); estações na
    # orla podem cair fora da malha do IBGE, e aí vale o município mais próximo até 2 km.
    conn.execute("""
        UPDATE public.dim_estacao AS e SET id_municipio = m.id_municipio
        FROM public.dim_municipio AS m
        WHERE e.id_fonte = %s AND ST_Within(e.geom, m.geom)
    """, (id_fonte,))
    conn.execute("""
        UPDATE public.dim_estacao AS e SET id_municipio = (
            SELECT m.id_municipio FROM public.dim_municipio AS m
            WHERE ST_DWithin(e.geom::geography, m.geom::geography, 2000)
            ORDER BY e.geom::geography <-> m.geom::geography
            LIMIT 1)
        WHERE e.id_fonte = %s AND e.id_municipio IS NULL
    """, (id_fonte,))
    sem_municipio = conn.execute(
        "SELECT codigo FROM public.dim_estacao WHERE id_fonte = %s AND id_municipio IS NULL ORDER BY codigo",
        (id_fonte,)).fetchall()
    return [linha[0] for linha in sem_municipio]


def cadastrar_parametros(conn: psycopg.Connection, parametros: list[dict]) -> None:
    """Cadastra os parâmetros na dim_variavel, reaproveitando as variáveis que o chuva-es já tem.

    Uma variável existente (ex.: precipitacao) não é alterada; se a unidade ou a
    agregação dela forem diferentes das da RAMQAr, a carga para.
    """
    for p in parametros:
        conn.execute("""
            INSERT INTO public.dim_variavel (codigo, nome, unidade, agregacao)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (codigo) DO NOTHING
        """, (p["codigo_banco"], p["nome_ramqar"], p["unidade"], p["agregacao"]))
        id_variavel, unidade, agregacao = conn.execute(
            "SELECT id_variavel, unidade, agregacao FROM public.dim_variavel WHERE codigo = %s",
            (p["codigo_banco"],)).fetchone()
        if (unidade, agregacao) != (p["unidade"], p["agregacao"]):
            raise ErroDeCarga(
                f"{p['parametro']}: a variável {p['codigo_banco']} já existe com {unidade} e {agregacao}, "
                f"mas a RAMQAr usa {p['unidade']} e {p['agregacao']}. "
                "Se for o CO, rode antes o sql/02_co_em_ppm.sql")
        conn.execute("""
            INSERT INTO ar.dim_variavel_ar (id_variavel, parametro, categoria, circular)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id_variavel) DO UPDATE SET
                parametro = EXCLUDED.parametro, categoria = EXCLUDED.categoria, circular = EXCLUDED.circular
        """, (id_variavel, p["parametro"], p["categoria"], p["circular"] == "sim"))


# --- fatos -------------------------------------------------------------------

# RETURNING só devolve o que foi gravado; xmax = 0 distingue a linha nova da alterada
UPSERT = """
    WITH gravadas AS (
    INSERT INTO ar.f_medicao_ar (id_estacao, id_variavel, hora_inicio_utc, valor_bruto, flag,
                                 classe_flag, valor_validado, censurado, origem, id_carga)
    SELECT e.id_estacao, v.id_variavel, s.hora_inicio_utc, s.valor_bruto, s.flag,
           s.classe_flag, s.valor_validado, s.censurado, s.origem, %(id_carga)s
    FROM carga AS s
    JOIN public.dim_estacao AS e ON e.codigo = s.id_estacao AND e.id_fonte = %(id_fonte)s
    JOIN ar.dim_variavel_ar AS v ON v.parametro = s.parametro
    ON CONFLICT (id_estacao, id_variavel, hora_inicio_utc) DO UPDATE SET
        valor_bruto = EXCLUDED.valor_bruto, flag = EXCLUDED.flag, classe_flag = EXCLUDED.classe_flag,
        valor_validado = EXCLUDED.valor_validado, censurado = EXCLUDED.censurado,
        origem = EXCLUDED.origem, id_carga = EXCLUDED.id_carga
    -- o dado validado nunca é substituído pelo preliminar (ADR 0003)
    WHERE (ar.f_medicao_ar.origem = 'preliminar' OR EXCLUDED.origem = 'validado')
      AND (ar.f_medicao_ar.valor_bruto, ar.f_medicao_ar.flag, ar.f_medicao_ar.classe_flag,
           ar.f_medicao_ar.valor_validado, ar.f_medicao_ar.censurado, ar.f_medicao_ar.origem)
          IS DISTINCT FROM (EXCLUDED.valor_bruto, EXCLUDED.flag, EXCLUDED.classe_flag,
                            EXCLUDED.valor_validado, EXCLUDED.censurado, EXCLUDED.origem)
    RETURNING (xmax = 0) AS nova)
    SELECT count(*) FILTER (WHERE nova), count(*) FILTER (WHERE NOT nova) FROM gravadas
"""

# Linhas que vieram deste arquivo numa carga anterior e não estão mais na silver
APAGAR = """
    DELETE FROM ar.f_medicao_ar AS m USING ar.manifesto_ingestao AS c
    WHERE c.id_carga = m.id_carga AND c.fonte = 'ramqar' AND c.arquivo_origem = %(arquivo)s
      AND NOT EXISTS (
          SELECT 1 FROM carga AS s
          JOIN public.dim_estacao AS e ON e.codigo = s.id_estacao AND e.id_fonte = %(id_fonte)s
          JOIN ar.dim_variavel_ar AS v ON v.parametro = s.parametro
          WHERE e.id_estacao = m.id_estacao AND v.id_variavel = m.id_variavel
            AND s.hora_inicio_utc = m.hora_inicio_utc)
"""


def preparar_banco(conn: psycopg.Connection) -> None:
    """Coluna e restrição que a carga usa (sql/05); não muda nada se já existirem."""
    conn.execute(SQL_PREPARO.read_text(encoding="utf-8"))


def ja_carregado(conn: psycopg.Connection, arquivo: str, hash_: str, conteudo: str) -> bool:
    """A última carga deste arquivo foi da mesma planilha e com o mesmo conteúdo na silver?"""
    ultima = conn.execute("""
        SELECT sha256, sha256_conteudo FROM ar.manifesto_ingestao
        WHERE fonte = 'ramqar' AND arquivo_origem = %s ORDER BY id_carga DESC LIMIT 1""", (arquivo,)).fetchone()
    return ultima == (hash_, conteudo)


def carregar_arquivo(conn: psycopg.Connection, partes: list[Path], bronze: Path = BRONZE,
                     forcar: bool = False, gravar: bool = True) -> Mudancas | None:
    """Carrega um arquivo de origem numa única transação. Devolve o que mudou, ou None se pulou.

    Com gravar=False, faz a mesma carga e a desfaz no fim: é a conferência do banco com a silver.
    """
    tabela = ler_partes(partes)
    origens = pc.unique(tabela["arquivo_origem"]).to_pylist()
    if len(origens) != 1:
        raise ErroDeCarga(f"{partes[0].name}: esperava um arquivo de origem, achei {origens}")
    arquivo = origens[0]

    hash_, hash_de = sha_do_original(arquivo, partes, bronze, ler_manifesto())
    linhas_csv = para_csv(tabela)
    conteudo = hashlib.sha256(linhas_csv).hexdigest()
    if gravar and not forcar and ja_carregado(conn, arquivo, hash_, conteudo):
        log.info("%s: sem mudança desde a última carga, pulado", arquivo)
        return None

    horas = tabela["hora_inicio_utc"]
    with conn.transaction(force_rollback=not gravar):
        id_carga = conn.execute("""
            INSERT INTO ar.manifesto_ingestao (fonte, arquivo_origem, sha256, hash_de, linhas, inicio_utc, fim_utc,
                                                sha256_conteudo)
            VALUES ('ramqar', %s, %s, %s, %s, %s, %s, %s) RETURNING id_carga
        """, (arquivo, hash_, hash_de, tabela.num_rows,
              pc.min(horas).as_py(), pc.max(horas).as_py(), conteudo)).fetchone()[0]
        conn.execute("""
            CREATE TEMP TABLE carga (
                id_estacao text, parametro text, unidade text, hora_inicio_utc timestamptz,
                valor_bruto double precision, flag text, classe_flag char(1),
                valor_validado double precision, censurado boolean, origem text
            ) ON COMMIT DROP
        """)
        with conn.cursor().copy("COPY carga FROM STDIN (FORMAT csv)") as copy:
            copy.write(linhas_csv)
        conn.execute("ANALYZE carga")

        # Conferências antes de gravar: tudo precisa bater com as dimensões
        desconhecidos = conn.execute("""
            SELECT DISTINCT s.id_estacao, s.parametro FROM carga AS s
            LEFT JOIN public.dim_estacao AS e ON e.codigo = s.id_estacao AND e.id_fonte = %s
            LEFT JOIN ar.dim_variavel_ar AS v ON v.parametro = s.parametro
            WHERE e.id_estacao IS NULL OR v.id_variavel IS NULL
        """, (id_da_fonte(conn),)).fetchall()
        if desconhecidos:
            raise ErroDeCarga(f"{arquivo}: estação ou parâmetro fora das dimensões: {desconhecidos}")
        unidades = conn.execute("""
            SELECT DISTINCT s.parametro, s.unidade, d.unidade FROM carga AS s
            JOIN ar.dim_variavel_ar AS v ON v.parametro = s.parametro
            JOIN public.dim_variavel AS d ON d.id_variavel = v.id_variavel
            WHERE s.unidade IS DISTINCT FROM d.unidade
        """).fetchall()
        if unidades:
            raise ErroDeCarga(f"{arquivo}: unidade diferente da dimensão (parâmetro, silver, banco): {unidades}")

        chaves = {"id_carga": id_carga, "id_fonte": id_da_fonte(conn), "arquivo": arquivo}
        novas, alteradas = conn.execute(UPSERT, chaves).fetchone()
        apagadas = conn.execute(APAGAR, chaves).rowcount
    return Mudancas(tabela.num_rows, novas, alteradas, apagadas)


def validar_restricao(conn: psycopg.Connection) -> bool:
    """Confere se nenhuma linha antiga guarda código de falha como valor válido."""
    try:
        conn.execute("ALTER TABLE ar.f_medicao_ar VALIDATE CONSTRAINT f_medicao_ar_sem_codigo_de_falha")
    except psycopg.errors.CheckViolation:
        log.warning("ainda há código de falha como valor válido; rode a carga sem --filtro")
        return False
    return True


def conferir(conn: psycopg.Connection, grupos: dict[str, list[Path]], completa: bool = True) -> int:
    """Compara o banco com a silver, arquivo por arquivo, sem gravar. Devolve quantas linhas diferem."""
    diferencas = lidas = 0
    for nome, partes in grupos.items():
        m = carregar_arquivo(conn, partes, gravar=False)
        diferencas += m.total
        lidas += m.linhas
        (log.error if m.total else log.info)(
            "%s %s: %s linhas; no banco, %s faltam, %s diferem e %s sobram",
            "DIFERE" if m.total else "igual ", nome, mil(m.linhas), mil(m.novas), mil(m.alteradas), mil(m.apagadas))
    if completa:
        no_banco = conn.execute("SELECT count(*) FROM ar.f_medicao_ar WHERE origem = 'validado'").fetchone()[0]
        if no_banco != lidas:
            log.error("DIFERE total: %s linhas na silver e %s no banco", mil(lidas), mil(no_banco))
            diferencas = max(diferencas, abs(no_banco - lidas))
    log.log(logging.ERROR if diferencas else logging.INFO, "%s",
            f"Banco reprovado: {mil(diferencas)} linhas diferem da silver" if diferencas
            else f"Banco aprovado: {mil(lidas)} linhas iguais às da silver")
    return diferencas


def mil(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def atualizar_periodos(conn: psycopg.Connection) -> None:
    """Primeira e última hora com valor válido de cada estação."""
    conn.execute("""
        UPDATE ar.dim_estacao_ar AS a
        SET primeira_medicao = p.primeira, ultima_medicao = p.ultima
        FROM (SELECT id_estacao, min(hora_inicio_utc) AS primeira, max(hora_inicio_utc) AS ultima
              FROM ar.f_medicao_ar WHERE valor_validado IS NOT NULL GROUP BY id_estacao) AS p
        WHERE a.id_estacao = p.id_estacao
    """)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--filtro", help="carrega só os arquivos com este trecho no nome (ex.: 2024)")
    parser.add_argument("--forcar", action="store_true", help="recarrega arquivos já carregados")
    parser.add_argument("--conferir", action="store_true", help="compara o banco com a silver, sem gravar nada")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    grupos = agrupar_partes(filtro=args.filtro)
    if not grupos:
        log.error("Nenhum arquivo da silver em %s%s", SILVER, f" com '{args.filtro}'" if args.filtro else "")
        return 1

    with conectar() as conn:
        preparar_banco(conn)
        if args.conferir:
            return 1 if conferir(conn, grupos, completa=not args.filtro) else 0
        with conn.transaction():
            sem_municipio = cadastrar_estacoes(conn, ler_estacoes())
            cadastrar_parametros(conn, ler_parametros())
        if sem_municipio:
            log.warning("Estações sem município (a dim_municipio do chuva-es está carregada?): %s", sem_municipio)

        total, inicio = Mudancas(0, 0, 0, 0), time.monotonic()
        for nome, partes in grupos.items():
            t0 = time.monotonic()
            m = carregar_arquivo(conn, partes, forcar=args.forcar)
            if m is not None:
                total = Mudancas(*(a + b for a, b in zip(total, m)))
                log.info("%s: %s linhas em %.0f s; %s novas, %s alteradas, %s apagadas", nome, mil(m.linhas),
                         time.monotonic() - t0, mil(m.novas), mil(m.alteradas), mil(m.apagadas))
        with conn.transaction():
            atualizar_periodos(conn)
        if total.total:
            # Libera o espaço das linhas substituídas (recargas) e atualiza as estatísticas do planejador
            conn.execute("VACUUM (ANALYZE) ar.f_medicao_ar")

        validar_restricao(conn)

        n, tamanho = conn.execute("""
            SELECT count(*), pg_size_pretty(pg_total_relation_size('ar.f_medicao_ar')) FROM ar.f_medicao_ar
        """).fetchone()
    log.info("%s linhas lidas em %.0f s: %s novas, %s alteradas e %s apagadas; a ar.f_medicao_ar tem %s linhas e ocupa %s "
             "(com índices)", mil(total.linhas), time.monotonic() - inicio, mil(total.novas), mil(total.alteradas),
             mil(total.apagadas), mil(n), tamanho)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
