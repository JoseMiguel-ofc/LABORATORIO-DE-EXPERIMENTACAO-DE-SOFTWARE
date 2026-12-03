"""Intervalos percentis por reamostragem de dias inteiros (Sprint 3 A).

Cada réplica sorteia D dias, com reposição, dos D dias observados de um único
endpoint. Todas as linhas do dia recebem a mesma multiplicidade: grupos de
horário, pares usuários/latência e lacunas são preservados. Pesos inteiros de
frequência evitam expandir milhares de cópias das linhas e são equivalentes a
essa expansão para as estatísticas calculadas aqui.

Este bootstrap de clusters não demonstra independência entre dias nem corrige
tendências, sazonalidade, mudança de instrumento ou cobertura seletiva. Os ICs
são pontuais e exploratórios, não inversões dos testes ajustados por Holm.

Referências dos componentes:
https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html
https://numpy.org/doc/stable/reference/generated/numpy.percentile.html
"""
from __future__ import annotations

from numbers import Integral, Real
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np
import pandas as pd

MEDIDAS = ("diferenca_medianas_ms", "delta_cliff", "rho_spearman")
MIN_BLOCOS = 3
FRACAO_MINIMA_VALIDA = 0.90
COLUNAS = ("medida", "estimativa", "ic_inf", "ic_sup", "n_blocos",
           "n_blocos_com_dados_medida", "n_observacoes_medida", "n_resamples", "n_resamples_executados",
           "n_resamples_validos", "n_resamples_invalidos", "confianca",
           "semente", "fuso_blocos", "metodo", "status", "motivo")


def _inteiro(valor, nome, minimo):
    if (isinstance(valor, (bool, np.bool_)) or not isinstance(valor, Integral)
            or valor < minimo):
        raise ValueError(f"{nome} deve ser inteiro maior ou igual a {minimo}.")
    return int(valor)


def _validar(dados, fuso_blocos):
    exigidas = {"timestamp", "endpoint", "latencia_ms", "usuarios_online",
                "latencia_analisavel", "periodo"}
    if not isinstance(dados, pd.DataFrame) or not exigidas.issubset(dados.columns):
        raise ValueError("São necessários dados preparados de um endpoint: " +
                         ", ".join(sorted(exigidas)))
    nomes = dados.endpoint.astype(str)
    if dados.endpoint.isna().any() or nomes.str.strip().eq("").any() or nomes.nunique() > 1:
        raise ValueError("O bootstrap recebe um único endpoint; não reúne serviços.")
    if not dados.periodo.isin(["pico", "fora_do_pico"]).all():
        raise ValueError("periodo deve ser pico ou fora_do_pico.")
    if not dados.latencia_analisavel.map(lambda v: isinstance(v, (bool, np.bool_))).all():
        raise ValueError("latencia_analisavel deve ser um indicador booleano sem ausências.")
    try:
        fuso = ZoneInfo(fuso_blocos)
    except (TypeError, ValueError, ZoneInfoNotFoundError) as exc:
        raise ValueError("fuso_blocos deve ser um identificador de fuso válido.") from exc
    timestamps = []
    for valor in dados.timestamp:
        try:
            momento = pd.Timestamp(valor)
        except (TypeError, ValueError) as exc:
            raise ValueError("timestamp deve conter instantes válidos com fuso explícito.") from exc
        if pd.isna(momento) or momento.tzinfo is None:
            raise ValueError("timestamp deve conter instantes válidos com fuso explícito.")
        timestamps.append(momento.tz_convert("UTC"))
    instantes = pd.Series(timestamps, dtype="datetime64[ns, UTC]", index=dados.index)
    dias = instantes.dt.tz_convert(fuso).dt.date
    lat = pd.to_numeric(dados.latencia_ms, errors="coerce").to_numpy(dtype=float)
    usuarios = pd.to_numeric(dados.usuarios_online, errors="coerce").to_numpy(dtype=float)
    analisar = dados.latencia_analisavel.to_numpy(dtype=bool)
    if (analisar & (~np.isfinite(lat) | (lat < 0))).any():
        raise ValueError("Uma latência marcada como analisável deve ser finita e não negativa.")
    if ((~np.isfinite(usuarios) & ~np.isnan(usuarios)) | (usuarios < 0)).any():
        raise ValueError("usuarios_online deve ser não negativo e finito, ou ausente.")
    codigos, unicos = pd.factorize(dias, sort=True)
    return codigos, len(unicos), lat, usuarios, analisar


