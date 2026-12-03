"""Sensibilidades da Sprint 3: nenhuma alteração dos dados ou seleção de falhas."""
import csv
from hashlib import sha256
import json

import numpy as np
import pandas as pd
import pytest

from analise.analise import preparar_dados, testar_hipoteses as calcular_hipoteses
from analise.piloto import COLUNAS
from analise import robustez

CONFIG = {"usuarios_online": {"nome": "ValveStats"},
          "endpoints": [{"nome": "GetServerInfo"}, {"nome": "ServicoB"}]}


def linha(ts, latencia=100, *, endpoint="GetServerInfo", status="200", erro="", usuarios=30_000_000):
    return dict(zip(COLUNAS, [ts, endpoint, status, latencia, usuarios, erro, 1_000_000]))


def gravar(tmp_path, linhas):
    caminho = tmp_path/"coleta.csv"
    with caminho.open("w", newline="", encoding="utf-8") as stream:
        escritor = csv.DictWriter(stream, fieldnames=COLUNAS)
        escritor.writeheader()
        escritor.writerows(linhas)
    return caminho


def dados(tmp_path, linhas):
    return preparar_dados(gravar(tmp_path, linhas), config=CONFIG)[0]


def amostra():
    linhas = []
    for dia in range(19, 23):
        for hora, latencia in ((1, 80), (2, 100), (14, 140), (15, 180)):
            for endpoint in ("GetServerInfo", "ServicoB"):
                linhas.append(linha(f"2026-11-{dia:02d}T{hora:02d}:17:00Z",
                                    latencia+dia, endpoint=endpoint,
                                    usuarios=25_000_000+hora*100_000+dia*1000))
    return linhas


def test_tukey_por_endpoint_sem_excluir_falhas_ou_mutar_origem(tmp_path):
    latencias = [10, 10, 11, 12, 13, 14, 15, 16, 1000]
    linhas = [linha(f"2026-11-19T{hora:02d}:17:00Z", valor)
              for hora, valor in zip(range(6, 15), latencias)]
    linhas += [linha("2026-11-19T15:17:00Z", 99999, status="503", erro="HTTP 503"),
               linha("2026-11-19T16:17:00Z", 88888, status="", erro=""),
               linha("2026-11-19T17:17:00Z", 1000, endpoint="ServicoB")]
    fonte = dados(tmp_path, linhas)
    antes = fonte.copy(deep=True)
    resultado = robustez.criar_cenarios(fonte)
    pd.testing.assert_frame_equal(fonte, antes)
    assert tuple(resultado["cenarios"]) == robustez.CENARIOS
    outliers = resultado["outliers"].set_index("endpoint")
    assert outliers.loc["GetServerInfo", "n_latencias"] == 9
    assert outliers.loc["GetServerInfo", "n_outliers"] == 1
    assert "2026-11-19T14:17:00Z" in outliers.loc["GetServerInfo", "timestamps_outliers_utc"]
    assert outliers.loc["ServicoB", "status"] == "amostra_insuficiente"
    completo, sem = resultado["cenarios"]["completo"], resultado["cenarios"]["sem_outliers"]
    assert len(completo) == len(sem) == len(fonte)
    assert completo.latencia_analisavel.sum() - sem.latencia_analisavel.sum() == 1
    pd.testing.assert_series_equal(completo.sucesso_operacional, sem.sucesso_operacional)
    pd.testing.assert_series_equal(completo.tentativa_classificavel, sem.tentativa_classificavel)
    assert sem.loc[sem.outlier_tukey, "latencia_ms"].tolist() == [1000]


