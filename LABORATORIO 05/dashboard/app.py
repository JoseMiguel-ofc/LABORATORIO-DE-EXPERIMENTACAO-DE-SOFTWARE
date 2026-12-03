"""Dashboard do Lab05: latência e disponibilidade dos serviços públicos da Steam.

Local (na pasta LABORATORIO 05):  python -m streamlit run dashboard/app.py

Os dados passam por ``analise.analise.preparar_dados`` e os testes por
``analise.analise.testar_hipoteses`` (Integrante A): o dashboard mostra os mesmos
números da análise, recalculados para o recorte escolhido nos filtros.
"""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

LAB05 = Path(__file__).resolve().parent.parent
if str(LAB05) not in sys.path:
    sys.path.insert(0, str(LAB05))

from analise.analise import preparar_dados, testar_hipoteses  # noqa: E402
from analise.piloto import CSV_PADRAO  # noqa: E402

IMPACTO = LAB05 / "impacto" / "resultados" / "impacto.csv"
VALIDACAO = LAB05 / "resultados" / "validacao" / "cobertura_por_horario.csv"
DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
NOMES_PERIODO = {"pico": "Pico (14h-22h UTC)", "fora_do_pico": "Fora do pico"}
REPOSITORIO = ("https://github.com/JoseMiguel-ofc/LABORATORIO-DE-EXPERIMENTACAO-DE-SOFTWARE"
               "/tree/main/LABORATORIO%2005")
DASHBOARD = "https://lab05-steam.streamlit.app/"
ALFA = 0.05

st.set_page_config(page_title="Lab05: Steam", layout="wide")
st.title("Latência e disponibilidade da Steam")
st.markdown("Medição externa, de hora em hora, a partir do GitHub Actions (EUA). "
            "*A latência e a disponibilidade dos serviços públicos da Steam variam conforme "
            f"o número de usuários online e a janela de manutenção semanal?* · "
            f"[Dashboard publicado]({DASHBOARD}) · [Repositório]({REPOSITORIO})")


@st.cache_data(ttl=600)
def carregar(caminho: str, modificado: float):
    dados, resumo = preparar_dados(Path(caminho))
    return dados, resumo, dados.attrs["endpoints_esperados"]


csv = Path(st.session_state.get("csv", CSV_PADRAO))
if not csv.exists():
    st.warning("Ainda não há dados em `dados/brutos/coleta.csv`.")
    st.stop()
dados_total, resumo, nomes = carregar(str(csv), csv.stat().st_mtime)
dados_total = dados_total.assign(data=dados_total["timestamp"].dt.date)

# ---------------------------------------------------------------- filtros
with st.sidebar:
    st.header("Filtros")
    escolhidos = st.multiselect("Endpoints", nomes, default=nomes)
    inicio, fim = dados_total["data"].min(), dados_total["data"].max()
    intervalo = st.date_input("Período (UTC)", (inicio, fim), min_value=inicio, max_value=fim)
    periodo = st.radio("Horário", ["todos", "pico", "fora_do_pico"],
                       format_func=lambda p: "Todos" if p == "todos" else NOMES_PERIODO[p])
    log = st.checkbox("Latência em escala log", value=False)
    st.caption("Janela candidata de manutenção: terça 15h-18h em Los Angeles "
               "(23h-2h UTC no inverno dos EUA).")

data_ini, data_fim = (intervalo if len(intervalo) == 2 else (intervalo[0], intervalo[0]))
base = dados_total[dados_total["endpoint"].isin(escolhidos)
                   & dados_total["data"].between(data_ini, data_fim)]
df = base if periodo == "todos" else base[base["periodo"] == periodo]
if df.empty:
    st.info("Nenhuma medição no recorte escolhido.")
    st.stop()
lat = df[df["latencia_analisavel"]]
eixo = dict(type="log" if log else "linear")

