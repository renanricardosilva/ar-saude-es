"""Testes da camada gold (ADR 0009). Os que usam `conn` precisam do banco de teste."""
from datetime import date, timedelta

import pandas as pd
import pytest

from src.database import gold
from tests.test_carga_ramqar import carregar, conn, hora, silver  # noqa: F401 (conn é fixture)


def horas(estacao, parametro, dia, valores, unidade="µg/m³"):
    """Um valor por hora local a partir de 00:00; None = hora sem medição."""
    inicio = hora(f"{dia}T03:00")  # 00:00 local em UTC
    return [{"id_estacao": estacao, "parametro": parametro, "unidade": unidade,
             "hora_inicio_utc": inicio + timedelta(hours=i), "valor_bruto": float(v)}
            for i, v in enumerate(valores) if v is not None]


def internacao(dia, municipio="320530", grupo="respiratoria", faixa="<1", eletiva=False, incompleto=False, obito=False):
    return {"data_internacao": pd.Timestamp(dia), "municipio_residencia": municipio, "grupo": grupo,
            "faixa_etaria": faixa, "eletiva": eletiva, "mes_incompleto": incompleto, "obito": obito}


INTERNACOES = pd.DataFrame([
    internacao("2025-03-01"), internacao("2025-03-01", obito=True),
    internacao("2025-03-01", eletiva=True),
    internacao("2025-03-01", grupo="circulatoria", faixa="80+", municipio="320520"),
    internacao("2025-03-01", municipio="320240"),   # Guarapari: fora do recorte
    internacao("2025-03-10"),
    internacao("2025-04-01", incompleto=True),
])


def montar(conn, tmp_path, medicoes):  # noqa: F811
    carregar(conn, silver(medicoes), tmp_path)
    gold.montar(conn, INTERNACOES)


def valor_dia(conn, estacao, parametro):  # noqa: F811
    return conn.execute("SELECT valor, horas_validas, limite, limite_etapa, acima_do_limite FROM ar.vw_gold_ar_estacao_dia "
                        "WHERE estacao = %s AND parametro = %s AND data = '2025-03-01'", (estacao, parametro)).fetchone()


def test_contagem_por_dia():
    c = gold.contar_por_dia(INTERNACOES)
    assert c["internacoes"].sum() == 7 and c["obitos"].sum() == 1
    assert not c.duplicated(gold.CHAVE).any()


def test_contagem_recusa_chave_vazia():
    with pytest.raises(ValueError):
        gold.contar_por_dia(INTERNACOES.assign(faixa_etaria=None))


def test_dia_precisa_de_16_horas_validas(conn, tmp_path):  # noqa: F811
    montar(conn, tmp_path, horas("RGV1", "MP10", "2025-03-01", [120] * 16)
           + horas("RGV2", "MP10", "2025-03-01", [40] * 15))
    assert valor_dia(conn, "RGV1", "MP10") == (120.0, 16, 100.0, "PI-2", True)
    assert valor_dia(conn, "RGV2", "MP10")[:2] == (None, 15)
    # a estação incompleta não entra na média regional
    assert conn.execute("SELECT valor, estacoes, estacoes_acima FROM ar.mv_gold_ar_regional_dia "
                        "WHERE parametro = 'MP10'").fetchall() == [(120.0, 1, 1)]


def test_cada_poluente_usa_a_media_do_seu_padrao(conn, tmp_path):  # noqa: F811
    serie = [10] * 12 + [90] * 8 + [10] * 4
    montar(conn, tmp_path, horas("RGV1", "NO2", "2025-03-01", serie) + horas("RGV1", "SO2", "2025-03-01", serie)
           + horas("RGV1", "O3", "2025-03-01", serie))
    assert valor_dia(conn, "RGV1", "NO2")[0] == 90.0                         # maior hora
    assert valor_dia(conn, "RGV1", "O3")[0] == 90.0                          # maior média de 8 horas
    assert valor_dia(conn, "RGV1", "SO2")[0] == pytest.approx(880 / 24)      # média do dia


def test_janela_de_8_horas_pede_6_validas(conn, tmp_path):  # noqa: F811
    # o pico isolado depois de um buraco não vira média de 8 horas sozinho
    serie = [10] * 14 + [None] * 7 + [500, 500, 500]
    montar(conn, tmp_path, horas("RGV1", "O3", "2025-03-01", serie))
    assert valor_dia(conn, "RGV1", "O3")[0] == 10.0


def test_pts_usa_o_limite_mais_restritivo_em_vigor(conn, tmp_path):  # noqa: F811
    montar(conn, tmp_path, horas("RGV1", "PTS", "2025-03-01", [50] * 24) + horas("RGV1", "PTS", "2025-07-01", [50] * 24)
           + horas("RGV1", "PTS", "2020-07-01", [50] * 24))
    assert conn.execute("SELECT data, limite, limite_norma FROM ar.vw_gold_ar_estacao_dia ORDER BY data").fetchall() == [
        (date(2020, 7, 1), None, None), (date(2025, 3, 1), 240.0, "CONAMA 506/2024"),
        (date(2025, 7, 1), 170.0, "Decreto ES 6.076-R/2025")]


def test_uma_linha_por_dia_com_zeros_e_recorte(conn, tmp_path):  # noqa: F811
    montar(conn, tmp_path, horas("RGV1", "MP10", "2025-03-01", [20] * 24) + horas("SUL1", "MP10", "2025-03-01", [80] * 24))
    linhas = conn.execute("SELECT data, respiratorias, circulatorias, respiratorias_eletivas, mp10 "
                          "FROM ar.mv_gold_dia ORDER BY data").fetchall()
    assert len(linhas) == 10                                          # 01 a 10/03, sem o mês incompleto
    assert linhas[0] == (date(2025, 3, 1), 2, 1, 1, 20.0)             # sem Guarapari e sem a estação do Sul
    assert linhas[1] == (date(2025, 3, 2), 0, 0, 0, None)
    assert conn.execute("SELECT count(*) FROM ar.vw_gold_internacao_dia").fetchone()[0] == 10 * 2 * 9


def test_defasagem_conta_dias_de_calendario(conn, tmp_path):  # noqa: F811
    montar(conn, tmp_path, horas("RGV1", "MP10", "2025-03-01", [20] * 24) + horas("RGV1", "MP10", "2025-03-04", [40] * 24))
    assert conn.execute("SELECT lag0, lag1, lag3, lag6 FROM ar.vw_gold_defasagem WHERE poluente = 'MP10' "
                        "AND data = '2025-03-07'").fetchone() == (None, None, 40.0, 20.0)


def test_remontar_da_o_mesmo_resultado(conn, tmp_path):  # noqa: F811
    montar(conn, tmp_path, horas("RGV1", "MP10", "2025-03-01", [20] * 24))
    antes = conn.execute("SELECT * FROM ar.mv_gold_dia ORDER BY data").fetchall()
    gold.montar(conn, INTERNACOES)
    assert conn.execute("SELECT * FROM ar.mv_gold_dia ORDER BY data").fetchall() == antes
