"""Painel: Desempenho no ENEM, 2015–2024 (Parte 2 do projeto de Big Data e Data Analytics).

Lê a camada de serviço em nuvem, no Supabase (PostgreSQL) ou no MongoDB Atlas, à escolha na barra lateral. Os números são
IDÊNTICOS nas duas fontes (verificado por app/testar_fontes.py). Filtros aplicados na consulta; credenciais em st.secrets.
Executar: streamlit run app/streamlit_app.py
"""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import desempenho
from dados import FONTES, consultar, rodape
from fontes import REDES, RENDAS, UF_REGIAO

st.set_page_config(page_title="ENEM 2015–2024", page_icon="📊", layout="wide")
AZUL, LARANJA, VERDE, AMARELO, ROSA = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"
TINTA, MUDO, GRADE = "#0b0b0b", "#52514e", "#e1e0d9"
SEQ = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
COR_REDE = {"pública": AZUL, "privada": LARANJA}
FONTE_DADOS = "Dados: INEP (microdados do ENEM, CC BY-ND 3.0) e IBGE. Elaboração própria."


def virgula(x, casas=0):
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


CONFIG = dict(displayModeBar=False)  # a barra de ferramentas cobria os títulos; hover e legenda continuam interativos


def estilo(fig, titulo, altura=380):
    fig.update_layout(title=dict(text=titulo, x=0, font=dict(size=15, color=TINTA)), height=altura, template="plotly_white",
                      margin=dict(t=70, b=50, l=60, r=20), font=dict(color=MUDO), legend=dict(orientation="h", y=-0.22))
    fig.update_xaxes(gridcolor=GRADE); fig.update_yaxes(gridcolor=GRADE)
    return fig


