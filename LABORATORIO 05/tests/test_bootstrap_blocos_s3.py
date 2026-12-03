"""Referência por expansão explícita dos dias e casos sem IC identificável."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from analise.bootstrap_blocos import (MEDIDAS, _estatisticas, intervalos_endpoint)


def dados_exemplo():
    linhas = []
    for dia in range(6):
        for hora, latencia in [(1, 10+dia), (5, 18-dia/2),
                               (15, 22+dia*2), (18, 12+dia)]:
            linhas.append({"timestamp": pd.Timestamp("2026-11-20T00:00Z")
                           + pd.Timedelta(days=dia, hours=hora),
                           "endpoint": "GetServerInfo", "latencia_ms": float(latencia),
                           "usuarios_online": float(100+dia*3+hora),
                           "latencia_analisavel": True,
                           "periodo": "pico" if 14 <= hora < 22 else "fora_do_pico"})
    return pd.DataFrame(linhas)


def referencia_expandida(dados, repeticoes=121, semente=42, fuso="UTC"):
    blocos = [g for _, g in dados.groupby(dados.timestamp.dt.tz_convert(fuso).dt.date)]
    sorteios = np.random.default_rng(semente).integers(0, len(blocos),
                                                     size=(repeticoes, len(blocos)))
    saida = []
    for sorteio in sorteios:
        amostra = pd.concat([blocos[i] for i in sorteio], ignore_index=True)
        amostra = amostra.loc[amostra.latencia_analisavel]
        p = amostra.loc[amostra.periodo.eq("pico"), "latencia_ms"].to_numpy()
        f = amostra.loc[amostra.periodo.eq("fora_do_pico"), "latencia_ms"].to_numpy()
        diferenca = cliff = rho = np.nan
        if len(p) >= 2 and len(f) >= 2:
            diferenca = np.median(p)-np.median(f)
            cliff = (np.sum(p[:, None] > f[None, :])-np.sum(p[:, None] < f[None, :]))/(len(p)*len(f))
        pares = amostra.loc[amostra.usuarios_online.notna()]
        if len(pares) >= 3 and pares.usuarios_online.nunique() > 1 and pares.latencia_ms.nunique() > 1:
            rho = stats.spearmanr(pares.usuarios_online, pares.latencia_ms).statistic
        saida.append([diferenca, cliff, rho])
    return np.array(saida)


def test_intervalos_coincidem_com_expansao_de_dias_e_scipy():
    dados = dados_exemplo()
    dados.loc[0, "usuarios_online"] = np.nan
    dados.loc[5, "latencia_analisavel"] = False
    esperado = referencia_expandida(dados)
    obtido = intervalos_endpoint(dados, n_resamples=121).set_index("medida")
    for i, medida in enumerate(MEDIDAS):
        validos = np.isfinite(esperado[:, i])
        limites = np.quantile(esperado[validos, i], [.025, .975], method="linear")
        assert obtido.loc[medida, ["ic_inf", "ic_sup"]].to_numpy(dtype=float) == pytest.approx(limites)
        assert obtido.loc[medida, "n_resamples_validos"] == validos.sum()
        assert obtido.loc[medida, "n_resamples_invalidos"] == (~validos).sum()
    assert obtido.loc["rho_spearman", "estimativa"] == pytest.approx(
        stats.spearmanr(dados.loc[dados.latencia_analisavel & dados.usuarios_online.notna(), "usuarios_online"],
                       dados.loc[dados.latencia_analisavel & dados.usuarios_online.notna(), "latencia_ms"]).statistic)


def test_pesos_equivalem_a_replicacao_com_empates_e_pares():
    lat = np.array([1., 2., 2., 3., 4., 4.])
    usuarios = np.array([9., 8., 8., 7., 6., 6.])
    pico = np.array([False, False, True, True, False, True])
    pesos = np.array([[1, 2, 0, 1, 2, 2], [0, 0, 2, 2, 2, 1]])
    real = _estatisticas(lat, usuarios, np.ones(6, dtype=bool), pico, pesos)
    for i, w in enumerate(pesos):
        indices = np.repeat(np.arange(len(lat)), w)
        x, u, grupo = lat[indices], usuarios[indices], pico[indices]
        p, f = x[grupo], x[~grupo]
        assert real[i, 0] == pytest.approx(np.median(p)-np.median(f))
        assert real[i, 1] == pytest.approx(2*stats.mannwhitneyu(p, f).statistic/(len(p)*len(f))-1)
        assert real[i, 2] == pytest.approx(stats.spearmanr(u, x).statistic)


def test_reprodutivel_independente_da_ordem_e_nao_modifica_entrada():
    dados = dados_exemplo()
    antes = dados.copy(deep=True)
    a = intervalos_endpoint(dados, n_resamples=301)
    b = intervalos_endpoint(dados.sample(frac=1, random_state=5), n_resamples=301)
    c = intervalos_endpoint(dados, n_resamples=301)
    pd.testing.assert_frame_equal(a, b)
    pd.testing.assert_frame_equal(a, c)
    pd.testing.assert_frame_equal(dados, antes)


def test_dias_do_pacifico_nao_sao_divididos_pela_meia_noite_utc():
    dados = dados_exemplo().iloc[:4].copy()
    dados["timestamp"] = pd.to_datetime(["2026-12-01T23:17:00Z", "2026-12-02T00:17:00Z",
                                        "2026-12-08T23:17:00Z", "2026-12-09T00:17:00Z"])
    dados["periodo"] = ["pico", "fora_do_pico", "pico", "fora_do_pico"]
    local = intervalos_endpoint(dados, n_resamples=40, fuso_blocos="America/Los_Angeles")
    utc = intervalos_endpoint(dados, n_resamples=40)
    assert local.n_blocos.eq(2).all()
    assert local.status.eq("blocos_insuficientes").all()
    assert local.ic_inf.isna().all() and local.ic_sup.isna().all()
    assert utc.n_blocos.eq(4).all()
    assert local.fuso_blocos.eq("America/Los_Angeles").all()


def test_poucos_blocos_nao_declara_replicas_que_nao_foram_executadas():
    dados = dados_exemplo().iloc[:8]
    resultado = intervalos_endpoint(dados, n_resamples=100)
    assert resultado.n_blocos.eq(2).all()
    assert resultado.status.eq("blocos_insuficientes").all()
    assert resultado.n_resamples_executados.eq(0).all()
    assert resultado.n_resamples_validos.eq(0).all()
    assert resultado.n_resamples_invalidos.eq(0).all()
    assert resultado.ic_inf.isna().all()


def test_outliers_marcados_nao_analise_nao_entram_nas_medidas():
    dados = dados_exemplo()
    dados.loc[0, ["latencia_ms", "latencia_analisavel"]] = [1e10, False]
    a = intervalos_endpoint(dados, n_resamples=221)
    dados.loc[0, "latencia_ms"] = 1e200
    b = intervalos_endpoint(dados, n_resamples=221)
    pd.testing.assert_frame_equal(a, b)
    assert a.n_observacoes_medida.eq(len(dados)-1).all()


def test_estimativa_indefinida_sem_grupo_ou_covariavel_variavel():
    dados = dados_exemplo()
    dados["usuarios_online"] = 42
    dados["periodo"] = "pico"
    resultado = intervalos_endpoint(dados, n_resamples=30)
    assert resultado.estimativa.isna().all()
    assert resultado.status.eq("estimativa_indefinida").all()
    assert resultado.ic_inf.isna().all()


def test_faltante_nao_e_imputado_e_pares_completos_permanecem_juntos():
    dados = dados_exemplo()
    dados.loc[dados.index % 3 == 0, "usuarios_online"] = np.nan
    resultado = intervalos_endpoint(dados, n_resamples=101).set_index("medida")
    assert resultado.loc["diferenca_medianas_ms", "n_observacoes_medida"] == 24
    assert resultado.loc["rho_spearman", "n_observacoes_medida"] == 16
    assert resultado.loc["rho_spearman", "n_resamples_validos"] > 90


def test_menos_de_90_por_cento_validas_omite_ic_e_contabiliza_invalidez():
    dados = dados_exemplo().iloc[:12].copy()
    # Três dias contribuem para a medida, mas o pico existe em somente um.
    dados["periodo"] = "fora_do_pico"
    dados.loc[dados.index < 2, "periodo"] = "pico"
    resultado = intervalos_endpoint(dados, n_resamples=2000).set_index("medida")
    linha = resultado.loc["diferenca_medianas_ms"]
    assert linha.status == "replicas_validas_insuficientes"
    assert linha.n_resamples_validos < 1800
    assert linha.n_resamples_validos + linha.n_resamples_invalidos == 2000
    assert pd.isna(linha.ic_inf) and pd.isna(linha.ic_sup)


def test_exclusoes_informadas_quando_pelo_menos_90_por_cento_validas():
    dados = dados_exemplo().iloc[:12].copy()
    # Dois dos três dias contêm pico; só a réplica com três vezes o terceiro
    # dia fica sem o grupo (~1/27, abaixo do limiar operacional de 10%).
    dados.loc[dados.index >= 8, "periodo"] = "fora_do_pico"
    resultado = intervalos_endpoint(dados, n_resamples=2000).set_index("medida")
    linha = resultado.loc["diferenca_medianas_ms"]
    assert 1800 <= linha.n_resamples_validos < 2000
    assert linha.status == "ok_condicional_replicas_validas"
    assert np.isfinite([linha.ic_inf, linha.ic_sup]).all()


def test_intervalo_degenerado_nao_e_chamado_certeza_populacional():
    dados = dados_exemplo()
    dados["latencia_ms"] = np.where(dados.periodo.eq("pico"), 10., 1.)
    resultado = intervalos_endpoint(dados, n_resamples=101).set_index("medida")
    assert resultado.loc["diferenca_medianas_ms", "ic_inf"] == 9
    assert resultado.loc["delta_cliff", "ic_sup"] == 1
    assert resultado.loc["delta_cliff", "status"] == "intervalo_degenerado"
    assert "certeza" in resultado.loc["delta_cliff", "motivo"]


def test_header_only_tem_resultados_ausentes_sem_excecao():
    dados = dados_exemplo().iloc[:0]
    resultado = intervalos_endpoint(dados, n_resamples=10)
    assert len(resultado) == 3
    assert resultado.estimativa.isna().all()
    assert resultado.ic_inf.isna().all()
    assert resultado.n_resamples_executados.eq(0).all()


@pytest.mark.parametrize("argumentos", [
    {"n_resamples": 1}, {"n_resamples": True}, {"n_resamples": 4.5},
    {"semente": -1}, {"semente": True}, {"confianca": 0},
    {"confianca": 1}, {"confianca": float("nan")}, {"confianca": True},
    {"fuso_blocos": "fuso_inventado"},
])
def test_parametros_invalidos_rejeitados(argumentos):
    with pytest.raises(ValueError):
        intervalos_endpoint(dados_exemplo(), **argumentos)


@pytest.mark.parametrize("coluna,valor", [
    ("timestamp", "2026-11-19T00:00:00"), ("timestamp", "sem-data"),
    ("endpoint", ""), ("latencia_analisavel", "sim"),
    ("latencia_ms", -1.), ("latencia_ms", np.inf),
    ("usuarios_online", -1.), ("usuarios_online", np.inf),
    ("periodo", "inventado"),
])
def test_entrada_preparada_incoerente_rejeitada(coluna, valor):
    dados = dados_exemplo()
    if coluna in ("timestamp", "latencia_analisavel"):
        dados[coluna] = dados[coluna].astype(object)
    dados.loc[0, coluna] = valor
    with pytest.raises(ValueError):
        intervalos_endpoint(dados, n_resamples=10)


def test_nao_permite_reunir_endpoints_como_replicas():
    dados = dados_exemplo()
    dados.loc[0, "endpoint"] = "Outro"
    with pytest.raises(ValueError, match="único endpoint"):
        intervalos_endpoint(dados, n_resamples=10)