def _medianas(valores, pesos):
    """Mediana de cada expansão por pesos inteiros, inclusive o ponto médio."""
    saida = np.full(len(pesos), np.nan)
    if not len(valores):
        return saida
    ordem = np.argsort(valores, kind="stable")
    x = valores[ordem]
    acumulados = pesos[:, ordem].cumsum(axis=1)
    totais = acumulados[:, -1]
    validos = totais >= 2
    inferior = np.argmax(acumulados > ((totais-1)//2)[:, None], axis=1)
    superior = np.argmax(acumulados > (totais//2)[:, None], axis=1)
    # Entradas são não negativas: a diferença evita overflow de (a+b)/2.
    m = x[inferior] + (x[superior] - x[inferior])/2
    saida[validos] = m[validos]
    return saida


def _ranks_frequencia(valores, pesos):
    """Postos médios com empates na amostra expandida por frequências."""
    _, inversos = np.unique(valores, return_inverse=True)
    ordem = np.argsort(inversos, kind="stable")
    cortes = np.r_[0, np.flatnonzero(np.diff(inversos[ordem])) + 1]
    frequencias = np.add.reduceat(pesos[:, ordem], cortes, axis=1)
    acumuladas = frequencias.cumsum(axis=1)
    postos = acumuladas - (frequencias-1)/2
    return postos[:, inversos]


def _estatisticas(lat, usuarios, analisar, pico, pesos):
    """Calcula as três medidas para várias expansões sem replicar as linhas."""
    p, f = analisar & pico, analisar & ~pico
    wp, wf = pesos[:, p], pesos[:, f]
    m_p, m_f = _medianas(lat[p], wp), _medianas(lat[f], wf)
    diferenca = m_p - m_f
    cliff = np.full(len(pesos), np.nan)
    if p.any() and f.any():
        # Comparações explícitas evitam subtrair números muito grandes.
        comparacoes = (lat[p, None] > lat[None, f]).astype(np.int8)
        comparacoes -= (lat[p, None] < lat[None, f]).astype(np.int8)
        n_p, n_f = wp.sum(axis=1), wf.sum(axis=1)
        validos = (n_p >= 2) & (n_f >= 2)
        numerador = np.sum((wp @ comparacoes) * wf, axis=1)
        denominador = n_p.astype(float)*n_f
        cliff[validos] = numerador[validos]/denominador[validos]
    pares = analisar & np.isfinite(usuarios)
    rho = np.full(len(pesos), np.nan)
    if pares.any():
        w = pesos[:, pares]
        n = w.sum(axis=1)
        rx = _ranks_frequencia(usuarios[pares], w)
        ry = _ranks_frequencia(lat[pares], w)
        centro = (n + 1)/2
        dx, dy = rx-centro[:, None], ry-centro[:, None]
        cov = np.sum(w*dx*dy, axis=1)
        vx, vy = np.sum(w*dx*dx, axis=1), np.sum(w*dy*dy, axis=1)
        validos = (n >= 3) & (vx > 0) & (vy > 0)
        rho[validos] = np.clip(cov[validos]/np.sqrt(vx[validos]*vy[validos]), -1, 1)
    return np.column_stack((diferenca, cliff, rho))


def intervalos_endpoint(dados_endpoint, n_resamples=10_000, semente=42,
                       confianca=.95, *, fuso_blocos="UTC"):
    """Retorna ICs percentis por dia inteiro de um endpoint.

    Diferença de medianas e Cliff usam pico menos fora. Spearman preserva os
    pares completos usuários/latência. Todas as medidas compartilham os dias
    sorteados. O conjunto de blocos contém todos os dias observados, mesmo
    quando um dia tem apenas falhas: o procedimento não inventa respostas.

    Exige três dias observados e três dias com dados da medida. Réplicas sem
    duas latências por grupo (ou três pares variáveis para Spearman) são
    contabilizadas como inválidas. Com menos de 90% válidas, o IC é omitido;
    caso contrário é explicitamente condicional às réplicas válidas. Um IC
    degenerado é identificado, sem alegar certeza populacional. Não são
    calculados valores-p a partir desses intervalos.

    ``fuso_blocos`` deve acompanhar o recorte: para terças do Pacífico, use
    America/Los_Angeles para que a mesma terça não vire dois blocos em UTC.
    O limiar de três dias é uma salvaguarda operacional, não valida por si só
    a cobertura nominal ou a independência entre os dias.
    """
    n_resamples = _inteiro(n_resamples, "n_resamples", 2)
    semente = _inteiro(semente, "semente", 0)
    if (isinstance(confianca, (bool, np.bool_)) or not isinstance(confianca, Real)
            or not np.isfinite(confianca) or not 0 < confianca < 1):
        raise ValueError("confianca deve estar entre zero e um.")
    confianca = float(confianca)
    codigos, n_blocos, lat, usuarios, analisar = _validar(dados_endpoint, fuso_blocos)
    pico = dados_endpoint.periodo.eq("pico").to_numpy(dtype=bool)
    ponto = _estatisticas(lat, usuarios, analisar, pico,
                          np.ones((1, len(dados_endpoint)), dtype=np.int64))[0]
    observacoes = [int(analisar.sum()), int(analisar.sum()),
                   int((analisar & np.isfinite(usuarios)).sum())]
    dias_com_dados = [len(np.unique(codigos[analisar])), len(np.unique(codigos[analisar])),
                      len(np.unique(codigos[analisar & np.isfinite(usuarios)]))]
    distribuicoes = np.full((n_resamples, len(MEDIDAS)), np.nan)
    pode_calcular = np.isfinite(ponto) & (np.array(dias_com_dados) >= MIN_BLOCOS)
    if n_blocos >= MIN_BLOCOS and pode_calcular.any():
        rng = np.random.default_rng(semente)
        lote = max(1, min(256, 500_000 // max(len(dados_endpoint), n_blocos, 1)))
        for inicio in range(0, n_resamples, lote):
            quantidade = min(lote, n_resamples-inicio)
            sorteados = rng.integers(0, n_blocos, size=(quantidade, n_blocos))
            contagens = np.zeros((quantidade, n_blocos), dtype=np.int64)
            np.add.at(contagens, (np.arange(quantidade)[:, None], sorteados), 1)
            estatisticas = _estatisticas(lat, usuarios, analisar, pico, contagens[:, codigos])
            estatisticas[:, ~pode_calcular] = np.nan
            distribuicoes[inicio:inicio+quantidade] = estatisticas
    linhas = []
    for i, medida in enumerate(MEDIDAS):
        valores = distribuicoes[:, i]
        validos = np.isfinite(valores)
        n_validos = int(validos.sum())
        executados = n_resamples if n_blocos >= MIN_BLOCOS and pode_calcular[i] else 0
        inferior = superior = None
        if not np.isfinite(ponto[i]):
            status, motivo = "estimativa_indefinida", "A medida não é estimável na amostra original."
        elif n_blocos < MIN_BLOCOS or dias_com_dados[i] < MIN_BLOCOS:
            status, motivo = "blocos_insuficientes", "São necessários ao menos três dias com dados da medida; três dias não garantem validade inferencial."
        elif n_validos/n_resamples < FRACAO_MINIMA_VALIDA:
            status, motivo = "replicas_validas_insuficientes", "Menos de 90% das réplicas permitem calcular a medida; IC omitido e réplicas inválidas contabilizadas."
        else:
            cauda = (1-confianca)/2
            inferior, superior = map(float, np.quantile(valores[validos], [cauda, 1-cauda], method="linear"))
            if inferior == superior:
                status, motivo = "intervalo_degenerado", "Distribuição bootstrap sem amplitude no intervalo; não representa certeza sobre a população."
            elif n_validos < n_resamples:
                status, motivo = "ok_condicional_replicas_validas", "IC percentil condicional às réplicas válidas; exclusões são informadas e não corrigem viés de seleção."
            else:
                status, motivo = "ok", "IC percentil pontual por dias inteiros; depende das premissas de reamostragem entre dias e da cobertura observada."
        linhas.append({"medida": medida,
                       "estimativa": float(ponto[i]) if np.isfinite(ponto[i]) else None,
                       "ic_inf": inferior, "ic_sup": superior, "n_blocos": n_blocos,
                       "n_blocos_com_dados_medida": dias_com_dados[i],
                       "n_observacoes_medida": observacoes[i], "n_resamples": n_resamples,
                       "n_resamples_executados": executados,
                       "n_resamples_validos": n_validos, "n_resamples_invalidos": executados-n_validos,
                       "confianca": confianca, "semente": semente, "fuso_blocos": fuso_blocos,
                       "metodo": "percentil_cluster_dia", "status": status, "motivo": motivo})
    saida = pd.DataFrame(linhas, columns=COLUNAS)
    saida.attrs["metodo"] = {
        "unidade_reamostragem": "dia de calendário inteiro com todas as suas linhas",
        "fuso_blocos": fuso_blocos, "min_blocos": MIN_BLOCOS,
        "fracao_minima_valida": FRACAO_MINIMA_VALIDA, "quantil": "linear",
        "mesmos_sorteios_medidas": True, "dados_preenchidos": False,
        "interpretacao": "ICs pontuais exploratórios; não ajustados por Holm e não inversões de testes.",
    }
    return saida
