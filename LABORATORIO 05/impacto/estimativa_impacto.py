"""Estimativa de impacto: cruza o efeito medido com os números públicos de uso.

    espera extra (h/dia) = Δ (ms) × N × R × S / 3.600.000

- Δ: latência mediana no pico menos fora do pico, por endpoint (só sucessos), com
  IC de 95% por bootstrap **por dia**: sorteia dias inteiros, preservando a
  dependência entre horas do mesmo dia (autocorrelação temporal).
- N: mediana de usuários online nas horas de pico, medida pelo coletor.
- R e S: suposições explícitas, com faixa baixo/central/alto (premissas.json).

Os dados passam por ``analise.analise.preparar_dados`` (Integrante A): uma
observação por endpoint e hora, mesmas definições de pico e de sucesso.

Uso (na pasta LABORATORIO 05):

    python -m impacto.estimativa_impacto [--fim 2026-12-03T00:00:00Z]

Grava impacto/resultados/impacto.csv, impacto.md e metadados.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

LAB05 = Path(__file__).resolve().parent.parent
if str(LAB05) not in sys.path:
    sys.path.insert(0, str(LAB05))

from analise.analise import preparar_dados  # noqa: E402
from analise.piloto import CSV_PADRAO  # noqa: E402

PREMISSAS = Path(__file__).resolve().parent / "premissas.json"
RESULTADOS = Path(__file__).resolve().parent / "resultados"
CENARIOS = ("baixo", "central", "alto")
MS_POR_HORA = 3_600_000
SEMENTE = 2026
N_BOOT = 5000


def carregar_premissas(caminho: Path = PREMISSAS) -> dict:
    with open(caminho, encoding="utf-8") as arquivo:
        return json.load(arquivo)


def delta_bootstrap_dias(lat: pd.DataFrame, n_boot: int = N_BOOT,
                         semente: int = SEMENTE) -> tuple[float, float, float, int]:
    """Δ = mediana(pico) − mediana(fora) e IC 95% por bootstrap de dias inteiros.

    ``lat`` tem colunas ``dia``, ``periodo`` e ``latencia_ms``. Reamostras sem um
    dos grupos são descartadas; devolve também quantas foram válidas.
    """
    pico = lat.loc[lat["periodo"] == "pico", "latencia_ms"].to_numpy()
    fora = lat.loc[lat["periodo"] == "fora_do_pico", "latencia_ms"].to_numpy()
    delta = float(np.median(pico) - np.median(fora))
    por_dia = [(g.loc[g["periodo"] == "pico", "latencia_ms"].to_numpy(),
                g.loc[g["periodo"] == "fora_do_pico", "latencia_ms"].to_numpy())
               for _, g in lat.groupby("dia")]
    rng = np.random.default_rng(semente)
    boot = []
    for _ in range(n_boot):
        escolhidos = rng.integers(0, len(por_dia), len(por_dia))
        p = np.concatenate([por_dia[i][0] for i in escolhidos])
        f = np.concatenate([por_dia[i][1] for i in escolhidos])
        if len(p) and len(f):
            boot.append(np.median(p) - np.median(f))
    if len(boot) < n_boot * 0.9:
        return delta, np.nan, np.nan, len(boot)
    baixo, alto = np.percentile(boot, [2.5, 97.5])
    return delta, float(baixo), float(alto), len(boot)


def horas_espera(delta_ms: float, usuarios: float, requisicoes: float, sessoes: float) -> float:
    """Horas de espera extra somadas por dia; zero quando o pico não é mais lento."""
    if not np.isfinite(delta_ms):
        return np.nan
    return max(delta_ms, 0.0) * usuarios * requisicoes * sessoes / MS_POR_HORA


def usuarios_no_pico(dados: pd.DataFrame) -> float:
    """Mediana de usuários online no pico, com uma observação por hora."""
    horas = dados.loc[dados["periodo"] == "pico"].drop_duplicates("horario_utc")
    return float(horas["usuarios_online"].median())


def estimar(dados: pd.DataFrame, premissas: dict, n_boot: int = N_BOOT) -> tuple[pd.DataFrame, float]:
    usuarios = usuarios_no_pico(dados)
    if not np.isfinite(usuarios):
        raise ValueError("Sem usuarios_online nas horas de pico: não dá para estimar N.")
    req, ses = premissas["requisicoes_por_sessao"], premissas["sessoes_por_usuario_no_pico"]
    lat = dados.loc[dados["latencia_analisavel"]].assign(
        dia=lambda d: d["timestamp"].dt.floor("D"))
    linhas = []
    for endpoint in dados.attrs.get("endpoints_esperados", sorted(lat["endpoint"].unique())):
        grupo = lat.loc[lat["endpoint"] == endpoint]
        n_pico = int((grupo["periodo"] == "pico").sum())
        n_fora = int((grupo["periodo"] == "fora_do_pico").sum())
        if min(n_pico, n_fora) < 2:
            continue
        delta, ic_baixo, ic_alto, validas = delta_bootstrap_dias(grupo, n_boot=n_boot)
        linha = {"endpoint": endpoint, "n_pico": n_pico, "n_fora": n_fora,
                 "dias": int(grupo["dia"].nunique()),
                 "mediana_pico_ms": float(grupo.loc[grupo["periodo"] == "pico", "latencia_ms"].median()),
                 "mediana_fora_ms": float(grupo.loc[grupo["periodo"] == "fora_do_pico", "latencia_ms"].median()),
                 "delta_ms": delta, "ic95_baixo_ms": ic_baixo, "ic95_alto_ms": ic_alto,
                 "reamostras_validas": validas,
                 "ic_inclui_zero": bool(ic_baixo <= 0 <= ic_alto) if np.isfinite(ic_baixo) else None,
                 "segundos_por_usuario_central": max(delta, 0) * req["central"] * ses["central"] / 1000}
        for cenario in CENARIOS:
            linha[f"horas_dia_{cenario}"] = horas_espera(delta, usuarios, req[cenario], ses[cenario])
        # Faixa mais larga: extremos do IC combinados com as premissas extremas.
        linha["horas_dia_min"] = horas_espera(ic_baixo, usuarios, req["baixo"], ses["baixo"])
        linha["horas_dia_max"] = horas_espera(ic_alto, usuarios, req["alto"], ses["alto"])
        linhas.append(linha)
    return pd.DataFrame(linhas), usuarios


def _fmt(valor, casas=0):
    if valor is None or (isinstance(valor, float) and not np.isfinite(valor)):
        return "n/d"
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def texto_markdown(tabela: pd.DataFrame, usuarios: float, premissas: dict, resumo: dict) -> str:
    req, ses = premissas["requisicoes_por_sessao"], premissas["sessoes_por_usuario_no_pico"]
    ref = premissas["usuarios_no_pico"]["referencia_publica"]
    partes = [
        "# Estimativa de impacto", "",
        "Gerado por `python -m impacto.estimativa_impacto`. Não editar à mão.", "",
        f"- Dados: {resumo['inicio_observado_utc']} a {resumo['fim_observado_utc']}; "
        f"SHA256 do CSV `{resumo['sha256_csv'][:16]}…`",
        "- Fórmula: espera extra (h/dia) = Δ (ms) × N × R × S / 3.600.000", "",
        "## Premissas", "",
        "| Símbolo | Valor | Origem | Fonte |", "|---|---|---|---|",
        f"| N | {_fmt(usuarios)} usuários (mediana no pico) | medido | "
        f"{premissas['usuarios_no_pico']['fonte']}. Referência: pico de {_fmt(ref['valor'])} "
        f"em {ref['fonte']} (acesso {ref['acesso']}) |",
        f"| R | {req['baixo']} / {req['central']} / {req['alto']} | suposição | {req['fonte']} |",
        f"| S | {ses['baixo']} / {ses['central']} / {ses['alto']} | suposição | {ses['fonte']} |",
        "", "## Resultado por endpoint", "",
        "| Endpoint | n pico / fora | Δ mediano (ms) | IC 95% por dia (ms) | s por usuário (central) "
        "| h/dia (central) | faixa h/dia |", "|---|---|---|---|---|---|---|"]
    for _, l in tabela.iterrows():
        partes.append(
            f"| {l['endpoint']} | {l['n_pico']} / {l['n_fora']} | {_fmt(l['delta_ms'], 1)} | "
            f"[{_fmt(l['ic95_baixo_ms'], 1)}; {_fmt(l['ic95_alto_ms'], 1)}] | "
            f"{_fmt(l['segundos_por_usuario_central'], 1)} | {_fmt(l['horas_dia_central'])} | "
            f"{_fmt(l['horas_dia_min'])} a {_fmt(l['horas_dia_max'])} |")
    partes += [
        "", "Leitura: quando o IC do Δ inclui zero, a faixa começa em 0 h/dia e não dá para "
        "afirmar que o pico causa espera extra naquele endpoint. Δ negativo conta como 0. "
        "O IC por dia é mais largo que um bootstrap de horas soltas, porque horas do mesmo "
        "dia não são independentes."]
    return "\n".join(partes) + "\n"


def gerar(entrada: Path = CSV_PADRAO, saida: Path = RESULTADOS, fim: str | None = None,
          n_boot: int = N_BOOT) -> tuple[pd.DataFrame, str]:
    dados, resumo = preparar_dados(entrada, fim=fim)
    premissas = carregar_premissas()
    tabela, usuarios = estimar(dados, premissas, n_boot=n_boot)
    texto = texto_markdown(tabela, usuarios, premissas, resumo)
    saida.mkdir(parents=True, exist_ok=True)
    tabela.round(3).to_csv(saida / "impacto.csv", index=False, lineterminator="\n")
    (saida / "impacto.md").write_text(texto, encoding="utf-8")
    metadados = {"gerado_em_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                 "entrada": resumo["entrada"], "sha256_csv": resumo["sha256_csv"],
                 "inicio_observado_utc": resumo["inicio_observado_utc"],
                 "fim_observado_utc": resumo["fim_observado_utc"],
                 "fim_filtro_exclusivo_utc": resumo["fim_filtro_exclusivo_utc"],
                 "usuarios_no_pico_mediana": usuarios, "n_boot": n_boot, "semente": SEMENTE,
                 "bootstrap": "por dia UTC (reamostra dias inteiros)", "premissas": premissas}
    (saida / "metadados.json").write_text(json.dumps(metadados, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    return tabela, texto


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Estimativa de impacto da latência no pico.")
    parser.add_argument("--csv", type=Path, default=CSV_PADRAO)
    parser.add_argument("--fim", default=None, help="fim exclusivo, ISO com fuso (ex.: 2026-12-03T00:00:00Z)")
    parser.add_argument("--saida", type=Path, default=RESULTADOS)
    parser.add_argument("--n-boot", type=int, default=N_BOOT)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    _, texto = gerar(args.csv, args.saida, args.fim, args.n_boot)
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