# ---------------------------------------------------------------- 1. visão geral
st.header("1. Visão geral")
classificaveis = df[df["tentativa_classificavel"]]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Horas com medição", df["horario_utc"].nunique())
c2.metric("Medições", len(df))
c3.metric("Sucesso entre medições", f"{classificaveis['sucesso_operacional'].mean():.2%}")
c4.metric("Latência mediana", f"{lat['latencia_ms'].median():.0f} ms")
st.caption(f"De {df['timestamp'].min():%d/%m/%Y %H:%M} a {df['timestamp'].max():%d/%m/%Y %H:%M} UTC. "
           "Uma observação por endpoint e hora. Sucesso = status 200-399 sem erro; hora "
           "sem coleta não conta como falha, então isto não é o uptime global.")
if VALIDACAO.exists():
    cobertura = pd.read_csv(VALIDACAO)
    st.caption(f"Cobertura do agendamento (validação): {cobertura['coletado'].sum()} de "
               f"{len(cobertura)} horários com coleta ({cobertura['coletado'].mean():.1%}).")

# ---------------------------------------------------------------- 2. séries temporais
st.header("2. Séries temporais")
fig = px.line(lat.sort_values("timestamp"), x="timestamp", y="latencia_ms", color="endpoint",
              markers=True, labels={"timestamp": "UTC", "latencia_ms": "latência (ms)"})
fig.update_layout(yaxis=eixo, legend_title_text="")
st.plotly_chart(fig)
usuarios = (df.drop_duplicates("horario_utc")[["timestamp", "usuarios_online", "jogadores_top"]]
            .melt("timestamp", var_name="série", value_name="usuários").dropna())
usuarios["série"] = usuarios["série"].map({"usuarios_online": "Usuários online (Valve)",
                                           "jogadores_top": "Jogadores de CS2 + Dota 2 + PUBG"})
fig = px.line(usuarios.sort_values("timestamp"), x="timestamp", y="usuários", color="série",
              markers=True, labels={"timestamp": "UTC"})
fig.update_layout(legend_title_text="")
st.plotly_chart(fig)
st.caption("Pontos ligados por linhas atravessam as horas sem coleta; veja a cobertura acima.")

# ---------------------------------------------------------------- 3. disponibilidade
st.header("3. Disponibilidade")
disp = (classificaveis.groupby("endpoint")
        .agg(medicoes=("sucesso_operacional", "size"),
             falhas=("sucesso_operacional", lambda s: int((~s).sum())),
             sucesso=("sucesso_operacional", "mean")).reset_index())
st.dataframe(disp.style.format({"sucesso": "{:.2%}"}), hide_index=True)
falhas = df[df["tentativa_classificavel"] & ~df["sucesso_operacional"]]
if falhas.empty:
    st.success("Nenhuma falha nos serviços dentro do recorte.")
else:
    st.dataframe(falhas[["timestamp", "endpoint", "status", "latencia_ms", "erro"]]
                 .sort_values("timestamp", ascending=False), hide_index=True)

# ---------------------------------------------------------------- 4. por hora e período
st.header("4. Latência por hora do dia e por período")
por_hora = lat.groupby(["hora_utc", "endpoint"], as_index=False)["latencia_ms"].median()
fig = px.line(por_hora, x="hora_utc", y="latencia_ms", color="endpoint", markers=True,
              labels={"hora_utc": "hora (UTC)", "latencia_ms": "latência mediana (ms)"})
fig.add_vrect(x0=13.5, x1=21.5, fillcolor="orange", opacity=0.12, line_width=0,
              annotation_text="pico")
