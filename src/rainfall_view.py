import altair as alt
import pandas as pd
import pydeck as pdk
import requests
import streamlit as st

from apac_api import (
    JANELAS_PRECIPITACAO,
    carregar_alertas,
    carregar_precipitacao_acumulada,
)


@st.cache_data(ttl=300, show_spinner=False)
def _obter_dados_chuva_cacheados() -> pd.DataFrame:
    return carregar_precipitacao_acumulada()


@st.cache_data(ttl=300, show_spinner=False)
def _obter_alertas_cacheados() -> list:
    return carregar_alertas()


def _cor_intensidade_chuva(valor: float) -> list:
    """Retorna cor RGBA proporcional ao volume de chuva acumulado (mm)."""
    if valor >= 80:
        return [183, 28, 28, 220]     # Vermelho intenso (extremo)
    if valor >= 50:
        return [230, 81, 0, 210]      # Laranja escuro (muito forte)
    if valor >= 25:
        return [249, 168, 37, 200]    # Amarelo/âmbar (forte)
    if valor >= 5:
        return [2, 136, 209, 195]     # Azul médio (moderada)
    if valor > 0:
        return [79, 195, 247, 180]    # Azul claro (fraca)
    return [158, 158, 158, 110]       # Cinza (sem registro)


def _raio_ponto(valor: float) -> float:
    """Define o raio visual no mapa (em metros) de acordo com a chuva acumulada."""
    if valor <= 0:
        return 2500.0
    return min(4000.0 + valor * 220.0, 22000.0)


def _renderizar_mapa(df_mapa: pd.DataFrame, col_janela: str, rotulo_janela: str):
    df_geo = df_mapa.dropna(subset=["latitude", "longitude"]).copy()
    if df_geo.empty:
        st.info("Não há estações com coordenadas geográficas válidas para os filtros atuais.")
        return

    df_geo["chuva_mm"] = df_geo[col_janela].fillna(0.0)
    df_geo["chuva_fmt"] = df_geo["chuva_mm"].map(lambda v: f"{v:.1f} mm")
    df_geo["color"] = df_geo["chuva_mm"].apply(_cor_intensidade_chuva)
    df_geo["radius"] = df_geo["chuva_mm"].apply(_raio_ponto)

    camada = pdk.Layer(
        "ScatterplotLayer",
        id="estacoes_chuva",
        data=df_geo,
        get_position="[longitude, latitude]",
        get_fill_color="color",
        get_radius="radius",
        radius_min_pixels=6,
        radius_max_pixels=42,
        pickable=True,
        auto_highlight=True,
        stroked=True,
        get_line_color=[255, 255, 255, 160],
        line_width_min_pixels=1,
    )

    visao = pdk.ViewState(
        latitude=-8.35,
        longitude=-37.45,
        zoom=6.3,
        pitch=0,
    )

    tooltip = {
        "html": (
            "<b>{municipio}</b> ({mesoregiao})<br/>"
            "Estação: {estacao}<br/>"
            "Bacia: {bacia}<br/>"
            f"Acumulado ({rotulo_janela}): <b>{{chuva_fmt}}</b><br/>"
            "Última leitura: {data_hora_ultima_leitura}"
        ),
        "style": {
            "backgroundColor": "#111827",
            "color": "#f9fafb",
            "fontSize": "12px",
            "padding": "8px 10px",
            "borderRadius": "6px",
        },
    }

    deck = pdk.Deck(
        layers=[camada],
        initial_view_state=visao,
        tooltip=tooltip,
    )

    st.markdown(
        "<style>.deck-tooltip { z-index: 9999 !important; pointer-events: none !important; }</style>",
        unsafe_allow_html=True,
    )

    evento_mapa = st.pydeck_chart(
        deck,
        width="stretch",
        on_select="rerun",
        selection_mode="single-object",
        key="mapa_chuva",
    )

    selecionados = []
    if evento_mapa and hasattr(evento_mapa, "selection"):
        selecionados = evento_mapa.selection.get("objects", {}).get("estacoes_chuva", [])

    if selecionados:
        ponto = selecionados[0]
        with st.container(border=True):
            st.markdown(
                f"**Estação selecionada:** {ponto.get('municipio', '-')} — {ponto.get('estacao', '-')}"
            )
            d1, d2, d3, d4 = st.columns(4)
            with d1:
                st.metric(f"Acumulado ({rotulo_janela})", ponto.get("chuva_fmt", "0.0 mm"))
            with d2:
                st.metric("Mesorregião", ponto.get("mesoregiao", "-"))
            with d3:
                st.metric("Bacia", ponto.get("bacia", "-"))
            with d4:
                leitura = ponto.get("data_hora_ultima_leitura") or "-"
                st.metric("Última leitura", str(leitura).split(" ")[-1] if " " in str(leitura) else str(leitura))
            st.caption(f"Data/hora completa da leitura: {ponto.get('data_hora_ultima_leitura', '-')}")

    st.caption(
        "Legenda de intensidade: "
        "Cinza = 0 mm | Azul claro = >0–5 mm | Azul = 5–25 mm | "
        "Amarelo = 25–50 mm | Laranja = 50–80 mm | Vermelho = ≥80 mm"
    )


