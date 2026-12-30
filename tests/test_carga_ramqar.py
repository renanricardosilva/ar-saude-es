"""Testes da carga da silver no banco (ADR 0005).

Os testes de banco precisam de um PostgreSQL/PostGIS com as tabelas do chuva-es
e o sql/01_esquema_ar.sql. Rodam no CI; localmente, só com a variável
AR_TESTE_PGDATABASE apontando para um banco descartável cujo nome termine em
"_teste" (os testes apagam as tabelas do esquema ar). Sem ela, são pulados.
"""
import csv
import os
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.database import carga_ramqar as carga
from src.database.carga_ramqar import ErroDeCarga

REFERENCIA = Path(__file__).resolve().parents[1] / "data" / "referencia"


def hora(texto):
    return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc)


def silver(linhas, arquivo="RAMQAr_teste.xlsx", texto=pa.string()):
    """Tabela no formato da silver, com só as colunas que a carga usa."""
    campos = {
        "id_estacao": texto, "parametro": texto, "unidade": texto,
        "hora_inicio_utc": pa.timestamp("us", tz="UTC"), "valor_bruto": pa.float64(), "flag": texto,
        "classe_flag": texto, "valor_validado": pa.float64(), "censurado": pa.bool_(), "origem": texto,
        "arquivo_origem": texto,
    }
    padrao = {"unidade": "µg/m³", "flag": None, "classe_flag": "V", "censurado": False,
              "origem": "validado", "arquivo_origem": arquivo}
    registros = []
    for l in linhas:
        r = {**padrao, **l}
        r.setdefault("valor_validado", r["valor_bruto"] if r["classe_flag"] == "V" else None)
        registros.append(r)
    return pa.Table.from_pylist(registros, schema=pa.schema(list(campos.items())))


def gravar(tabela, pasta, nome="RAMQAr_teste"):
    """Grava como a silver: uma parte por ano em UTC, com o mesmo nome."""
    partes = []
    anos = sorted({h.year for h in tabela["hora_inicio_utc"].to_pylist()})
    for ano in anos:
        filtro = [h.year == ano for h in tabela["hora_inicio_utc"].to_pylist()]
        destino = pasta / f"ano={ano}" / f"{nome}.parquet"
        destino.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(tabela.filter(pa.array(filtro)), destino)
        partes.append(destino)
    return partes


# --- sem banco -------------------------------------------------------------------

def test_partes_de_um_arquivo_sao_juntadas_entre_anos(tmp_path):
    # as últimas horas do ano local caem na pasta do ano seguinte, em UTC
    t = silver([{"id_estacao": "RGV1", "parametro": "MP10", "hora_inicio_utc": hora("2023-12-31T23:00"), "valor_bruto": 1.0},
                {"id_estacao": "RGV1", "parametro": "MP10", "hora_inicio_utc": hora("2024-01-01T02:00"), "valor_bruto": 2.0}])
    gravar(t, tmp_path)
    gravar(silver([{"id_estacao": "RGV1", "parametro": "MP10", "hora_inicio_utc": hora("2024-05-01T00:00"),
                    "valor_bruto": 3.0}]), tmp_path, nome="Outro_arquivo")
    grupos = carga.agrupar_partes(tmp_path)
    assert {k: len(v) for k, v in grupos.items()} == {"Outro_arquivo": 1, "RAMQAr_teste": 2}
    assert carga.agrupar_partes(tmp_path, filtro="Outro").keys() == {"Outro_arquivo"}


def test_partes_com_tipos_de_texto_diferentes_sao_juntadas(tmp_path):
    # pandas 2 grava string; pandas 3 grava large_string
    a = gravar(silver([{"id_estacao": "RGV1", "parametro": "MP10", "hora_inicio_utc": hora("2023-06-01T00:00"),
                        "valor_bruto": 1.0}]), tmp_path / "a")
    b = gravar(silver([{"id_estacao": "RGV1", "parametro": "MP10", "hora_inicio_utc": hora("2024-06-01T00:00"),
                        "valor_bruto": 2.0}], texto=pa.large_string()), tmp_path / "b")
    tabela = carga.ler_partes(a + b)
    assert tabela.num_rows == 2
    assert tabela.schema.field("id_estacao").type == pa.string()


