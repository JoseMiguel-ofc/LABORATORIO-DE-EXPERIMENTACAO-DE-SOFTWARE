"""Sprint 3 A: sensibilidade por serviço e ICs por reamostragem de dias.

Os cenários são fixados antes da execução: completo, latências sem extremos
de Tukey, terças em UTC e terças no fuso do Pacífico. O resultado é uma análise
exploratória de sensibilidade; não transforma valores-p IID em inferência
temporal válida. Uso: ``python -m analise.robustez``.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
from numbers import Integral, Real
from pathlib import Path
import platform

import numpy as np
import pandas as pd

from analise.analise import preparar_dados, testar_hipoteses
from analise.bootstrap_blocos import intervalos_endpoint
from analise.piloto import CSV_PADRAO, CONFIG_PADRAO

RAIZ = Path(__file__).resolve().parents[1]
CORTE = "2026-12-03T00:00:00Z"
SAIDA_PADRAO = RAIZ / "resultados" / "robustez"
CENARIOS = ("completo", "sem_outliers", "tercas_utc", "tercas_pacifico")
COLUNAS = {"timestamp", "endpoint", "latencia_ms", "latencia_analisavel",
           "usuarios_online", "sucesso_operacional", "tentativa_classificavel",
           "periodo", "janela_manutencao", "dia_semana"}


def _validar_dados(dados):
    if not isinstance(dados, pd.DataFrame) or not COLUNAS.issubset(dados.columns):
        raise ValueError("Os cenários exigem o dataframe preparado da análise do Lab05.")
    if not isinstance(dados.timestamp.dtype, pd.DatetimeTZDtype):
        raise ValueError("timestamp deve estar normalizado com fuso horário explícito.")
    for campo in ("latencia_analisavel", "sucesso_operacional", "tentativa_classificavel"):
        if not dados[campo].map(lambda valor: isinstance(valor, (bool, np.bool_))).all():
            raise ValueError(f"{campo} deve conter indicadores booleanos.")
    lat = pd.to_numeric(dados.loc[dados.latencia_analisavel, "latencia_ms"], errors="coerce")
    if not (np.isfinite(lat) & lat.ge(0)).all():
        raise ValueError("As latências marcadas como analisáveis devem ser finitas e não negativas.")
    if dados.endpoint.isna().any() or dados.endpoint.astype(str).str.strip().eq("").any():
        raise ValueError("Os endpoints devem ter nome preenchido.")
    if dados.timestamp.isna().any():
        raise ValueError("timestamp não pode estar ausente nos dados preparados.")


def _nomes(dados):
    return list(dict.fromkeys(list(dados.attrs.get("endpoints_esperados", []))
                              + dados.endpoint.drop_duplicates().tolist()))


def criar_cenarios(dados):
    """Cria sensibilidades sem modificar o dataframe de origem.

    Os limites de Tukey (Q1−1,5 IQR; Q3+1,5 IQR) são calculados uma vez nas
    latências de sucesso do recorte completo, por endpoint. São exigidos quatro
    valores para esse diagnóstico. No cenário sem extremos apenas a flag de
    latência analisável é alterada: todas as tentativas permanecem em H3 e nos
    denominadores de disponibilidade, evitando selecionar falhas pelo resultado.
    Terças UTC e Pacífico são filtros distintos e explicitamente identificados.
    """
    _validar_dados(dados)
    base = dados.copy(deep=True).reset_index(drop=True)
    base["outlier_tukey"] = False
    linhas = []
    for nome in _nomes(base):
        filtro = base.endpoint.eq(nome) & base.latencia_analisavel
        lat = base.loc[filtro, "latencia_ms"].astype(float)
        resumo = {"endpoint": nome, "n_latencias": len(lat), "q1_ms": None,
                  "q3_ms": None, "iqr_ms": None, "limite_inferior_ms": None,
                  "limite_superior_ms": None, "n_outliers": 0,
                  "timestamps_outliers_utc": "", "status": "amostra_insuficiente"}
        if len(lat) >= 4:
            # A escala positiva preserva o critério e evita overflow ao calcular
            # um limite de Tukey acima do maior número float representável.
            escala = float(lat.max()) or 1.0
            relativa = lat / escala
            q1, q3 = relativa.quantile([.25, .75])
            iqr = q3 - q1
            inferior, superior = q1 - 1.5*iqr, q3 + 1.5*iqr
            extremos = relativa.lt(inferior) | relativa.gt(superior)
            indices = relativa.index[extremos]
            base.loc[indices, "outlier_tukey"] = True
            with np.errstate(over="ignore"):
                limite_inferior, limite_superior = float(inferior*escala), float(superior*escala)
            resumo.update({"q1_ms": float(q1*escala), "q3_ms": float(q3*escala),
                           "iqr_ms": float(iqr*escala),
                           "limite_inferior_ms": limite_inferior if np.isfinite(limite_inferior) else None,
                           "limite_superior_ms": limite_superior if np.isfinite(limite_superior) else None,
                           "n_outliers": len(indices), "status": "ok",
                           "timestamps_outliers_utc": ";".join(
                               momento.isoformat().replace("+00:00", "Z")
                               for momento in base.loc[indices, "timestamp"])})
        linhas.append(resumo)
    sem = base.copy(deep=True)
    sem.loc[sem.outlier_tukey, "latencia_analisavel"] = False
    local = base.timestamp.dt.tz_convert("America/Los_Angeles")
    cenarios = {
        "completo": base,
        "sem_outliers": sem,
        "tercas_utc": base.loc[base.timestamp.dt.tz_convert("UTC").dt.day_of_week.eq(1)].copy(),
        "tercas_pacifico": base.loc[local.dt.day_of_week.eq(1)].copy(),
    }
    for frame in cenarios.values():
        frame.attrs.update(dados.attrs)
    return {"cenarios": cenarios, "outliers": pd.DataFrame(linhas)}


def _parametros(n_resamples, semente, confianca):
    for valor, nome, minimo in ((n_resamples, "n_resamples", 2), (semente, "semente", 0)):
        if (isinstance(valor, (bool, np.bool_)) or not isinstance(valor, Integral)
                or valor < minimo):
            raise ValueError(f"{nome} deve ser um inteiro maior ou igual a {minimo}.")
    if (isinstance(confianca, (bool, np.bool_)) or not isinstance(confianca, Real)
            or not np.isfinite(confianca) or not 0 < confianca < 1):
        raise ValueError("confianca deve estar entre zero e um.")


def executar_robustez(entrada=CSV_PADRAO, *, inicio=None, fim=CORTE,
                      n_resamples=10_000, semente=42, confianca=.95, config=None):
    """Executa os quatro cenários com a mesma família de testes por cenário.

    Intervalos por dias UTC são individuais, sem ajuste simultâneo. Não são
    inversões dos testes Mann–Whitney/Spearman/Fisher, cujos valores-p continuam
    exploratórios e dependem de uma referência IID. Cenários são sensibilidades
    declaradas, não oportunidades para escolher o menor valor-p.
    """
    _parametros(n_resamples, semente, confianca)
    dados, metadados = preparar_dados(entrada, inicio=inicio, fim=fim, config=config)
    nomes = metadados["endpoints_planejados"]
    preparacao = criar_cenarios(dados)
    hipoteses, intervalos = [], []
    for nome_cenario, frame in preparacao["cenarios"].items():
        testes = testar_hipoteses(frame, nomes)
        testes.insert(0, "cenario", nome_cenario)
        hipoteses.append(testes)
        for nome in nomes:
            grupo = frame.loc[frame.endpoint.eq(nome)].copy()
            fuso = "America/Los_Angeles" if nome_cenario == "tercas_pacifico" else "UTC"
            boot = intervalos_endpoint(grupo, n_resamples=n_resamples,
                                       semente=semente, confianca=confianca,
                                       fuso_blocos=fuso)
            boot.insert(0, "endpoint", nome)
            boot.insert(0, "cenario", nome_cenario)
            intervalos.append(boot)
    hipoteses = pd.concat(hipoteses, ignore_index=True)
    intervalos = pd.concat(intervalos, ignore_index=True)
    metadados.update({
        "metodo": "sensibilidade_sprint3_v1",
        "gerado_em_utc": datetime.now(timezone.utc).isoformat(),
        "status_inferencia": "exploratorio; independência entre dias não estabelecida",
        "cenarios": list(CENARIOS),
        "criterio_outliers": "Tukey 1,5 IQR sobre latências analisáveis do recorte completo por endpoint; n>=4",
        "tratamento_outliers": "Somente latencia_analisavel=False em sem_outliers; tentativas/H3 preservadas",
        "tercas_utc": "Dia de semana UTC igual a terça-feira",
        "tercas_pacifico": "Dia de semana em America/Los_Angeles igual a terça-feira; inclui a janela candidata que cruza meia-noite UTC",
        "bootstrap": {"blocos": "dias completos observados, reamostrados com reposição; UTC exceto terças do Pacífico, agrupadas por dia America/Los_Angeles",
                      "n_resamples": int(n_resamples), "semente": int(semente),
                      "confianca": float(confianca), "metodo": "percentil",
                      "limites": "Mínimo 3 blocos; proporção de réplicas válidas e inválidas explícita; IC individual sem ajuste simultâneo"},
        "multiplicidade": "Holm dentro da família primária H1-H3 e família secundária em cada cenário; não há seleção de cenário confirmatório",
        "versoes": {"python": platform.python_version(), **{
            pacote: version(pacote) for pacote in ("numpy", "pandas", "scipy")}},
        "sha256_codigo": {nome: sha256((RAIZ/"analise"/nome).read_bytes()).hexdigest()
                           for nome in ("robustez.py", "bootstrap_blocos.py", "analise.py", "estatistica.py", "piloto.py")},
    })
    return {"dados": preparacao["cenarios"]["completo"],
            "cenarios": preparacao["cenarios"], "hipoteses": hipoteses,
            "intervalos": intervalos, "outliers": preparacao["outliers"],
            "metadados": metadados}


def salvar_resultados(resultado, saida=SAIDA_PADRAO):
    """Salva artefatos sem reexecutar os cálculos nem modificar dados brutos."""
    saida = Path(saida)
    fonte = Path(resultado["metadados"]["entrada"]).resolve()
    dados_raiz = (RAIZ/"dados").resolve()
    if (saida.resolve() in (fonte.parent, dados_raiz)
            or dados_raiz in saida.resolve().parents):
        raise ValueError("Use uma pasta de resultados separada dos dados brutos.")
    saida.mkdir(parents=True, exist_ok=True)
    caminhos = {nome: saida/f"{nome}.csv"
                for nome in ("hipoteses", "intervalos", "outliers", "dados")}
    for nome, caminho in caminhos.items():
        resultado[nome].to_csv(caminho, index=False)
    metadados = dict(resultado["metadados"])
    metadados["sha256_artefatos"] = {p.name: sha256(p.read_bytes()).hexdigest()
                                    for p in caminhos.values()}
    caminhos["metadados"] = saida/"metadados.json"
    caminhos["metadados"].write_text(json.dumps(metadados, ensure_ascii=False,
                                               indent=2, allow_nan=False)+"\n", encoding="utf-8")
    return caminhos


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", type=Path, default=CSV_PADRAO)
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    parser.add_argument("--inicio", help="Início inclusivo ISO 8601 com fuso explícito.")
    parser.add_argument("--fim", default=CORTE, help="Fim exclusivo ISO 8601 com fuso explícito.")
    parser.add_argument("--n-resamples", type=int, default=10_000)
    parser.add_argument("--semente", type=int, default=42)
    parser.add_argument("--confianca", type=float, default=.95)
    parser.add_argument("--config", type=Path, default=CONFIG_PADRAO)
    args = parser.parse_args(argv)
    try:
        resultado = executar_robustez(args.entrada, inicio=args.inicio, fim=args.fim,
                                      n_resamples=args.n_resamples, semente=args.semente,
                                      confianca=args.confianca, config=args.config)
        caminhos = salvar_resultados(resultado, args.saida)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"Erro na robustez: {exc}\n")
    print(f"Robustez exploratória: {len(resultado['dados'])} medições, "
          f"{len(CENARIOS)} cenários, {args.n_resamples} reamostragens por intervalo.")
    print(f"Resultados: {caminhos['metadados'].resolve().parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