@st.cache_data(show_spinner=False)
def malha():
    return json.loads((Path(__file__).parent / "dados" / "malha_uf.geojson").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ barra lateral: fonte e filtros
st.sidebar.title("ENEM 2015–2024")
st.sidebar.radio("Fonte de dados", FONTES, key="fonte",
                 help="Os números são idênticos nas duas fontes; muda o banco consultado e o tempo de resposta.")
ano_ini, ano_fim = st.sidebar.slider("Período (edições)", 2015, 2024, (2015, 2024))
regioes = st.sidebar.multiselect("Região", sorted(set(UF_REGIAO.values())), default=sorted(set(UF_REGIAO.values())))
ufs_disp = sorted(u for u, r in UF_REGIAO.items() if r in regioes)
ufs = st.sidebar.multiselect("UF", ufs_disp, default=ufs_disp)
redes = st.sidebar.multiselect("Rede de ensino (aba Análises)", REDES, default=REDES)
rendas = st.sidebar.multiselect("Faixa de renda (aba Análises)", RENDAS, default=RENDAS)
if st.sidebar.button("Limpar cache"):
    st.cache_data.clear(); st.rerun()
if not ufs or not redes or not rendas:
    st.warning("Selecione ao menos uma região/UF, uma rede e uma faixa de renda na barra lateral.")
    st.stop()
st.sidebar.caption("Os filtros são aplicados **na consulta ao banco**, não depois de trazer os dados.")

st.title("Desempenho no ENEM, 2015–2024")
st.caption(f"54,6 milhões de inscrições · fonte atual: **{st.session_state['fonte']}** · período {ano_ini}–{ano_fim} · {len(ufs)} UFs")
aba1, aba2, aba3 = st.tabs(["Visão geral", "Análises", "Desempenho da arquitetura"])

# ------------------------------------------------------------------ aba 1: visão geral
with aba1:
    serie, info = consultar("serie", ano_ini=ano_ini, ano_fim=ano_fim, ufs=ufs)
    if serie.empty:
        st.info("Sem dados para esse filtro."); st.stop()
    a, b = serie.iloc[0], serie.iloc[-1]
    st.subheader(f"Indicadores de {int(b.ano)}" + (f" (variação desde {int(a.ano)})" if len(serie) > 1 else ""))
    c = st.columns(5)
    d = len(serie) > 1
    c[0].metric("Inscritos", virgula(b.inscritos), f"{100 * (b.inscritos / a.inscritos - 1):+.0f}%".replace(".", ",") if d else None)
    c[1].metric("Inscritos por 100 mil hab.", virgula(b.inscritos_100mil), f"{b.inscritos_100mil - a.inscritos_100mil:+,.0f}".replace(",", ".") if d else None)
    c[2].metric("Faltaram a algum dia", f"{100 * b.taxa_falta:.1f}%".replace(".", ","), f"{100 * (b.taxa_falta - a.taxa_falta):+.1f}".replace(".", ",") + " p.p." if d else None, delta_color="inverse")
    c[3].metric("Matemática (média ≈)", virgula(b.media_mt, 0), f"{b.media_mt - a.media_mt:+.0f} pts" if d else None)
    c[4].metric("Redação válida (média ≈)", virgula(b.media_redacao, 0), f"{b.media_redacao - a.media_redacao:+.0f} pts" if d else None)
    st.caption("Médias de nota: ponderadas pelos presentes no 1º dia, sem treineiros em 2015–2023 (≈). Indicadores calculados sobre a Gold completa.")
    st.caption(rodape(info))

    g1, g2 = st.columns(2)
    var = 100 * (b.inscritos / a.inscritos - 1)
    fig = px.line(serie, x="ano", y="inscritos", markers=True, color_discrete_sequence=[AZUL])
    fig.update_traces(marker=dict(size=9), line=dict(width=2.5), hovertemplate="%{x}: %{y:,.0f} inscritos<extra></extra>")
    fig.update_xaxes(title="edição do ENEM", dtick=1); fig.update_yaxes(title="inscritos", rangemode="tozero")
    g1.plotly_chart(estilo(fig, f"Os inscritos {'subiram' if var >= 0 else 'caíram'} {abs(var):.0f}% entre {int(a.ano)} e {int(b.ano)}".replace(".", ",")), width="stretch", config=CONFIG)
    f2 = px.line(serie.assign(taxa=100 * serie.taxa_falta), x="ano", y="taxa", markers=True, color_discrete_sequence=[LARANJA])
    f2.update_traces(marker=dict(size=9), line=dict(width=2.5), hovertemplate="%{x}: %{y:.1f}%<extra></extra>")
    f2.update_xaxes(title="edição do ENEM", dtick=1); f2.update_yaxes(title="% que faltou a algum dia", rangemode="tozero")
    pico = serie.loc[serie.taxa_falta.idxmax()]
    g2.plotly_chart(estilo(f2, f"O absenteísmo teve pico de {100 * pico.taxa_falta:.0f}% em {int(pico.ano)}".replace(".", ",")), width="stretch", config=CONFIG)
    nota = serie.melt(id_vars="ano", value_vars=["media_mt", "media_redacao"], var_name="prova", value_name="media")
    nota["prova"] = nota.prova.map({"media_mt": "Matemática", "media_redacao": "Redação (válida)"})
    f3 = px.line(nota, x="ano", y="media", color="prova", markers=True, color_discrete_map={"Matemática": AZUL, "Redação (válida)": LARANJA})
    f3.update_traces(marker=dict(size=9), line=dict(width=2.5), hovertemplate="%{x}: %{y:.0f} pontos<extra></extra>")
    f3.update_xaxes(title="edição do ENEM", dtick=1); f3.update_yaxes(title="nota média (pontos)")
    st.plotly_chart(estilo(f3, "A redação válida subiu mais que a Matemática no período" if b.media_redacao - a.media_redacao > b.media_mt - a.media_mt
                           else "A Matemática subiu mais que a redação válida no período"), width="stretch", config=CONFIG)
    st.caption(FONTE_DADOS)

# ------------------------------------------------------------------ aba 2: análises
with aba2:
    anos = list(range(ano_ini, ano_fim + 1))
    ano_mapa = st.selectbox("Edição para o mapa e o ranking", anos, index=len(anos) - 1)
    por_uf, info = consultar("por_uf", ano=ano_mapa, ufs=ufs)
    m1, m2 = st.columns([1.1, 1])
    top = por_uf.loc[por_uf.inscritos_100mil.idxmax()]; baixo = por_uf.loc[por_uf.inscritos_100mil.idxmin()]
    fig = px.choropleth(por_uf, geojson=malha(), locations=por_uf.codigo_uf.astype(int).astype(str).str.zfill(2), featureidkey="properties.codarea",
                        color="inscritos_100mil", color_continuous_scale=SEQ, hover_name="sigla_uf",
                        hover_data={"inscritos_100mil": ":,.0f", "media_mt": ":.0f"}, labels={"inscritos_100mil": "inscritos por 100 mil hab."})
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    fig.update_layout(coloraxis_colorbar=dict(orientation="h", y=-0.02, thickness=12, len=0.75, title=dict(text="inscritos por 100 mil hab.", side="top")),
                      paper_bgcolor="rgba(0,0,0,0)")
    m1.plotly_chart(estilo(fig, f"{top.sigla_uf} teve {top.inscritos_100mil / baixo.inscritos_100mil:.1f}× mais inscritos por habitante que {baixo.sigla_uf} em {ano_mapa}".replace(".", ","), 600), width="stretch", config=CONFIG)
    m1.caption(rodape(info))
    rk = por_uf.sort_values("media_mt")
    f2 = go.Figure(go.Bar(x=rk.media_mt, y=rk.sigla_uf, orientation="h", marker_color=AZUL, hovertemplate="%{y}: %{x:.0f} pontos<extra></extra>"))
    f2.update_xaxes(title="média de Matemática (pontos)", range=[rk.media_mt.min() * 0.9, rk.media_mt.max() * 1.02]); f2.update_yaxes(title="", dtick=1, tickfont=dict(size=10))
    m2.plotly_chart(estilo(f2, f"Matemática: {rk.iloc[-1].sigla_uf} lidera e {rk.iloc[0].sigla_uf} fecha o ranking em {ano_mapa}", 600), width="stretch", config=CONFIG)
    m2.caption("Eixo começa em 90% do menor valor para distinguir as UFs; leia as diferenças em pontos, não em proporção.")

    st.divider()
    rr, info = consultar("renda_rede", ano_ini=ano_ini, ano_fim=min(ano_fim, 2023), ufs=ufs, redes=redes, rendas=rendas)
    if ano_ini > 2023 or rr.empty:
        st.info("Renda × rede só existe até 2023 (em 2024 o INEP publicou perfil e notas sem chave em comum).")
    else:
        fig = px.bar(rr, x="renda_faixa", y="media_mt", color="rede_grupo", barmode="group", color_discrete_map=COR_REDE, text=rr.media_mt.round(0).astype(int),
                     category_orders={"renda_faixa": RENDAS}, labels={"renda_faixa": "faixa de renda familiar", "media_mt": "média de Matemática (pontos)", "rede_grupo": "rede"})
        fig.update_traces(textposition="outside", hovertemplate="%{x} · %{fullData.name}: %{y:.0f} pontos<extra></extra>")
        dif = rr.pivot(index="renda_faixa", columns="rede_grupo", values="media_mt")
        titulo = "Renda e rede pesam separadamente: a privada fica à frente em todas as faixas" if {"pública", "privada"} <= set(dif.columns) and (dif["privada"] > dif["pública"]).all() \
            else "Nota média de Matemática por faixa de renda e rede"
        st.plotly_chart(estilo(fig, titulo, 400), width="stretch", config=CONFIG)
        st.caption(rodape(info) + f" · período {ano_ini}–{min(ano_fim, 2023)}")

    st.divider()
    d1, d2 = st.columns(2)
    ds, info_d = consultar("desclassificacao", ano_ini=ano_ini, ano_fim=ano_fim, ufs=ufs)
    if not ds.empty:
        tot = ds.groupby("ano").redacoes.transform("sum")
        ds = ds.assign(pct=100 * ds.redacoes / tot)
        motivos = ds[ds.situacao_redacao != "sem problemas"].groupby("situacao_redacao").redacoes.sum().nlargest(4).index
        sel = ds[ds.situacao_redacao.isin(motivos)]
        fig = px.line(sel, x="ano", y="pct", color="situacao_redacao", markers=True,
                      color_discrete_sequence=[AZUL, LARANJA, VERDE, AMARELO], labels={"pct": "% das redações de quem compareceu", "ano": "edição", "situacao_redacao": "motivo"})
        fig.update_traces(marker=dict(size=8), line=dict(width=2.5), hovertemplate="%{x}: %{y:.2f}%<extra>%{fullData.name}</extra>")
        fig.update_xaxes(dtick=1)
        d1.plotly_chart(estilo(fig, f"O principal motivo de desclassificação é “{motivos[0]}”"), width="stretch", config=CONFIG)
        d1.caption(rodape(info_d) + " · **amostra de 1,5%** (use os percentuais)")
    dm, info_m = consultar("dist_mt", ano=ano_mapa, redes=redes, ufs=ufs)
    if not dm.empty:
        dm = dm.assign(pct=100 * dm.participantes / dm.groupby("rede_grupo").participantes.transform("sum"), faixa=dm.faixa_mt.astype(int).astype(str) + "–" + (dm.faixa_mt + 99).astype(int).astype(str))
        fig = px.bar(dm, x="faixa", y="pct", color="rede_grupo", barmode="group", color_discrete_map=COR_REDE,
                     labels={"faixa": "nota de Matemática (pontos)", "pct": "% dos participantes da rede", "rede_grupo": "rede"})
        fig.update_traces(hovertemplate="%{x}: %{y:.1f}%<extra>%{fullData.name}</extra>")
        d2.plotly_chart(estilo(fig, f"Distribuição da nota de Matemática por rede em {ano_mapa}"), width="stretch", config=CONFIG)
        d2.caption(rodape(info_m) + " · **amostra de 1,5%**")
    st.caption(FONTE_DADOS)

# ------------------------------------------------------------------ aba 3: desempenho (de benchmarks/resultados.csv)
with aba3:
    st.markdown("Resultados dos testes de desempenho (`benchmarks/resultados.csv`, mediana de 4 repetições; a 1ª, fria, é descartada). "
                "**Um único computador**: o ganho de escalabilidade horizontal de um cluster real não é medido aqui.")
    res = desempenho.carregar()
    st.plotly_chart(desempenho.fig_escala(res), width="stretch", config=CONFIG)
    g1, g2 = st.columns(2)
    g1.plotly_chart(desempenho.fig_speedup(res), width="stretch", config=CONFIG)
    g2.plotly_chart(desempenho.fig_formatos(res), width="stretch", config=CONFIG)
    st.plotly_chart(desempenho.fig_silver_gold(res), width="stretch", config=CONFIG)
    st.plotly_chart(desempenho.fig_servicos(res), width="stretch", config=CONFIG)
    st.caption("Fonte: benchmarks do projeto (E1–E5, E10–E12). Elaboração própria.")

with st.expander("Consultas executadas nesta sessão (fonte, tempo no banco e cache)"):
    log = pd.DataFrame(st.session_state.get("log", []))
    if not log.empty:
        log = log.assign(ms_banco=log.ms_banco.round(0), ms_resposta=log.ms_resposta.round(0), cache=log.cache.map({True: "sim", False: "não"}))
        st.dataframe(log.iloc[::-1].head(40).rename(columns={"ms_banco": "ms no banco", "ms_resposta": "ms de resposta", "linhas": "linhas"}), hide_index=True, width="stretch")