def test_sem_outliers_preserva_inteiramente_tabela_h3(tmp_path):
    linhas = [linha(f"2026-12-01T{h:02d}:17:00Z", valor)
              for h, valor in [(10, 10), (11, 11), (12, 12), (13, 13), (14, 10000)]]
    linhas += [linha("2026-12-01T23:17:00Z", 200, status="503", erro="HTTP 503"),
               linha("2026-12-02T00:17:00Z", 100)]
    resultado = robustez.criar_cenarios(dados(tmp_path, linhas))
    completo = calcular_hipoteses(resultado["cenarios"]["completo"], ["GetServerInfo", "ServicoB"])
    sem = calcular_hipoteses(resultado["cenarios"]["sem_outliers"], ["GetServerInfo", "ServicoB"])
    for campo in ("n1", "n2", "estatistica", "p_valor", "tabela_2x2", "efeito"):
        pd.testing.assert_series_equal(
            completo.loc[completo.hipotese.eq("H3"), campo].reset_index(drop=True),
            sem.loc[sem.hipotese.eq("H3"), campo].reset_index(drop=True))


def test_tercas_utc_e_pacifico_preservam_rotulos_e_janela_que_cruza_meia_noite(tmp_path):
    tempos = ["2026-12-01T00:17:00Z", "2026-12-01T23:17:00Z",
              "2026-12-02T00:17:00Z", "2026-12-02T01:17:00Z",
              "2026-12-02T08:17:00Z"]
    resultado = robustez.criar_cenarios(dados(tmp_path, [linha(t) for t in tempos]))
    utc = resultado["cenarios"]["tercas_utc"]
    pacifico = resultado["cenarios"]["tercas_pacifico"]
    assert len(utc) == 2 and len(pacifico) == 3
    assert utc.timestamp.dt.day_of_week.eq(1).all()
    assert pacifico.timestamp.dt.tz_convert("America/Los_Angeles").dt.day_of_week.eq(1).all()
    assert pacifico.janela_manutencao.all()
    assert resultado["cenarios"]["completo"].timestamp.tolist() == list(pd.to_datetime(tempos, utc=True))


def test_amostra_constante_e_grupos_vazios_nao_inventam_outliers(tmp_path):
    fonte = dados(tmp_path, [linha(f"2026-11-19T{h:02d}:17:00Z", 100)
                             for h in range(8)])
    resultado = robustez.criar_cenarios(fonte)
    assert not resultado["cenarios"]["completo"].outlier_tukey.any()
    outliers = resultado["outliers"].set_index("endpoint")
    assert outliers.loc["GetServerInfo", "iqr_ms"] == 0
    assert outliers.loc["ServicoB", "n_latencias"] == 0
    assert resultado["cenarios"]["tercas_utc"].empty


def test_criar_cenarios_aceita_indices_duplicados_sem_marcar_outro_endpoint(tmp_path):
    fonte = dados(tmp_path, amostra())
    fonte.index = [0]*len(fonte)
    resultado = robustez.criar_cenarios(fonte)
    assert len(resultado["cenarios"]["completo"]) == len(fonte)
    assert resultado["outliers"].n_outliers.eq(0).all()


@pytest.mark.parametrize("campo,valor", [("latencia_analisavel", "sim"),
                                         ("timestamp", "2026-11-19"),
                                         ("latencia_ms", np.inf)])
def test_dataframe_nao_preparado_rejeitado(tmp_path, campo, valor):
    fonte = dados(tmp_path, [linha("2026-11-19T00:17:00Z")])
    if campo == "timestamp":
        fonte[campo] = pd.Series([valor])
    elif campo == "latencia_analisavel":
        fonte[campo] = pd.Series([valor])
    else:
        fonte.loc[0, campo] = valor
    with pytest.raises(ValueError):
        robustez.criar_cenarios(fonte)