def _renderizar_alertas(alertas: list):
    if not alertas:
        st.info("Nenhum alerta retornado pela API da APAC no momento.")
        return

    cores_nivel = {
        "VERMELHO": "🔴",
        "LARANJA": "🟠",
        "AMARELO": "🟡",
        "VERDE": "🟢",
    }

    for alerta in alertas:
        nivel = (alerta.get("nivel_aviso") or "INFORMATIVO").upper()
        icone = cores_nivel.get(nivel, "⚠️")
        tipo = alerta.get("tipo") or "AVISO"
        numero = alerta.get("numero_aviso_meteorologico") or "-"
        validade = alerta.get("data_validade_aviso") or "-"
        envio = alerta.get("data_envio") or "-"
        texto = alerta.get("texto_aviso") or ""
        regioes = alerta.get("regioes_afetadas") or []
        nomes_regioes = ", ".join(
            r.get("nome", "") for r in regioes if isinstance(r, dict) and r.get("nome")
        )

        with st.container(border=True):
            st.markdown(f"**{icone} {tipo} — Nível {nivel} (Aviso {numero})**")
            if nomes_regioes:
                st.caption(f"Regiões afetadas: {nomes_regioes}")
            if texto:
                st.write(texto)
            st.caption(f"Enviado em: {envio} | Válido até: {validade}")


