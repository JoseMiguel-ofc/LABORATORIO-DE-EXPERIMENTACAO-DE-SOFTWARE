"""Reprodução do pacote da Sprint 3 e vínculo entre dados, tabelas e documento."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

import numpy as np
import pandas as pd
import pytest

from analise import gerar_tabelas as gerador
from analise.piloto import COLUNAS

CONFIG = {"usuarios_online": {"nome": "ValveStats"},
          "endpoints": [{"nome": "GetServerInfo"}, {"nome": "ServicoB"}]}


def fonte(tmp_path, vazio=False):
    caminho = tmp_path / "coleta.csv"
    rng = np.random.default_rng(9)
    linhas = []
    if not vazio:
        for dia in range(23, 29):
            for hora in (0, 1, 5, 10, 14, 17, 20, 23):
                pico = 14 <= hora < 22
                for endpoint in ("ValveStats", "GetServerInfo", "ServicoB"):
                    lat = rng.lognormal(np.log(140 if pico else 100), .15)
                    if dia == 28 and hora == 0 and endpoint == "GetServerInfo":
                        lat = 9000
                    linhas.append([f"2026-11-{dia}T{hora:02d}:17:00Z", endpoint, "200",
                                   str(lat), str(32_000_000 if pico else 25_000_000), "", "1000000"])
    with caminho.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(COLUNAS)
        writer.writerows(linhas)
    return caminho


def checar_links(documento):
    for destino in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", documento.read_text()):
        if "://" not in destino and not destino.startswith("#"):
            arquivo = unquote(destino.split("#")[0])
            assert (documento.parent/arquivo).exists(), destino


def test_geracao_completa_preserva_fonte_e_produz_tabelas_e_rascunho(tmp_path):
    entrada = fonte(tmp_path)
    antes = entrada.read_bytes()
    saida = tmp_path/"pacote com espaço"
    caminhos = gerador.gerar(entrada, saida, config=CONFIG, n_resamples=100)
    assert entrada.read_bytes() == antes
    documento = caminhos["documento"]
    assert documento.parent == saida
    texto = documento.read_text()
    assert "Rascunho do documento final" in texto
    assert "Tentativas" in texto and "ICs percentis" in texto
    assert "2 serviços" in texto and "família secundária de 3" in texto
    assert "não foi verificada" in texto
    assert "## 6. Classificação" in texto
    assert "### 1. GQM" in texto
    assert not any(linha.startswith("## 1. GQM") for linha in texto.splitlines())
    checar_links(documento)
    hip = pd.read_csv(caminhos["robustez_hipoteses"])
    ic = pd.read_csv(caminhos["robustez_intervalos"])
    assert len(hip) == 4*2*3 and len(ic) == 4*2*3
    assert ic.n_resamples.eq(100).all()
    sem = hip.query("cenario == 'sem_outliers' and hipotese == 'H3'").set_index("endpoint")
    completo = hip.query("cenario == 'completo' and hipotese == 'H3'").set_index("endpoint")
    for campo in ("n1", "n2", "p_valor", "status"):
        pd.testing.assert_series_equal(sem[campo], completo[campo])
    for nome in ("latencia_hora", "boxplot_periodo", "dispersao_usuarios", "ic_efeitos"):
        assert caminhos[nome].read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_metadados_conferem_dados_codigo_e_todos_artefatos(tmp_path):
    entrada = fonte(tmp_path)
    caminhos = gerador.gerar(entrada, tmp_path/"saida", config=CONFIG, n_resamples=60)
    meta = json.loads(caminhos["metadados"].read_text())
    assert meta["sha256_csv"] == sha256(entrada.read_bytes()).hexdigest()
    assert meta["fonte_congelada_verificada"] is False
    assert meta["bootstrap"]["n_resamples"] == 60
    assert meta["sha256_gerador"] == sha256(Path(gerador.__file__).read_bytes()).hexdigest()
    for chave, dados in meta["artefatos"].items():
        arquivo = caminhos["metadados"].parent/dados["caminho"]
        assert arquivo.resolve() == caminhos[chave].resolve()
        assert dados["sha256"] == sha256(arquivo.read_bytes()).hexdigest(), chave


def test_reexecutar_mesma_semente_preserva_numeros_e_nao_le_resultado_antigo(tmp_path):
    entrada = fonte(tmp_path)
    saida = tmp_path/"saida"
    a = gerador.gerar(entrada, saida, config=CONFIG, n_resamples=80)
    intervalos = a["robustez_intervalos"].read_bytes()
    hipoteses = a["robustez_hipoteses"].read_bytes()
    a["tabela_descritiva_endpoint"].write_text("resultado adulterado", encoding="utf-8")
    b = gerador.gerar(entrada, saida, config=CONFIG, n_resamples=80)
    assert b["robustez_intervalos"].read_bytes() == intervalos
    assert b["robustez_hipoteses"].read_bytes() == hipoteses
    assert "resultado adulterado" not in b["tabela_descritiva_endpoint"].read_text()


def test_sem_dados_nao_inventa_resultados_e_ainda_gera_documento(tmp_path):
    caminhos = gerador.gerar(fonte(tmp_path, vazio=True), tmp_path/"vazio",
                              config=CONFIG, n_resamples=20)
    ic = pd.read_csv(caminhos["robustez_intervalos"])
    assert ic.ic_inf.isna().all() and ic.ic_sup.isna().all()
    assert "sem dados" in caminhos["documento"].read_text()
    checar_links(caminhos["documento"])


def test_tabela_markdown_preserva_contingencia_e_indefinidos():
    texto = gerador.tabela_md(pd.DataFrame({"tabela": [[[0, 3], [0, 9]]], "efeito": [None]}))
    assert "[[0, 3], [0, 9]]" in texto
    assert "não estimável" in texto


def test_tag_ausente_nao_e_declarada_congelada(monkeypatch):
    def ausente(*args, **kwargs):
        raise subprocess.CalledProcessError(128, args[0])
    monkeypatch.setattr(gerador.subprocess, "run", ausente)
    r = gerador.verificar_tag("qualquer-hash")
    assert r["tag_local_disponivel"] is False
    assert r["csv_fonte_corresponde_tag"] is False


def test_tag_e_confirmada_somente_quando_csv_corresponde(monkeypatch):
    from types import SimpleNamespace
    dados = b"timestamp,endpoint\n"
    def responder(args, **kwargs):
        return SimpleNamespace(stdout=b"commit-do-teste\n" if args[1] == "rev-parse" else dados)
    monkeypatch.setattr(gerador.subprocess, "run", responder)
    assert gerador.verificar_tag(sha256(dados).hexdigest())["csv_fonte_corresponde_tag"] is True
    assert gerador.verificar_tag("outro")["csv_fonte_corresponde_tag"] is False


def test_documento_nao_pode_sobrescrever_bruto(tmp_path):
    entrada = fonte(tmp_path)
    antes = entrada.read_bytes()
    with pytest.raises(ValueError, match="sobrescrever"):
        gerador.gerar(entrada, tmp_path/"saida", documento=entrada, config=CONFIG, n_resamples=10)
    assert entrada.read_bytes() == antes


def test_fonte_dentro_da_saida_e_recusada_antes_de_sobrescrever(tmp_path):
    entrada = fonte(tmp_path)
    antes = entrada.read_bytes()
    with pytest.raises(ValueError, match="fora da pasta de saída"):
        gerador.gerar(entrada, tmp_path, config=CONFIG, n_resamples=10)
    assert entrada.read_bytes() == antes


def test_cli_erro_de_fuso_e_parametros_invalido(tmp_path, capsys):
    entrada = fonte(tmp_path)
    with pytest.raises(SystemExit) as erro:
        gerador.main(["--entrada", str(entrada), "--inicio", "2026-11-26"])
    assert erro.value.code == 2
    assert "fuso" in capsys.readouterr().err


def test_cli_reduzido_usa_saida_independente_do_documento_oficial(tmp_path, capsys):
    entrada = fonte(tmp_path)
    config = tmp_path/"config.json"
    config.write_text(json.dumps(CONFIG))
    saida = tmp_path/"diagnostico"
    assert gerador.main(["--entrada", str(entrada), "--config", str(config),
                         "--saida", str(saida), "--n-resamples", "30"]) == 0
    texto = capsys.readouterr().out
    assert "Execução reduzida" in texto
    assert (saida/"relatorio_rascunho.md").is_file()