def test_execucao_reproduzivel_por_cenario_e_familias_preservadas(tmp_path):
    entrada = gravar(tmp_path, amostra())
    antes = entrada.read_bytes()
    a = robustez.executar_robustez(entrada, config=CONFIG, n_resamples=30)
    b = robustez.executar_robustez(entrada, config=CONFIG, n_resamples=30)
    pd.testing.assert_frame_equal(a["intervalos"], b["intervalos"])
    pd.testing.assert_frame_equal(a["hipoteses"], b["hipoteses"])
    assert len(a["hipoteses"]) == 4*2*3
    assert len(a["intervalos"]) == 4*2*3
    assert a["hipoteses"].m_familia.eq(3).all()
    assert a["metadados"]["fim_filtro_exclusivo_utc"] == robustez.CORTE
    assert a["metadados"]["bootstrap"]["n_resamples"] == 30
    assert entrada.read_bytes() == antes
    assert a["metadados"]["sha256_csv"] == sha256(antes).hexdigest()


def test_fuso_dos_blocos_de_tercas_pacifico_e_explicito(tmp_path):
    linhas = [linha(t, latencia=i+100, usuarios=i+10_000_000)
              for i, t in enumerate([
                  "2026-11-24T16:17:00Z", "2026-11-24T23:17:00Z", "2026-11-25T00:17:00Z",
                  "2026-12-01T16:17:00Z", "2026-12-01T23:17:00Z", "2026-12-02T00:17:00Z"]) ]
    resultado = robustez.executar_robustez(gravar(tmp_path, linhas), config=CONFIG, n_resamples=20)
    intervalos = resultado["intervalos"].query("cenario == 'tercas_pacifico' and endpoint == 'GetServerInfo'")
    assert intervalos.fuso_blocos.eq("America/Los_Angeles").all()
    assert intervalos.n_blocos.eq(2).all()
    assert intervalos.ic_inf.isna().all() and intervalos.ic_sup.isna().all()


def test_corte_exclusivo_nao_admite_dados_apos_o_congelamento(tmp_path):
    entrada = gravar(tmp_path, [linha("2026-12-02T23:17:00Z"),
                               linha("2026-12-03T00:00:00Z")])
    resultado = robustez.executar_robustez(entrada, config=CONFIG, n_resamples=20)
    assert len(resultado["dados"]) == 1
    assert resultado["metadados"]["linhas_fora_filtro_temporal"] == 1


@pytest.mark.parametrize("kwargs", [{"n_resamples": 0}, {"n_resamples": True},
    {"semente": -1}, {"confianca": 1}, {"confianca": "alta"}, {"confianca": True}])
def test_parametros_invalidos_falham_antes_da_coleta(tmp_path, kwargs):
    with pytest.raises(ValueError):
        robustez.executar_robustez(tmp_path/"arquivo_nao_existe.csv", **kwargs)


def test_salvar_resultados_preserva_fonte_e_registra_hashes(tmp_path):
    entrada = gravar(tmp_path, amostra())
    antes = entrada.read_bytes()
    resultado = robustez.executar_robustez(entrada, config=CONFIG, n_resamples=20)
    caminhos = robustez.salvar_resultados(resultado, tmp_path/"saida")
    assert set(caminhos) == {"dados", "hipoteses", "intervalos", "outliers", "metadados"}
    meta = json.loads(caminhos["metadados"].read_text())
    for nome, digest in meta["sha256_artefatos"].items():
        assert sha256((tmp_path/"saida"/nome).read_bytes()).hexdigest() == digest
    assert entrada.read_bytes() == antes
    assert "sha256_artefatos" not in resultado["metadados"]
    with pytest.raises(ValueError, match="pasta de resultados"):
        robustez.salvar_resultados(resultado, tmp_path)


def test_cli_execucao_reduzida_controlada(tmp_path, capsys):
    entrada = gravar(tmp_path, amostra())
    config = tmp_path/"config.json"
    config.write_text(json.dumps(CONFIG))
    assert robustez.main(["--entrada", str(entrada), "--config", str(config),
                          "--saida", str(tmp_path/"saida"), "--n-resamples", "20"]) == 0
    assert "Robustez exploratória" in capsys.readouterr().out
    assert (tmp_path/"saida"/"metadados.json").exists()
