"""Sprint 3 A: gera tabelas, figuras e rascunho do documento a partir do CSV.

Uso: python -m analise.gerar_tabelas
Padrão: corte exclusivo em 03/12/2026 UTC, ICs de 95%, 10.000 reamostragens.
Não depende dos resultados salvos das sprints anteriores e não altera o bruto.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import subprocess
from urllib.parse import quote

import numpy as np
import pandas as pd

from analise.analise import PRIMARIO, diagnostico_temporal, tabelas_descritivas
from analise.graficos_s2 import gerar_graficos
from analise.piloto import CONFIG_PADRAO, CSV_PADRAO
from analise.robustez import CORTE, executar_robustez, salvar_resultados

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "resultados" / "sprint3"
DOCUMENTO = RAIZ / "docs" / "relatorio_rascunho.md"
TAG = "dados-v1.0"
CENARIOS = {"completo": "Completo", "sem_outliers": "Sem extremos de Tukey",
            "tercas_utc": "Terças UTC", "tercas_pacifico": "Terças do Pacífico"}
MEDIDAS = {"diferenca_medianas_ms": "Diferença de medianas (ms)",
           "delta_cliff": "Delta de Cliff", "rho_spearman": "Rho de Spearman"}


def _fmt(valor, casas=4):
    if isinstance(valor, (list, tuple, dict)):
        return json.dumps(valor, ensure_ascii=False)
    if valor is None or pd.isna(valor):
        return "não estimável"
    if isinstance(valor, (bool, np.bool_)):
        return "sim" if valor else "não"
    if isinstance(valor, (float, np.floating)):
        return f"{float(valor):.{casas}g}"
    return str(valor)


def tabela_md(tabela):
    """Representação legível sem depender do pacote tabulate."""
    def celula(valor):
        return _fmt(valor).replace("|", "/").replace("\n", " ")
    return "\n".join([
        "| " + " | ".join(map(str, tabela.columns)) + " |",
        "| " + " | ".join("---" for _ in tabela.columns) + " |",
        *("| " + " | ".join(celula(v) for v in linha) + " |"
          for linha in tabela.itertuples(index=False, name=None))]) + "\n"


def _link(origem, destino):
    return quote(_relativo(origem, destino), safe="/._-#")


def _relativo(origem, destino):
    return Path(os.path.relpath(Path(destino).resolve(), Path(origem).resolve().parent)).as_posix()


def verificar_tag(digest):
    """Verifica a tag local; não presume congelamento quando ela não existe."""
    registro = {"tag": TAG, "tag_local_disponivel": False,
                "commit_tag": None, "sha256_csv_tag": None,
                "csv_fonte_corresponde_tag": False}
    try:
        commit = subprocess.run(["git", "rev-parse", f"{TAG}^{{commit}}"],
                                cwd=RAIZ, capture_output=True, check=True).stdout.decode().strip()
        fonte = subprocess.run(["git", "show", f"{TAG}:LABORATORIO 05/dados/brutos/coleta.csv"],
                               cwd=RAIZ, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return registro
    hash_tag = sha256(fonte).hexdigest()
    registro.update({"tag_local_disponivel": True, "commit_tag": commit,
                     "sha256_csv_tag": hash_tag,
                     "csv_fonte_corresponde_tag": hash_tag == digest})
    return registro


def montar_tabelas(resultado):
    dados, nomes = resultado["dados"], resultado["metadados"]["endpoints_planejados"]
    tabelas = tabelas_descritivas(dados, nomes)
    tabelas["diagnostico_temporal"] = diagnostico_temporal(dados, nomes)
    h = resultado["hipoteses"]
    completos = h.loc[h.cenario.eq("completo")].copy()
    tabelas["hipoteses_completo"] = completos
    tabelas["intervalos_completo"] = resultado["intervalos"].loc[
        resultado["intervalos"].cenario.eq("completo")].copy()
    sens = h[["cenario", "endpoint", "hipotese", "n1", "n2", "efeito",
              "p_valor", "p_holm", "status", "rejeita_h0_iid_holm"]].copy()
    referencia = completos[["endpoint", "hipotese", "rejeita_h0_iid_holm"]].rename(
        columns={"rejeita_h0_iid_holm": "decisao_iid_referencia"})
    sens = sens.merge(referencia, on=["endpoint", "hipotese"], how="left", validate="many_to_one")
    sens["muda_decisao_iid"] = [
        None if pd.isna(a) or pd.isna(b) else bool(a != b)
        for a, b in zip(sens.rejeita_h0_iid_holm, sens.decisao_iid_referencia)]
    tabelas["sensibilidade_hipoteses"] = sens
    return tabelas


def _tabela_intervalos(intervalos):
    t = intervalos[["endpoint", "medida", "estimativa", "ic_inf", "ic_sup",
                    "n_blocos", "status"]].copy()
    t["medida"] = t.medida.map(MEDIDAS)
    return t.rename(columns={"endpoint": "Serviço", "medida": "Medida", "estimativa": "Estimativa",
                             "ic_inf": "IC 95% inferior", "ic_sup": "IC 95% superior",
                             "n_blocos": "Dias", "status": "Situação"})


def _figura_intervalos(intervalos, caminho):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    nomes = intervalos.endpoint.drop_duplicates().tolist()
    curtos = {"GetServerInfo": "GetServerInfo", "GetNumberOfCurrentPlayers_730": "Jogadores CS2",
              "GetNumberOfCurrentPlayers_570": "Jogadores Dota 2",
              "GetNumberOfCurrentPlayers_578080": "Jogadores PUBG",
              "PaginaLoja": "Página da loja", "appdetails": "appdetails"}
    fig, eixos = plt.subplots(1, 3, figsize=(16, max(4.8, len(nomes)*.55+1.5)), sharey=True)
    for eixo, (medida, rotulo) in zip(eixos, MEDIDAS.items()):
        eixo.axvline(0, linestyle="--", color="#6b7280", linewidth=1)
        for y, nome in enumerate(nomes):
            linha = intervalos.loc[intervalos.endpoint.eq(nome) & intervalos.medida.eq(medida)]
            if linha.empty:
                continue
            r = linha.iloc[0]
            if pd.notna(r.ic_inf) and pd.notna(r.ic_sup):
                eixo.hlines(y, r.ic_inf, r.ic_sup, color="#2563eb", linewidth=2)
            if pd.notna(r.estimativa):
                eixo.scatter(r.estimativa, y, color="#d97706", s=25, zorder=3)
            if pd.isna(r.ic_inf):
                eixo.text(.03, y, "IC não estimável", transform=eixo.get_yaxis_transform(), fontsize=8)
        eixo.set_xlabel(rotulo)
        eixo.set_yticks(range(len(nomes)), [curtos.get(n, n) for n in nomes])
        eixo.grid(axis="x", alpha=.2)
    eixos[0].invert_yaxis()
    fig.suptitle("Steam · efeitos e ICs percentis de 95% por dias inteiros\n"
                 "Cenário completo · intervalos pontuais exploratórios · sem interpretação causal", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, .87), w_pad=2)
    fig.savefig(caminho, dpi=150, facecolor="white")
    plt.close(fig)


def _trecho_documento(nome, documento):
    conteudo = (RAIZ/"docs"/nome).read_text(encoding="utf-8")
    # O documento gerado já tem título, autoria e data próprios.
    linhas = conteudo.splitlines()
    while linhas and not linhas[0].strip():
        linhas.pop(0)
    if linhas and linhas[0].startswith("# "):
        linhas.pop(0)
    linhas = [linha for linha in linhas if not linha.startswith("**Sprint 3 ·")]
    texto = "\n".join(linhas).strip()
    texto = re.sub(r"^(#{1,5}) ", r"\1# ", texto, flags=re.MULTILINE)
    def rebater(match):
        destino = match.group(2)
        if "://" in destino or destino.startswith("#"):
            return match.group(0)
        caminho, separador, ancora = destino.partition("#")
        alvo = (RAIZ/"docs"/caminho).resolve()
        if alvo == DOCUMENTO.resolve():
            alvo = Path(documento)
        convertido = _link(documento, alvo) + ("#"+ancora if separador else "")
        return match.group(1)+convertido+match.group(3)
    return re.sub(r"(!?\[[^\]]*\]\()([^)]+)(\))", rebater, texto)


def _rascunho(resultado, tabelas, caminhos, documento, proveniencia):
    meta, dados = resultado["metadados"], resultado["dados"]
    hip = tabelas["hipoteses_completo"]
    primario = hip.loc[hip.endpoint.eq(PRIMARIO)].set_index("hipotese")
    ic = tabelas["intervalos_completo"]
    ic_prim = ic.loc[ic.endpoint.eq(PRIMARIO)].set_index("medida")
    n = dados.loc[dados.endpoint.eq(PRIMARIO)]
    n_servicos = len(meta["endpoints_planejados"])
    n_secundarios = max(0, n_servicos-1)
    n_lat = int(n.latencia_analisavel.sum())
    n_dias = n.timestamp.dt.floor("D").nunique()
    n_manut = int((n.janela_manutencao & n.tentativa_classificavel).sum())
    tercas_utc = n.loc[n.timestamp.dt.day_of_week.eq(1), "timestamp"].dt.date.nunique()
    pacifico = n.timestamp.dt.tz_convert("America/Los_Angeles")
    tercas_la = pacifico.loc[pacifico.dt.day_of_week.eq(1)].dt.date.nunique()
    n_falhas = int((dados.tentativa_classificavel & ~dados.sucesso_operacional).sum())
    limite_fim = meta.get("fim_filtro_exclusivo_utc") or "sem limite superior informado"
    congelamento = (f"O CSV corresponde à tag local `{TAG}`, commit `{proveniencia['commit_tag']}`."
                    if proveniencia["csv_fonte_corresponde_tag"] else
                    "A correspondência do CSV com a tag de congelamento não foi verificada nesta execução; o recorte continua explicitamente identificado.")
    amostra = tabelas["descritiva_endpoint"][["endpoint", "medicoes", "sucessos", "falhas",
                    "n_latencias", "mediana_ms", "iqr_ms", "p95_ms"]].rename(columns={
        "endpoint": "Serviço", "medicoes": "Tentativas", "sucessos": "Sucessos", "falhas": "Falhas",
        "n_latencias": "Latências", "mediana_ms": "Mediana (ms)", "iqr_ms": "IQR (ms)", "p95_ms": "p95 (ms)"})
    testes = hip[["endpoint", "hipotese", "n1", "n2", "efeito", "p_valor", "p_holm", "status"]].rename(columns={
        "endpoint": "Serviço", "hipotese": "Hipótese", "n1": "n1", "n2": "n2", "efeito": "Efeito",
        "p_valor": "p IID bruto", "p_holm": "p IID Holm", "status": "Situação"})
    sens = tabelas["sensibilidade_hipoteses"]
    sensprim = sens.loc[sens.endpoint.eq(PRIMARIO), ["cenario", "hipotese", "n1", "n2", "efeito", "p_holm", "status"]].copy()
    sensprim["cenario"] = sensprim.cenario.map(CENARIOS)
    sensprim = sensprim.rename(columns={"cenario": "Cenário", "hipotese": "Hipótese", "efeito": "Efeito", "p_holm": "p IID Holm", "status": "Situação"})
    diag = tabelas["diagnostico_temporal"]
    q = diag.loc[diag.endpoint.eq(PRIMARIO)].iloc[0]
    def link(rotulo, nome):
        return f"[{rotulo}]({_link(documento, caminhos[nome])})"
    h1, h2, h3 = (primario.loc[h] for h in ("H1", "H2", "H3"))
    r_dif, r_cliff, r_rho = (ic_prim.loc[m] for m in MEDIDAS)
    sem = resultado["hipoteses"].loc[resultado["hipoteses"].endpoint.eq(PRIMARIO)
                                     & resultado["hipoteses"].cenario.eq("sem_outliers")].set_index("hipotese")
    terca = resultado["hipoteses"].loc[resultado["hipoteses"].endpoint.eq(PRIMARIO)
                                       & resultado["hipoteses"].cenario.eq("tercas_pacifico")].set_index("hipotese")
    ic_sem_rho = resultado["intervalos"].loc[resultado["intervalos"].endpoint.eq(PRIMARIO)
        & resultado["intervalos"].cenario.eq("sem_outliers")
        & resultado["intervalos"].medida.eq("rho_spearman")].iloc[0]
    n_extremos = int(resultado["outliers"].loc[resultado["outliers"].endpoint.eq(PRIMARIO), "n_outliers"].iloc[0])
    texto = [
        "# Lab05 — Latência e disponibilidade dos serviços públicos da Steam", "",
        "**Rascunho do documento final · Sprint 3 · Pessoa A — Método e Análise · 03/12/2026**", "",
        "Documento gerado por `analise/gerar_tabelas.py`. A revisão final da dupla deve conferir identificação dos autores, formato exigido pelo professor e coerência com a apresentação. As análises permanecem observacionais e exploratórias.", "",
        "## Resumo", "",
        f"Foram analisadas {len(dados)} tentativas dos {n_servicos} serviços, após a seleção horária, no período de {meta['inicio_observado_utc'] or 'sem dados'} a {meta['fim_observado_utc'] or 'sem dados'}. O endpoint primário apresentou {len(n)} tentativas e {n_lat} latências válidas em {n_dias} dias UTC. Comparam-se horários candidatos de pico, associação com usuários online e falhas na janela candidata de manutenção. São reportados efeitos, testes de referência IID, ajuste de Holm e ICs por reamostragem de dias inteiros. Lacunas, mudança de agendamento, poucos dias e ausência de eventos limitam a inferência.", "",
        "## 1. Problema, objetivo e critérios de escolha", "",
        "**Pergunta:** a latência e a disponibilidade observadas dos serviços públicos da Steam variam com o período do dia, o número de usuários online e a janela candidata de manutenção semanal? A escolha considera relevância/volume de uso, observabilidade pública e viabilidade ética da coleta. As evidências, fontes e datas de acesso estão na " +
        f"[proposta da Sprint 1]({_link(documento, RAIZ/'docs'/'proposta.md')}).", "",
        "**GQM:** analisar os serviços públicos da Steam, com o propósito de caracterizar seu comportamento, com respeito à latência e à disponibilidade, do ponto de vista de um usuário externo, no contexto de medição horária em ambiente real. Q1 compara períodos; Q2 relaciona uso e latência; Q3 examina falhas na janela candidata. Latência e contagens têm escala de razão; status e grupos são nominais; disponibilidade é uma proporção derivada. Não se calcula média dos códigos HTTP.", "",
        "## 2. Desenho, dados e reprodução", "",
        congelamento + f" O corte superior é exclusivo: **{limite_fim}**. Hash da fonte: `{meta['sha256_csv']}`.", "",
        "A preparação reaproveita o protocolo anterior: somente endpoints configurados, timestamp real UTC, primeira tentativa de cada endpoint/hora de calendário e exclusão da consulta auxiliar ValveStats. A seleção não prefere sucesso a falha. Valores ausentes não viram zero; timeout é falha e não uma latência de resposta bem-sucedida. `usuarios_online` e a soma `jogadores_top` são variáveis diferentes; H2 usa a primeira.", "",
        f"Foram excluídas {meta['consultas_auxiliares_excluidas']} consultas auxiliares e {meta['repeticoes_endpoint_hora_excluidas']} repetições por endpoint/hora. No endpoint primário, {int(q.horas_com_medicao)} de {int(q.horas_calendario_entre_primeira_e_ultima)} horas entre a primeira e a última medição têm dados ({_fmt(q.cobertura_calendario_observado_pct)}%). Esse denominador de calendário observado é explícito e pode diferir do relatório do agendador, que usa o minuto 17 e o corte solicitado.", "",
        "Pico candidato: 14h ≤ hora UTC < 22h. Manutenção candidata: terça 15h ≤ hora < 18h em America/Los_Angeles, respeitando horário de verão; a janela não certifica uma manutenção ocorrida. A mudança de agendamento em 26/11 e as lacunas fazem parte das limitações. Não houve controle do tráfego da Steam ou da rede do runner.", "",
        "## 3. Hipóteses e método estatístico", "",
        "H1 prevê latências relativamente maiores no pico: Mann–Whitney unilateral `greater`, delta de Cliff, diferença e razão descritivas de medianas. O teste de postos não é um teste geral de medianas. H2 prevê associação monotônica positiva entre usuários e latência: Spearman unilateral. H3 prevê mais falhas na janela: Fisher unilateral com razão de chances, preservando zeros. Não rejeição não demonstra igualdade, e correlação não indica causalidade.", "",
        f"Shapiro–Wilk descreve normalidade por serviço e estrato, sem selecionar testes pelo resultado. Os valores-p de H1–H3 continuam sendo referências IID exploratórias, inclusive após Holm. A família primária contém três testes; os outros {n_secundarios} serviços formam uma família secundária de {3*n_secundarios}. Hipóteses não estimáveis preservam sua posição no ajuste. Não se somam endpoints como réplicas.", "",
        f"Os ICs percentis de 95% usam **{meta['bootstrap']['n_resamples']} reamostragens**, semente {meta['bootstrap']['semente']}, preservando dias completos e os pares usuários/latência. Dias UTC são as unidades usuais; o recorte de terças do Pacífico usa dias locais para não partir uma terça em dois blocos UTC. São exigidos pelo menos três dias contribuintes e 90% de réplicas válidas, com contagens de inválidas. Esses limiares são salvaguardas, não uma demonstração de validade com poucos blocos. ICs são pontuais, sem ajuste simultâneo, e não invertem os testes de Holm.", "",
        "Quatro sensibilidades são reportadas integralmente: completo, latência sem extremos de Tukey por serviço, terças UTC e terças do Pacífico. O cenário sem extremos remove apenas sua contribuição para latência; tentativas e H3 permanecem intactas. A análise não escolhe o cenário mais favorável como conclusão.", "",
        "## 4. Resultados", "",
        "**Tabela 1 — Amostra e latências observadas por serviço.**", "", tabela_md(amostra),
        "**Tabela 2 — Hipóteses por serviço, efeitos e valores-p exploratórios.** H1: Cliff; H2: Spearman; H3: OR. n1/n2 significam pico/fora em H1, pares em H2 e janela/fora em H3.", "", tabela_md(testes),
        "**Tabela 3 — ICs por dias completos no cenário completo.**", "", tabela_md(_tabela_intervalos(ic)),
        f"No endpoint primário, a diferença de medianas pico menos fora foi {_fmt(h1.get('diferenca_mediana_ms'))} ms, delta de Cliff {_fmt(h1.efeito)} e p IID de Holm {_fmt(h1.p_holm)}. O IC da diferença foi [{_fmt(r_dif.ic_inf)}, {_fmt(r_dif.ic_sup)}] ms; o IC de Cliff foi [{_fmt(r_cliff.ic_inf)}, {_fmt(r_cliff.ic_sup)}]. Esses números descrevem o recorte e as premissas de reamostragem, sem atribuir efeito causal ao uso da plataforma.", "",
        f"H2 apresentou rho {_fmt(h2.efeito)}, p IID de Holm {_fmt(h2.p_holm)} e IC por dias [{_fmt(r_rho.ic_inf)}, {_fmt(r_rho.ic_sup)}]. O valor-p convencional é limitado pela amostra e pela dependência temporal. O IC e o teste têm referências diferentes; uma divergência entre eles não é resolvida escolhendo o resultado mais favorável.", "",
        f"H3 contou com {n_manut} tentativas do endpoint primário na janela e {int(h3.n2)} fora; foram observadas {n_falhas} falhas nos serviços. O status é **{h3.status}**, p IID de Fisher {_fmt(h3.p_valor)} e OR {_fmt(h3.efeito)}. Sem falhas ou com poucas janelas, p=1 não demonstra ausência de efeito nem disponibilidade contínua. Não se produz IC artificial de OR a partir de uma tabela sem eventos.", "",
        "**Figura 1 — Latência por hora UTC, mediana e IQR.**", "",
        f"![Latência por hora]({_link(documento, caminhos['latencia_hora'])})", "",
        "**Figura 2 — Distribuições no pico e fora do pico.**", "",
        f"![Boxplots por período]({_link(documento, caminhos['boxplot_periodo'])})", "",
        "**Figura 3 — Latência e usuários online.**", "",
        f"![Dispersão por serviço]({_link(documento, caminhos['dispersao_usuarios'])})", "",
        "**Figura 4 — Estimativas e intervalos de efeito por dias.**", "",
        f"![ICs por dias]({_link(documento, caminhos['ic_efeitos'])})", "",
        "## 5. Sensibilidade e robustez", "",
        "**Tabela 4 — Todos os cenários do endpoint primário.** Os demais serviços estão nas tabelas completas exportadas.", "", tabela_md(sensprim),
        f"O quadro de outliers informa limites e horários de cada exclusão de latência. A comparação de decisões IID entre cenários é apenas diagnóstico e não valida o modelo. Recortes de terça com menos de três terças contribuintes mantêm a estimativa descritiva, quando possível, e omitem o IC. Foram observadas {tercas_utc} terças em UTC e {tercas_la} terças no Pacífico; esse número reduzido não sustenta generalização de um padrão semanal de manutenção.", "",
        f"**Sensibilidade do endpoint primário:** a exclusão de {n_extremos} extremo(s) levou o p IID de Holm de H2 de {_fmt(h2.p_holm)} para {_fmt(sem.loc['H2', 'p_holm'])}, enquanto seu IC por dias no cenário sem extremos foi [{_fmt(ic_sem_rho.ic_inf)}, {_fmt(ic_sem_rho.ic_sup)}]. No recorte do Pacífico, Cliff foi {_fmt(terca.loc['H1', 'efeito'])} e Spearman {_fmt(terca.loc['H2', 'efeito'])}. Essas mudanças de magnitude, sinal ou decisão não devem ser ocultadas escolhendo apenas a versão mais favorável; os recortes pequenos continuam limitados.", "",
        "## 6. Classificação revisada nas sete categorias", "",
        _trecho_documento("categorias_revisadas.md", documento), "",
        "## 7. Conceitos da disciplina", "",
        _trecho_documento("conceitos_disciplina.md", documento), "",
        "## 8. Ameaças à validade e limitações", "",
        "**Conclusão:** poucos dias/blocos, lacunas, autocorrelação, caudas/extremos e famílias de testes. O bootstrap por dias preserva dependência intradia, mas depende de premissas entre dias e não elimina tendência, sazonalidade ou a mudança de instrumento. **Construto:** latência HTTP externa não mede latência dentro das partidas; disponibilidade entre tentativas não mede uptime; a janela candidata não comprova manutenção real. **Interna:** rede, runner, horários e eventos externos podem confundir associações. **Externa:** os resultados se restringem à origem, serviços e período medidos; não representam todos os jogadores ou regiões.", "",
        "O registro manual do Downdetector contém uma consulta retrospectiva e um relato sem horário/contagem de relatos. Uma página atual e comentários disponíveis não verificam ausência de incidentes em todas as duas semanas. É uma fonte de contexto e viés de relato, sem cobertura equivalente à medição e sem substituir os testes. Ausência de registro não é ausência de incidente. Falhas simultâneas de serviços, se ocorrerem, exigem investigação; não são automaticamente atribuídas ao runner nem excluídas pelo resultado.", "",
        "Os testes rejeitam ou não hipóteses sob referências estatísticas, não explicam causas. A análise de poder da Sprint 1 foi prospectiva e sintética; o recorte com lacunas não herda sua garantia de detecção. A origem externa, a mudança de agendamento, o período curto e dias parcialmente observados precisam acompanhar qualquer comparação com o impacto estimado pela Pessoa B.", "",
        "## 9. Conclusões e continuidade", "",
        f"A resposta sustentada é observacional: no recorte, a diferença de medianas no endpoint primário foi {_fmt(h1.get('diferenca_mediana_ms'))} ms e o delta de Cliff foi {_fmt(h1.efeito)}. A associação usuários/latência foi {_fmt(h2.efeito)} por Spearman. As sensibilidades e os ICs acima delimitam a estabilidade dessas estimativas; os valores-p IID não se tornam confirmatórios pela aplicação de bootstrap ou de Holm. H3 permanece limitada pela ausência de eventos e pelo pequeno número de janelas, não permitindo concluir equivalência ou disponibilidade global perfeita.", "",
        "A coleta e o Kanban reaproveitam o Lab01; disponibilidade e recuperação remetem ao Lab03; simulação de poder, testes e dashboard reaproveitam o Lab04. O impacto e a apresentação ficam com a Pessoa B e devem ser revisados com este mesmo recorte, sem tratar suposições de sessões/requisições como contagens observadas ou declarar perceptibilidade humana a partir de dezenas de milissegundos isolados.", "",
        "Para entrega final, a dupla deve revisar o texto e a apresentação, conferir suas identificações e o formato exigido, ensaiar ambas as partes e manter todas as conclusões ligadas às premissas e limitações. Este é o rascunho solicitado na Sprint 3, não uma declaração de validação causal do estudo.", "",
        "## Artefatos, rastreabilidade e referências", "",
        "Na pasta LABORATORIO 05: `.venv/bin/python -m analise.gerar_tabelas`. "
        "O comando gera novamente todos os números deste documento a partir do CSV, sem ler resultados antigos como fonte.", "",
        " · ".join([link("Tabelas exportadas", "indice_tabelas"), link("Hipóteses de robustez", "robustez_hipoteses"),
                    link("Intervalos e réplicas", "robustez_intervalos"), link("Outliers", "robustez_outliers")]), "",
        f"[Método da robustez]({_link(documento, RAIZ/'docs'/'metodo_robustez_sprint3.md')}) · "
        f"[Método e referências dos testes]({_link(documento, RAIZ/'docs'/'metodo_analise_sprint2.md')}) · "
        f"[Ameaças de conclusão/construto]({_link(documento, RAIZ/'docs'/'ameacas_conclusao_construto.md')}) · "
        f"[Ameaças interna/externa]({_link(documento, RAIZ/'docs'/'ameacas_interna_externa.md')}) · "
        f"[Impacto da Pessoa B]({_link(documento, RAIZ/'docs'/'impacto.md')}).", "",
    ]
    return "\n".join(texto)


def gerar(entrada=CSV_PADRAO, saida=SAIDA, *, documento=None, inicio=None,
          fim=CORTE, n_resamples=10_000, semente=42, config=None):
    """Gera o pacote completo e um documento, sem recalcular o bootstrap duas vezes."""
    saida = Path(saida)
    if documento is None:
        documento = DOCUMENTO if saida.resolve() == SAIDA.resolve() else saida/"relatorio_rascunho.md"
    documento = Path(documento)
    dados_raiz = (RAIZ/"dados").resolve()
    for caminho in (saida, documento):
        if caminho.resolve() == dados_raiz or dados_raiz in caminho.resolve().parents:
            raise ValueError("Resultados e documento devem ficar fora da pasta de dados brutos.")
    if documento.resolve() == Path(entrada).resolve():
        raise ValueError("O documento não pode sobrescrever a fonte de dados.")
    if Path(entrada).resolve().is_relative_to(saida.resolve()):
        raise ValueError("A fonte de dados deve ficar fora da pasta de saída para evitar sobrescrita.")
    resultado = executar_robustez(entrada, inicio=inicio, fim=fim, n_resamples=n_resamples,
                                 semente=semente, config=config)
    saida.mkdir(parents=True, exist_ok=True)
    caminhos = {"robustez_"+k: p for k, p in salvar_resultados(resultado, saida/"robustez").items()}
    tabelas = montar_tabelas(resultado)
    pasta_tabelas = saida/"tabelas"
    pasta_tabelas.mkdir(parents=True, exist_ok=True)
    indice = ["# Tabelas geradas da Sprint 3", "",
              "Valores-p IID e ICs de dias são exploratórios e têm referências distintas.", ""]
    for nome, tabela in tabelas.items():
        caminho = pasta_tabelas/f"{nome}.csv"
        tabela.to_csv(caminho, index=False)
        caminhos["tabela_"+nome] = caminho
        markdown = pasta_tabelas/f"{nome}.md"
        markdown.write_text(tabela_md(tabela), encoding="utf-8")
        caminhos["tabela_md_"+nome] = markdown
        indice.append(f"- [{nome} (CSV)]({caminho.name}) · [tabela]({markdown.name})")
    caminhos["indice_tabelas"] = pasta_tabelas/"README.md"
    caminhos["indice_tabelas"].write_text("\n".join(indice)+"\n", encoding="utf-8")
    figuras = saida/"figuras"
    figuras.mkdir(parents=True, exist_ok=True)
    caminhos.update(gerar_graficos(resultado["dados"], figuras))
    caminhos["ic_efeitos"] = figuras/"ic_efeitos.png"
    _figura_intervalos(tabelas["intervalos_completo"], caminhos["ic_efeitos"])
    proveniencia = verificar_tag(resultado["metadados"]["sha256_csv"])
    documento.parent.mkdir(parents=True, exist_ok=True)
    documento.write_text(_rascunho(resultado, tabelas, caminhos, documento, proveniencia), encoding="utf-8")
    caminhos["documento"] = documento
    meta = dict(resultado["metadados"])
    meta.update({"pipeline": "sprint3_tabelas_rascunho_v1", "gerado_em_utc": datetime.now(timezone.utc).isoformat(),
                 "proveniencia": proveniencia, "fonte_congelada_verificada": proveniencia["csv_fonte_corresponde_tag"],
                 "tipo_documento": "rascunho", "analise": "exploratoria_observacional",
                 "sha256_gerador": sha256(Path(__file__).read_bytes()).hexdigest(),
                 "sha256_codigo_figuras": sha256((RAIZ/"analise"/"graficos_s2.py").read_bytes()).hexdigest(),
                 "versoes_geracao": {"python": platform.python_version(), **{p: version(p) for p in ("numpy", "pandas", "scipy", "matplotlib")}},
                 "sha256_documentacao": {n: sha256((RAIZ/"docs"/n).read_bytes()).hexdigest()
                    for n in ("categorias_revisadas.md", "conceitos_disciplina.md", "metodo_robustez_sprint3.md")},
                 "sha256_contexto": {str(p.relative_to(RAIZ)): sha256(p.read_bytes()).hexdigest()
                                      for p in [RAIZ/"dados"/"downdetector_manual.csv",
                                                RAIZ/"docs"/"proposta.md", RAIZ/"docs"/"impacto.md",
                                                RAIZ/"impacto"/"resultados"/"metadados.json"] if p.is_file()},
                 "artefatos": {chave: {"caminho": _relativo(saida/"metadados.json", caminho),
                                       "sha256": sha256(caminho.read_bytes()).hexdigest()}
                                for chave, caminho in caminhos.items()}})
    caminhos["metadados"] = saida/"metadados.json"
    caminhos["metadados"].write_text(json.dumps(meta, ensure_ascii=False, indent=2,
                                               allow_nan=False)+"\n", encoding="utf-8")
    return caminhos


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", type=Path, default=CSV_PADRAO)
    parser.add_argument("--saida", type=Path, default=SAIDA)
    parser.add_argument("--documento", type=Path)
    parser.add_argument("--inicio")
    parser.add_argument("--fim", default=CORTE)
    parser.add_argument("--n-resamples", type=int, default=10_000)
    parser.add_argument("--semente", type=int, default=42)
    parser.add_argument("--config", type=Path, default=CONFIG_PADRAO)
    args = parser.parse_args(argv)
    try:
        caminhos = gerar(args.entrada, args.saida, documento=args.documento,
                          inicio=args.inicio, fim=args.fim, n_resamples=args.n_resamples,
                          semente=args.semente, config=args.config)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"Erro na geração da Sprint 3: {exc}\n")
    print(f"Sprint 3 gerada com {args.n_resamples} reamostragens por configuração.")
    print(f"Documento: {caminhos['documento'].resolve()}")
    print(f"Rastreabilidade: {caminhos['metadados'].resolve()}")
    if args.n_resamples < 10_000:
        print("Execução reduzida para diagnóstico; a configuração de entrega usa 10.000 reamostragens.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
