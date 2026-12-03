import csv
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from coleta.coletar import COLUNAS, carregar_config
from impacto import estimativa_impacto as imp

CONFIG = carregar_config()
ENDPOINTS = [CONFIG["usuarios_online"]["nome"]] + [e["nome"] for e in CONFIG["endpoints"]]


def gerar_csv(caminho, dias=10, fator_pico=1.4, semente=3):
    """Uma rodada por hora; no pico (14h-22h UTC) a latência é ``fator_pico`` vezes maior."""
    rng = np.random.default_rng(semente)
    inicio = pd.Timestamp("2026-11-23 00:17", tz="UTC")
    linhas = []
    for h in range(dias * 24):
        t = inicio + pd.Timedelta(hours=h)
        pico = 14 <= t.hour < 22
        usuarios = int((34e6 if pico else 28e6) + rng.normal(0, 3e5))
        for endpoint in ENDPOINTS:
            linhas.append({
                "timestamp": t.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "endpoint": endpoint, "status": 200,
                "latencia_ms": f"{rng.lognormal(np.log(100 * (fator_pico if pico else 1)), 0.15):.1f}",
                "usuarios_online": usuarios, "erro": "", "jogadores_top": int(usuarios * 0.05)})
            t += pd.Timedelta(seconds=1.2)
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(linhas)
    return caminho


def test_horas_espera():
    # 100 ms × 1 milhão × 10 req × 1 sessão = 1e9 ms = 277,8 h
    assert imp.horas_espera(100, 1e6, 10, 1) == pytest.approx(1e9 / 3.6e6)
    assert imp.horas_espera(-50, 1e6, 10, 1) == 0
    assert np.isnan(imp.horas_espera(float("nan"), 1e6, 10, 1))


def test_bootstrap_por_dia_recupera_o_delta():
    rng = np.random.default_rng(0)
    linhas = []
    for dia in range(12):
        for _ in range(8):
            linhas.append({"dia": dia, "periodo": "pico", "latencia_ms": rng.normal(130, 5)})
        for _ in range(16):
            linhas.append({"dia": dia, "periodo": "fora_do_pico", "latencia_ms": rng.normal(100, 5)})
    delta, baixo, alto, validas = imp.delta_bootstrap_dias(pd.DataFrame(linhas), n_boot=500)
    assert 25 < delta < 35 and 0 < baixo < delta < alto
    assert validas == 500


def test_bootstrap_com_um_dia_so_de_pico_fica_sem_ic():
    lat = pd.DataFrame({"dia": [0, 0, 1, 1, 2, 2], "periodo": ["pico", "pico"] + ["fora_do_pico"] * 4,
                        "latencia_ms": [10, 11, 5, 6, 5, 6]})
    delta, baixo, alto, validas = imp.delta_bootstrap_dias(lat, n_boot=200)
    assert delta == pytest.approx(5.0)
    assert np.isnan(baixo) and np.isnan(alto) and validas < 200


def test_gerar_no_dataset_sintetico(tmp_path):
    caminho = gerar_csv(tmp_path / "coleta.csv")
    tabela, texto = imp.gerar(caminho, tmp_path / "res", n_boot=300)
    assert list(tabela["endpoint"]) == [e["nome"] for e in CONFIG["endpoints"]]
    assert (tabela["n_pico"] == 80).all() and (tabela["n_fora"] == 160).all()
    assert (tabela["delta_ms"] > 25).all() and (tabela["ic95_baixo_ms"] > 0).all()
    assert (tabela["horas_dia_min"] <= tabela["horas_dia_central"]).all()
    assert (tabela["horas_dia_central"] <= tabela["horas_dia_max"]).all()
    assert "Fórmula" in texto and "38.143.246" in texto
    for nome in ("impacto.csv", "impacto.md", "metadados.json"):
        assert (tmp_path / "res" / nome).exists()


def test_fim_exclusivo_filtra_o_periodo(tmp_path):
    caminho = gerar_csv(tmp_path / "coleta.csv")
    tabela, _ = imp.gerar(caminho, tmp_path / "res", fim="2026-11-28T00:00:00Z", n_boot=100)
    assert (tabela["n_pico"] == 40).all()


def test_dashboard_renderiza(tmp_path):
    pytest.importorskip("streamlit")
    pytest.importorskip("plotly")
    from streamlit.testing.v1 import AppTest
    caminho = gerar_csv(tmp_path / "coleta.csv", dias=8)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard" / "app.py"),
                            default_timeout=120)
    app.session_state["csv"] = str(caminho)
    app.run()
    assert not app.exception
    titulos = [h.value for h in app.header]
    assert "6. Resultados dos testes" in titulos and "7. Impacto estimado" in titulos