fig.update_layout(yaxis=eixo, xaxis=dict(dtick=2, range=[-0.5, 23.5]), legend_title_text="")
st.plotly_chart(fig)
col_a, col_b = st.columns(2)
with col_a:
    fig = px.box(lat, x="endpoint", y="latencia_ms", color="periodo", points="all",
                 category_orders={"periodo": ["pico", "fora_do_pico"]},
                 labels={"latencia_ms": "latência (ms)", "periodo": "", "endpoint": ""})
    fig.for_each_trace(lambda t: t.update(name=NOMES_PERIODO.get(t.name, t.name)))
    fig.update_layout(yaxis=eixo, title="Pico × fora do pico")
    st.plotly_chart(fig)
with col_b:
    dia = lat.groupby(["dia_semana", "endpoint"], as_index=False)["latencia_ms"].median()
    dia["dia"] = dia["dia_semana"].map(dict(enumerate(DIAS)))
    fig = px.bar(dia, x="dia", y="latencia_ms", color="endpoint", barmode="group",
                 category_orders={"dia": DIAS}, labels={"latencia_ms": "latência mediana (ms)", "dia": ""})
    fig.update_layout(title="Por dia da semana", legend_title_text="")
    st.plotly_chart(fig)

# ---------------------------------------------------------------- 5. dispersão
st.header("5. Latência × usuários online")
fig = px.scatter(lat.dropna(subset=["usuarios_online"]), x="usuarios_online", y="latencia_ms",
                 color="endpoint", opacity=0.6,
                 labels={"usuarios_online": "usuários online (Valve)", "latencia_ms": "latência (ms)"})
fig.update_layout(yaxis=eixo, legend_title_text="")
st.plotly_chart(fig)

# ---------------------------------------------------------------- 6. testes
st.header("6. Resultados dos testes")
st.caption(f"Funções de teste da análise (`analise/analise.py`), aplicadas aos endpoints e "
           f"datas escolhidos (o filtro de horário não se aplica, porque H1 compara os dois "
           f"períodos). Unilaterais, α = {ALFA:.0%}, Holm por família. Os valores-p supõem "
           "observações independentes, o que a autocorrelação entre horas não garante.")
testes = testar_hipoteses(base, [n for n in nomes if n in escolhidos])
colunas = {"H1": ["endpoint", "n1", "n2", "mediana_pico_ms", "mediana_fora_ms",
                  "diferenca_mediana_ms", "efeito", "p_valor", "p_holm", "interpretacao"],
           "H2": ["endpoint", "n_pares", "efeito", "p_valor", "p_holm", "interpretacao"],
           "H3": ["endpoint", "tabela_2x2", "taxa_falha_janela", "taxa_falha_fora", "efeito",
                  "p_valor", "p_holm", "interpretacao"]}
titulos = {"H1": "H1: latência maior no pico (Mann-Whitney, delta de Cliff em \"efeito\")",
           "H2": "H2: correlação positiva entre usuários e latência (Spearman, ρ em \"efeito\")",
           "H3": "H3: mais falhas na janela de manutenção (Fisher, razão de chances em \"efeito\")"}
for hipotese in ("H1", "H2", "H3"):
    st.subheader(titulos[hipotese])
    tabela = testes.loc[testes["hipotese"] == hipotese]
    st.dataframe(tabela[[c for c in colunas[hipotese] if c in tabela.columns]],
                 hide_index=True)

# ---------------------------------------------------------------- 7. impacto
st.header("7. Impacto estimado")
if IMPACTO.exists():
    impacto = pd.read_csv(IMPACTO)
    st.dataframe(impacto[["endpoint", "delta_ms", "ic95_baixo_ms", "ic95_alto_ms",
                          "segundos_por_usuario_central", "horas_dia_central",
                          "horas_dia_min", "horas_dia_max"]], hide_index=True)
    st.caption("Espera extra somada por dia = Δ × N × R × S / 3.600.000, com o dataset "
               "completo (não segue os filtros). N é medido; R e S são suposições. Premissas "
               "e fontes em `impacto/premissas.json`; leitura em `docs/impacto.md`.")
else:
    st.info("Rode `python -m impacto.estimativa_impacto` para gerar a estimativa.")