def test_csv_do_copy_distingue_nulo_de_texto():
    t = silver([{"id_estacao": "RGV1", "parametro": "MP10", "hora_inicio_utc": hora("2024-01-01T03:00"),
                 "valor_bruto": 12.5, "flag": "IF", "classe_flag": "I"}])
    linha = carga.para_csv(t).decode("utf-8").strip()
    campos = linha.split(",")
    assert campos[0] == '"RGV1"' and campos[5] == '"IF"'
    assert campos[7] == ""  # valor_validado nulo: campo vazio sem aspas, que o COPY lê como NULL


def test_referencias_completas_para_o_banco():
    estacoes = carga.ler_estacoes(REFERENCIA)
    assert len(estacoes) == 17
    assert all(e["fonte_coordenada"] in {"api_iqar", "relatorio_anual_2024"} for e in estacoes)
    assert all(e["regiao"] in {"Grande Vitória", "Sul"} for e in estacoes)
    parametros = carga.ler_parametros(REFERENCIA)
    assert len({p["codigo_banco"] for p in parametros}) == len(parametros)
    assert all(p["agregacao"] in {"soma", "media"} and p["circular"] in {"sim", "nao"} for p in parametros)
    # variáveis que o chuva-es já tem: as mesmas da RAMQAr, na mesma unidade
    por_codigo = {p["codigo_banco"]: p for p in parametros}
    assert (por_codigo["precipitacao"]["parametro"], por_codigo["precipitacao"]["unidade"]) == ("PRECIP", "mm")
    assert (por_codigo["temperatura_ar"]["parametro"], por_codigo["temperatura_ar"]["unidade"]) == ("TEMP", "°C")