def renderizar_tela_chuvas():
    """Renderiza a tela de visualização das áreas mais afetadas por chuva via API APAC."""
    col_titulo, col_atualizar = st.columns([4, 1])
    with col_titulo:
        st.subheader("Áreas Mais Afetadas por Chuva (APAC)")
        st.caption(
            "Monitoramento em tempo real com dados dos endpoints públicos "
            "`/precipitacao_acumulada`, `/municipio` e `/alertas` de api.apac.pe.gov.br."
        )
    with col_atualizar:
        st.write("")
        if st.button("Atualizar dados", width="stretch"):
            _obter_dados_chuva_cacheados.clear()
            _obter_alertas_cacheados.clear()
            st.rerun()

    with st.spinner("Consultando dados pluviométricos na API da APAC..."):
        try:
            df = _obter_dados_chuva_cacheados()
        except requests.RequestException as erro:
            st.error(
                "Não foi possível consultar o endpoint `/precipitacao_acumulada` da API da APAC. "
                f"Detalhes: {erro}"
            )
            return

        try:
            alertas = _obter_alertas_cacheados()
        except requests.RequestException:
            alertas = []

    if df.empty:
        st.warning("A API da APAC não retornou registros de precipitação no momento.")
        return

    # ---------------------------------------------------------
    # FILTROS
    # ---------------------------------------------------------
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)

        opcoes_janela = list(JANELAS_PRECIPITACAO.keys())
        with c1:
            rotulo_janela = st.selectbox(
                "Janela de acumulado",
                opcoes_janela,
                index=opcoes_janela.index("24 horas"),
            )
        col_janela = JANELAS_PRECIPITACAO[rotulo_janela]

        mesoregioes = sorted(df["mesoregiao"].dropna().unique().tolist())
        with c2:
            mesoregiao_sel = st.multiselect(
                "Mesorregião",
                options=mesoregioes,
                default=[],
                placeholder="Todas as mesorregiões",
            )

        bacias = sorted(df["bacia"].dropna().unique().tolist())
        with c3:
            bacia_sel = st.multiselect(
                "Bacia hidrográfica",
                options=bacias,
                default=[],
                placeholder="Todas as bacias",
            )

        c4, c5 = st.columns([2, 1])
        with c4:
            busca_mun = st.text_input(
                "Filtrar município ou estação",
                placeholder="Ex: Recife, Jaboatão, Caruaru, Petrolina...",
            )
        with c5:
            st.write("")
            apenas_com_chuva = st.toggle(
                "Somente locais com chuva (> 0 mm)",
                value=False,
            )

    # Aplica filtros mantendo apenas linhas com medição válida na janela escolhida
    df_valid = df.dropna(subset=[col_janela]).copy()

    if mesoregiao_sel:
        df_valid = df_valid[df_valid["mesoregiao"].isin(mesoregiao_sel)]
    if bacia_sel:
        df_valid = df_valid[df_valid["bacia"].isin(bacia_sel)]
    if busca_mun.strip():
        termo = busca_mun.strip().lower()
        df_valid = df_valid[
            df_valid["municipio"].str.lower().str.contains(termo, na=False)
            | df_valid["estacao"].str.lower().str.contains(termo, na=False)
        ]
    if apenas_com_chuva:
        df_valid = df_valid[df_valid[col_janela] > 0]

    if df_valid.empty:
        st.warning("Nenhuma estação encontrada para os filtros selecionados.")
        return

    df_valid = df_valid.sort_values(by=col_janela, ascending=False)

    # ---------------------------------------------------------
    # MÉTRICAS PRINCIPAIS (KPIs)
    # ---------------------------------------------------------
    topo = df_valid.iloc[0]
    maior_chuva = float(topo[col_janela])
    estacoes_com_chuva = int((df_valid[col_janela] > 0).sum())
    estacoes_criticas = int((df_valid[col_janela] >= 30).sum())

    df_por_mun = (
        df_valid.groupby(["municipio", "mesoregiao"], as_index=False)
        .agg(
            max_chuva=(col_janela, "max"),
            media_chuva=(col_janela, "mean"),
            qtd_estacoes=("codigo_estacao", "count"),
        )
        .sort_values(by="max_chuva", ascending=False)
    )
    mun_lider = df_por_mun.iloc[0]["municipio"] if not df_por_mun.empty else "-"

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric(
            f"Maior Acumulado ({rotulo_janela})",
            f"{maior_chuva:.1f} mm",
            help=f"Estação: {topo['estacao']} ({topo['municipio']})",
        )
    with k2:
        st.metric(
            "Município Mais Afetado",
            mun_lider,
            help=f"Mesorregião: {df_por_mun.iloc[0]['mesoregiao']}" if not df_por_mun.empty else None,
        )
    with k3:
        st.metric(
            "Estações com Chuva",
            f"{estacoes_com_chuva} / {len(df_valid)}",
            help="Estações com registro > 0 mm na janela selecionada.",
        )
    with k4:
        st.metric(
            "Pontos ≥ 30 mm",
            estacoes_criticas,
            help=f"Estações com acumulado ≥ 30 mm em {rotulo_janela}.",
        )

    st.write("")

    # ---------------------------------------------------------
    # MAPA INTERATIVO
    # ---------------------------------------------------------
    with st.container(border=True):
        st.markdown(f"### Mapa de Precipitação Acumulada ({rotulo_janela})")
        st.caption(
            "Passe o cursor ou clique sobre os círculos para ver município, estação, bacia e acumulado em milímetros."
        )
        _renderizar_mapa(df_valid, col_janela, rotulo_janela)

    st.write("")

    # ---------------------------------------------------------
    # RANKINGS E ANÁLISES DETALHADAS
    # ---------------------------------------------------------
    tab_mun, tab_regioes, tab_tabela, tab_alertas = st.tabs([
        "Municípios Mais Afetados",
        "Mesorregiões e Bacias",
        "Estações e Dados",
        f"Alertas APAC ({len(alertas)})",
    ])

    with tab_mun:
        st.markdown(f"#### Top 15 Municípios por Maior Acumulado ({rotulo_janela})")
        top_mun = df_por_mun.head(15)

        if top_mun["max_chuva"].max() == 0:
            st.info(
                f"Todas as estações filtradas registraram 0.0 mm na janela de {rotulo_janela}. "
                "Experimente ampliar a janela (ex: 72 horas, 96 horas ou 120 horas)."
            )
        else:
            chart_mun = (
                alt.Chart(top_mun)
                .mark_bar(cornerRadiusEnd=5)
                .encode(
                    x=alt.X(
                        "max_chuva:Q",
                        title=f"Precipitação Máxima ({rotulo_janela}) em mm",
                        axis=alt.Axis(grid=True),
                    ),
                    y=alt.Y("municipio:N", sort="-x", title="Município"),
                    color=alt.Color(
                        "max_chuva:Q",
                        title="mm",
                        scale=alt.Scale(scheme="blues"),
                    ),
                    tooltip=[
                        alt.Tooltip("municipio:N", title="Município"),
                        alt.Tooltip("mesoregiao:N", title="Mesorregião"),
                        alt.Tooltip("max_chuva:Q", title="Máximo (mm)", format=".1f"),
                        alt.Tooltip("media_chuva:Q", title="Média (mm)", format=".1f"),
                        alt.Tooltip("qtd_estacoes:Q", title="Estações"),
                    ],
                )
                .properties(height=max(260, len(top_mun) * 26))
            )
            st.altair_chart(chart_mun, width="stretch")

        st.dataframe(
            df_por_mun.rename(
                columns={
                    "municipio": "Município",
                    "mesoregiao": "Mesorregião",
                    "max_chuva": f"Máx. {rotulo_janela} (mm)",
                    "media_chuva": f"Média {rotulo_janela} (mm)",
                    "qtd_estacoes": "Estações",
                }
            ),
            width="stretch",
            hide_index=True,
        )

    with tab_regioes:
        col_r1, col_r2 = st.columns(2)

        with col_r1:
            st.markdown("#### Por Mesorregião")
            df_meso = (
                df_valid.groupby("mesoregiao", as_index=False)
                .agg(
                    max_chuva=(col_janela, "max"),
                    media_chuva=(col_janela, "mean"),
                    estacoes=("codigo_estacao", "count"),
                )
                .sort_values(by="max_chuva", ascending=False)
            )
            chart_meso = (
                alt.Chart(df_meso)
                .mark_bar(cornerRadiusEnd=5, color="#0288D1")
                .encode(
                    x=alt.X("max_chuva:Q", title="Máximo (mm)"),
                    y=alt.Y("mesoregiao:N", sort="-x", title="Mesorregião"),
                    tooltip=[
                        alt.Tooltip("mesoregiao:N", title="Mesorregião"),
                        alt.Tooltip("max_chuva:Q", title="Máximo (mm)", format=".1f"),
                        alt.Tooltip("media_chuva:Q", title="Média (mm)", format=".1f"),
                        alt.Tooltip("estacoes:Q", title="Estações"),
                    ],
                )
                .properties(height=260)
            )
            st.altair_chart(chart_meso, width="stretch")

        with col_r2:
            st.markdown("#### Por Bacia Hidrográfica (Top 12)")
            df_bacia = (
                df_valid.groupby("bacia", as_index=False)
                .agg(
                    max_chuva=(col_janela, "max"),
                    media_chuva=(col_janela, "mean"),
                    estacoes=("codigo_estacao", "count"),
                )
                .sort_values(by="max_chuva", ascending=False)
                .head(12)
            )
            chart_bacia = (
                alt.Chart(df_bacia)
                .mark_bar(cornerRadiusEnd=5, color="#00897B")
                .encode(
                    x=alt.X("max_chuva:Q", title="Máximo (mm)"),
                    y=alt.Y("bacia:N", sort="-x", title="Bacia"),
                    tooltip=[
                        alt.Tooltip("bacia:N", title="Bacia"),
                        alt.Tooltip("max_chuva:Q", title="Máximo (mm)", format=".1f"),
                        alt.Tooltip("media_chuva:Q", title="Média (mm)", format=".1f"),
                        alt.Tooltip("estacoes:Q", title="Estações"),
                    ],
                )
                .properties(height=260)
            )
            st.altair_chart(chart_bacia, width="stretch")

    with tab_tabela:
        st.markdown("#### Leituras por Estação Pluviométrica")
        colunas_exibir = [
            "municipio",
            "mesoregiao",
            "bacia",
            "estacao",
            col_janela,
            "data_hora_ultima_leitura",
        ]
        df_exibir = df_valid[colunas_exibir].rename(
            columns={
                "municipio": "Município",
                "mesoregiao": "Mesorregião",
                "bacia": "Bacia",
                "estacao": "Estação",
                col_janela: f"Acumulado {rotulo_janela} (mm)",
                "data_hora_ultima_leitura": "Última Leitura",
            }
        )
        st.dataframe(df_exibir, width="stretch", hide_index=True)

        csv = df_exibir.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Baixar tabela em CSV",
            data=csv,
            file_name=f"chuvas_apac_{col_janela}.csv",
            mime="text/csv",
        )

    with tab_alertas:
        st.markdown("#### Últimos Avisos Meteorológicos (APAC)")
        _renderizar_alertas(alertas)