def test_estacao_sem_coordenada_e_recusada(tmp_path):
    with open(REFERENCIA / "estacoes.csv", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    linhas[0]["latitude"] = ""
    with open(tmp_path / "estacoes.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, linhas[0].keys())
        w.writeheader()
        w.writerows(linhas)
    with pytest.raises(ErroDeCarga, match="RGV1"):
        carga.ler_estacoes(tmp_path)


# --- com banco -------------------------------------------------------------------

BANCO_TESTE = os.environ.get("AR_TESTE_PGDATABASE")


@pytest.fixture
def conn():
    if not BANCO_TESTE:
        pytest.skip("sem banco de teste (defina AR_TESTE_PGDATABASE)")
    if not BANCO_TESTE.endswith("_teste"):
        pytest.fail("AR_TESTE_PGDATABASE precisa terminar em '_teste': os testes apagam dados")
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(dbname=BANCO_TESTE, autocommit=True, client_encoding="UTF8") as c:
        c.execute("TRUNCATE ar.f_medicao_ar, ar.manifesto_ingestao, ar.dim_estacao_ar, ar.dim_variavel_ar")
        c.execute("DELETE FROM public.dim_estacao WHERE id_fonte = (SELECT id_fonte FROM public.dim_fonte WHERE sigla = 'IEMA')")
        c.execute("DELETE FROM public.dim_municipio WHERE nome LIKE 'Teste %'")
        carga.preparar_banco(c)
        carga.cadastrar_estacoes(c, carga.ler_estacoes(REFERENCIA))
        carga.cadastrar_parametros(c, carga.ler_parametros(REFERENCIA))
        yield c


def carregar(conn, tabela, pasta, nome="RAMQAr_teste", forcar=False):
    return carga.carregar_arquivo(conn, gravar(tabela, pasta, nome), bronze=pasta / "sem_bronze", forcar=forcar)


def medicoes(conn):
    return conn.execute("""
        SELECT estacao, parametro, hora_inicio_utc, valor_bruto, flag, valor_validado, origem
        FROM ar.vw_medicao_ar ORDER BY 1, 2, 3
    """).fetchall()


DUAS_HORAS = [
    {"id_estacao": "RGV1", "parametro": "MP10", "hora_inicio_utc": hora("2023-12-31T23:00"), "valor_bruto": 20.0},
    {"id_estacao": "RGV1", "parametro": "MP10", "hora_inicio_utc": hora("2024-01-01T00:00"), "valor_bruto": 999.0,
     "flag": "IF", "classe_flag": "I"},
    {"id_estacao": "SUL1", "parametro": "PRECIP", "unidade": "mm", "hora_inicio_utc": hora("2024-01-01T00:00"),
     "valor_bruto": 1.2},
]


def test_carga_e_idempotente(conn, tmp_path):
    assert carregar(conn, silver(DUAS_HORAS), tmp_path) == (3, 3, 0, 0)
    antes = medicoes(conn)
    assert len(antes) == 3
    assert carregar(conn, silver(DUAS_HORAS), tmp_path) is None  # nada mudou: pulado
    assert carregar(conn, silver(DUAS_HORAS), tmp_path, forcar=True) == (3, 0, 0, 0)
    assert medicoes(conn) == antes  # recarga não duplica nem muda nada
    linhas = conn.execute("SELECT arquivo_origem, hash_de, linhas FROM ar.manifesto_ingestao ORDER BY id_carga").fetchall()
    assert linhas == [("RAMQAr_teste.xlsx", "silver", 3)] * 2


def test_valor_invalido_fica_so_no_bruto(conn, tmp_path):
    carregar(conn, silver(DUAS_HORAS), tmp_path)
    invalida = [m for m in medicoes(conn) if m[4] == "IF"][0]
    assert (invalida[3], invalida[5]) == (999.0, None)


def test_recarga_atualiza_valor_corrigido(conn, tmp_path):
    carregar(conn, silver(DUAS_HORAS), tmp_path)
    corrigido = [dict(DUAS_HORAS[0], valor_bruto=21.0)] + DUAS_HORAS[1:]
    carregar(conn, silver(corrigido), tmp_path)  # hash diferente: carrega
    assert medicoes(conn)[0][3:6] == (21.0, None, 21.0)


def test_preliminar_nao_substitui_validado(conn, tmp_path):
    carregar(conn, silver(DUAS_HORAS[:1]), tmp_path / "v")
    preliminar = silver([dict(DUAS_HORAS[0], valor_bruto=50.0, origem="preliminar")], arquivo="api.json")
    carregar(conn, preliminar, tmp_path / "p", nome="api")
    assert medicoes(conn)[0][3] == 20.0


def test_validado_substitui_preliminar(conn, tmp_path):
    preliminar = silver([dict(DUAS_HORAS[0], valor_bruto=50.0, origem="preliminar")], arquivo="api.json")
    carregar(conn, preliminar, tmp_path / "p", nome="api")
    carregar(conn, silver(DUAS_HORAS[:1]), tmp_path / "v")
    assert medicoes(conn)[0][3::3] == (20.0, "validado")


@pytest.mark.parametrize("mudanca, mensagem", [
    ({"id_estacao": "RGV99"}, "fora das dimensões"),
    ({"parametro": "XYZ"}, "fora das dimensões"),
    ({"unidade": "ppm"}, "unidade diferente"),
])
def test_dado_fora_das_dimensoes_para_a_carga_sem_gravar_nada(conn, tmp_path, mudanca, mensagem):
    with pytest.raises(ErroDeCarga, match=mensagem):
        carregar(conn, silver([dict(DUAS_HORAS[0], **mudanca)]), tmp_path)
    assert conn.execute("SELECT count(*) FROM ar.manifesto_ingestao").fetchone()[0] == 0
    assert medicoes(conn) == []


def test_variavel_do_chuva_es_com_outra_unidade_para_a_carga(conn):
    parametros = carga.ler_parametros(REFERENCIA)
    precip = next(p for p in parametros if p["parametro"] == "PRECIP")
    with pytest.raises(ErroDeCarga, match="precipitacao"):
        carga.cadastrar_parametros(conn, [dict(precip, unidade="cm")])


def test_migracao_do_co_para_ppm(conn, tmp_path):
    # banco de antes do ADR 0008: CO em µg/m³
    conn.execute("UPDATE public.dim_variavel SET unidade = 'µg/m³' WHERE codigo = 'co'")
    carregar(conn, silver([
        {"id_estacao": "RGV1", "parametro": "CO", "hora_inicio_utc": hora("2024-01-01T03:00"), "valor_bruto": 1145.6},
        {"id_estacao": "RGV1", "parametro": "CO", "hora_inicio_utc": hora("2024-01-01T04:00"), "valor_bruto": 99999.0,
         "flag": "IF", "classe_flag": "I"},
        {"id_estacao": "RGV1", "parametro": "MP10", "hora_inicio_utc": hora("2024-01-01T03:00"), "valor_bruto": 20.0}]),
        tmp_path)
    sql = (REFERENCIA.parents[1] / "sql" / "02_co_em_ppm.sql").read_text(encoding="utf-8")
    comandos = "\n".join(l for l in sql.splitlines() if not l.startswith(("\\", "BEGIN", "COMMIT", "SET client_encoding")))
    for _ in range(2):  # a segunda vez não muda nada
        conn.execute(comandos)
    linhas = conn.execute("""
        SELECT v.codigo, v.unidade, f.valor_bruto, f.valor_validado FROM ar.f_medicao_ar AS f
        JOIN public.dim_variavel AS v USING (id_variavel) ORDER BY v.codigo, f.hora_inicio_utc""").fetchall()
    assert linhas == [("co", "ppm", 1.0, 1.0), ("co", "ppm", 99999.0, None), ("mp10", "µg/m³", 20.0, 20.0)]


def test_estacao_ligada_ao_municipio_mesmo_na_orla(conn):
    # dois "municípios" quadrados: um contém a RGV1; a RGV4 fica a ~1 km do outro, no mar
    conn.execute("""
        INSERT INTO public.dim_macrorregiao (nome) VALUES ('Teste') ON CONFLICT DO NOTHING;
        INSERT INTO public.dim_microrregiao (nome, id_macrorregiao)
            SELECT 'Teste', id_macrorregiao FROM public.dim_macrorregiao WHERE nome = 'Teste' ON CONFLICT DO NOTHING;
        INSERT INTO public.dim_municipio (id_municipio, nome, id_microrregiao, geom)
        SELECT v.id, v.nome, mi.id_microrregiao, ST_Multi(ST_MakeEnvelope(v.x0, v.y0, v.x1, v.y1, 4674))
        FROM (VALUES (9900001, 'Teste Serra', -40.26, -20.21, -40.23, -20.18),
                     (9900002, 'Teste Vitória', -40.32, -20.33, -40.30, -20.30)) AS v(id, nome, x0, y0, x1, y1)
        CROSS JOIN public.dim_microrregiao AS mi WHERE mi.nome = 'Teste'
    """)
    sem_municipio = carga.cadastrar_estacoes(conn, carga.ler_estacoes(REFERENCIA))
    municipio = dict(conn.execute("""
        SELECT e.codigo, m.nome FROM public.dim_estacao AS e JOIN public.dim_municipio AS m USING (id_municipio)
    """).fetchall())
    assert municipio["RGV1"] == "Teste Serra"      # dentro do polígono
    assert municipio["RGV4"] == "Teste Vitória"    # fora, a menos de 2 km
    assert "SUL1" in sem_municipio                  # longe de tudo: fica sem município


def test_periodo_da_estacao_considera_so_valores_validos(conn, tmp_path):
    carregar(conn, silver(DUAS_HORAS), tmp_path)
    carga.atualizar_periodos(conn)
    rgv1 = conn.execute("""
        SELECT a.primeira_medicao, a.ultima_medicao FROM ar.dim_estacao_ar AS a
        JOIN public.dim_estacao AS e USING (id_estacao) WHERE e.codigo = 'RGV1'
    """).fetchone()
    assert rgv1 == (hora("2023-12-31T23:00"), hora("2023-12-31T23:00"))  # a hora com IF não conta


# --- banco igual à silver (#78) -----------------------------------------------------

def carregar_com_bronze(conn, tabela, pasta, **opcoes):
    """Com a planilha original presente: o SHA-256 dela não muda quando a regra muda."""
    bronze = pasta / "bronze"
    bronze.mkdir(exist_ok=True)
    (bronze / "RAMQAr_teste.xlsx").write_bytes(b"planilha original")
    return carga.carregar_arquivo(conn, gravar(tabela, pasta), bronze=bronze, **opcoes)


def test_regra_nova_recarrega_a_mesma_planilha(conn, tmp_path):
    antiga = [dict(DUAS_HORAS[0], valor_bruto=-500.0)] + DUAS_HORAS[1:]
    carregar_com_bronze(conn, silver(antiga), tmp_path)
    nova = [dict(DUAS_HORAS[0], valor_bruto=-500.0, valor_validado=None)] + DUAS_HORAS[1:]
    assert carregar_com_bronze(conn, silver(nova), tmp_path) == (3, 0, 1, 0)
    assert medicoes(conn)[0][3:6] == (-500.0, None, None)
    assert carregar_com_bronze(conn, silver(nova), tmp_path) is None


def test_carga_antiga_sem_impressao_do_conteudo_e_refeita(conn, tmp_path):
    carregar_com_bronze(conn, silver(DUAS_HORAS), tmp_path)
    conn.execute("UPDATE ar.manifesto_ingestao SET sha256_conteudo = NULL")
    assert carregar_com_bronze(conn, silver(DUAS_HORAS), tmp_path) == (3, 0, 0, 0)


def test_voltar_a_uma_versao_anterior_tambem_recarrega(conn, tmp_path):
    outra = [dict(DUAS_HORAS[0], valor_bruto=21.0)] + DUAS_HORAS[1:]
    for versao, alteradas in ((DUAS_HORAS, 0), (outra, 1), (DUAS_HORAS, 1)):
        assert carregar_com_bronze(conn, silver(versao), tmp_path).alteradas == alteradas
    assert medicoes(conn)[0][3] == 20.0


def test_linha_que_saiu_da_silver_sai_do_banco(conn, tmp_path):
    carregar(conn, silver(DUAS_HORAS[:1]), tmp_path / "outro", nome="outro")
    carregar(conn, silver(DUAS_HORAS, arquivo="B.xlsx"), tmp_path / "a", nome="B")
    assert carregar(conn, silver(DUAS_HORAS[:2], arquivo="B.xlsx"), tmp_path / "b", nome="B") == (2, 0, 0, 1)
    assert [m[:2] for m in medicoes(conn)] == [("RGV1", "MP10"), ("RGV1", "MP10")]  # a do outro arquivo fica


@pytest.mark.parametrize("codigo", [99999.0, -9999.0])
def test_banco_recusa_codigo_de_falha_como_valor(conn, tmp_path, codigo):
    psycopg = pytest.importorskip("psycopg")
    with pytest.raises(psycopg.errors.CheckViolation):
        carregar(conn, silver([dict(DUAS_HORAS[0], valor_bruto=codigo)]), tmp_path)
    assert medicoes(conn) == []


def test_conferencia_pega_a_diferenca_e_nao_grava(conn, tmp_path):
    grupos = {"RAMQAr_teste": gravar(silver(DUAS_HORAS), tmp_path)}
    assert carga.conferir(conn, grupos) == 3  # banco vazio: faltam todas
    assert medicoes(conn) == [] and conn.execute("SELECT count(*) FROM ar.manifesto_ingestao").fetchone()[0] == 0
    carregar(conn, silver(DUAS_HORAS), tmp_path)
    assert carga.conferir(conn, grupos) == 0
    conn.execute("UPDATE ar.f_medicao_ar SET valor_validado = valor_validado + 0.001 WHERE valor_bruto = 20")
    antes = medicoes(conn)
    assert carga.conferir(conn, grupos) == 1
    assert medicoes(conn) == antes
