import sys
from pathlib import Path

# Garante que o diretório src esteja no sys.path para importações relativas
src_dir = Path(__file__).resolve().parent.parent
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

import altair as alt
import pandas as pd
import streamlit as st

from tendencia_service import (
    CATEGORIAS_INFO,
    obter_dados_tendencia_api,
    processar_dados_tendencia,
)

# =========================================================
# CONFIGURAÇÃO DA PÁGINA
# =========================================================

st.set_page_config(
    page_title="Tendências de Precipitação - HydroSearchPE",
    page_icon="🌧️",
    layout="centered"
)

# =========================================================
# BARRA LATERAL: NAVEGAÇÃO
# =========================================================

with st.sidebar:
    st.markdown("### 💧 HydroSearchPE")
    st.caption("Navegação do Sistema")
    st.page_link("app.py", label="🔍 Busca nos Boletins (RI)", icon="📄")
    st.page_link("pages/tendencias.py", label="🌧️ Tendências APAC", icon="📊")
    st.write("---")
    st.caption("Fonte: APAC (Agência Pernambucana de Águas e Clima)")

# =========================================================
# CARREGAMENTO DOS DADOS DA APAC
# =========================================================

dados_raw = obter_dados_tendencia_api()
resultado = processar_dados_tendencia(dados_raw)

# =========================================================
# CABEÇALHO
# =========================================================

st.title("🌧️ Tendências de Precipitação APAC")

st.caption(
    "Projeção e médias estimadas de precipitação para as mesorregiões de Pernambuco. "
    "Dados sincronizados com o [Painel Integrado da APAC](https://painel.apac.pe.gov.br/tendencia/)."
)

st.write("")

if not resultado:
    st.error(
        "Não foi possível obter os dados de tendência da APAC no momento. "
        "Verifique sua conexão ou tente novamente mais tarde."
    )
    st.stop()

df_resumo = resultado["df_resumo"]
df_matriz = resultado["df_matriz"]
df_temporal = resultado["df_temporal"]
data_atualizacao = resultado["data_atualizacao"]
datas_unicas = resultado["datas_unicas"]

# Formata a data de atualização
texto_atualizacao = "Dados em tempo real"
if data_atualizacao:
    try:
        partes_dt = data_atualizacao.split(" ")
        d_p = partes_dt[0].split("-")
        hora = partes_dt[1][:5]
        texto_atualizacao = f"Atualizado às {hora} do dia {d_p[2]}/{d_p[1]}/{d_p[0]}"
    except Exception:
        texto_atualizacao = f"Atualizado em {data_atualizacao}"

st.info(f"🕒 **Status:** {texto_atualizacao}")

# =========================================================
# MÉTRICAS GERAIS
# =========================================================

maior_meso = df_resumo.iloc[0]
media_geral = df_resumo["Média Diária (mm)"].mean()
total_geral = df_resumo["Total Estimado (mm)"].mean()

c1, c2, c3 = st.columns(3)

with c1:
    st.metric(
        "🏆 Maior Tendência",
        maior_meso["Mesorregião"],
        f"{maior_meso['Média Diária (mm)']:.1f} mm/dia"
    )

with c2:
    st.metric(
        "📊 Média Estadual (24h)",
        f"{media_geral:.1f} mm",
        help="Média calculada entre todas as mesorregiões de PE"
    )

with c3:
    st.metric(
        "📅 Período Projetado",
        f"{len(datas_unicas)} dias",
        help=f"De {datas_unicas[0]} até {datas_unicas[-1]}"
    )

st.write("")

# =========================================================
# GRÁFICO DE RELEVÂNCIA/MÉDIAS DE PRECIPITAÇÃO (ALTAIR)
# =========================================================

with st.container(border=True):
    st.markdown("### 📊 Gráfico de Médias de Precipitação por Mesorregião")
    st.caption(
        "Comparativo da precipitação média diária estimada (mm/24h) calculada para cada mesorregião."
    )

    aba_grafico_barras, aba_grafico_temporal = st.tabs([
        "📊 Média por Mesorregião",
        "📈 Projeção Temporal Diária"
    ])

    with aba_grafico_barras:
        # Gráfico de Barras Horizontais no mesmo padrão visual de app.py
        chart_medias = (
            alt.Chart(df_resumo)
            .mark_bar(cornerRadiusEnd=5, color="#0288D1")
            .encode(
                x=alt.X(
                    "Média Diária (mm):Q",
                    title="Precipitação Média Estimada (mm/24h)",
                    axis=alt.Axis(format=".1f", grid=True)
                ),
                y=alt.Y(
                    "Mesorregião:N",
                    sort="-x",
                    title="Mesorregião"
                ),
                tooltip=[
                    alt.Tooltip("Mesorregião:N", title="Mesorregião"),
                    alt.Tooltip("Média Diária (mm):Q", title="Média Diária (mm)", format=".2f"),
                    alt.Tooltip("Total Estimado (mm):Q", title="Total 5 Dias (mm)", format=".2f"),
                    alt.Tooltip("Tendência Geral:N", title="Tendência Predominante"),
                    alt.Tooltip("Dias Projetados:Q", title="Dias Considerados")
                ]
            )
            .properties(
                height=max(220, len(df_resumo) * 38)
            )
        )

        st.altair_chart(chart_medias, use_container_width=True)

    with aba_grafico_temporal:
        st.caption("Evolução diária da precipitação estimada por mesorregião ao longo dos dias projetados.")
        chart_tempo = (
            alt.Chart(df_temporal)
            .mark_line(point=alt.OverlayMarkDef(filled=True, size=60))
            .encode(
                x=alt.X("data:T", title="Data da Projeção", axis=alt.Axis(format="%d/%m")),
                y=alt.Y("valor_medio_mm:Q", title="Precipitação Estimada (mm)"),
                color=alt.Color("mesoregiao:N", title="Mesorregião", scale=alt.Scale(scheme="category10")),
                tooltip=[
                    alt.Tooltip("mesoregiao:N", title="Mesorregião"),
                    alt.Tooltip("data:N", title="Data"),
                    alt.Tooltip("dia_semana:N", title="Dia da Semana"),
                    alt.Tooltip("categoria:N", title="Categoria APAC"),
                    alt.Tooltip("categoria_faixa:N", title="Faixa"),
                    alt.Tooltip("valor_medio_mm:Q", title="Valor Estimado (mm)", format=".1f")
                ]
            )
            .properties(height=320)
        )
        st.altair_chart(chart_tempo, use_container_width=True)

st.write("")

# =========================================================
# TABELA DETALHADA POR MESORREGIÃO
# =========================================================

with st.container(border=True):
    st.markdown("### 📋 Tabela de Tendências por Mesorregião")
    st.caption(
        "Apresenta a previsão diária classificada pela APAC e a média calculada para cada mesorregião."
    )

    st.dataframe(
        df_matriz,
        use_container_width=True,
        hide_index=True
    )

    st.write("")

    # Legenda oficial da APAC
    st.markdown("##### 🎨 Categorias Oficiais da APAC (24h)")
    colunas_legenda = st.columns(len(CATEGORIAS_INFO))
    for i, (cat_nome, cat_dados) in enumerate(CATEGORIAS_INFO.items()):
        with colunas_legenda[i]:
            cor_bg = cat_dados["cor_hex"]
            cor_texto = "#000000" if cor_bg in ["#D9D9D9", "#B7B7B7", "#FFFF00", "#9FC5E8"] else "#FFFFFF"
            st.markdown(
                f"""
                <div style="
                    background-color: {cor_bg};
                    color: {cor_texto};
                    padding: 8px 4px;
                    border-radius: 6px;
                    text-align: center;
                    font-size: 11px;
                    font-weight: 600;
                    margin-bottom: 4px;
                ">
                    {cat_nome}
                </div>
                <div style="text-align: center; font-size: 11px; color: gray;">
                    {cat_dados['faixa']}
                </div>
                """,
                unsafe_allow_html=True
            )

st.write("")

# =========================================================
# METODOLOGIA E OBSERVAÇÕES
# =========================================================

with st.expander("ℹ️ Metodologia de Cálculo das Médias"):
    st.markdown(
        """
        ### Como a média é calculada?
        O Painel da APAC classifica a precipitação esperada em faixas categóricas de 24 horas:
        - **Sem chuva:** `< 2 mm` (valor médio atribuído: `1.0 mm`)
        - **Fraca:** `2 a 10 mm` (valor médio atribuído: `6.0 mm`)
        - **Fraca a moderada:** `10 a 30 mm` (valor médio atribuído: `20.0 mm`)
        - **Moderada:** `30 a 50 mm` (valor médio atribuído: `40.0 mm`)
        - **Moderada a forte:** `50 a 100 mm` (valor médio atribuído: `75.0 mm`)
        - **Forte:** `> 100 mm` (valor médio atribuído: `100.0 mm`)

        A média diária de cada mesorregião é obtida pela média aritmética dos valores de cada um dos dias projetados:
        $$\\text{Média Mesorregião} = \\frac{1}{k} \\sum_{i=1}^{k} \\text{Precipitação Estimada}_i$$

        ### Observações Oficiais da APAC
        1. **Observação 1:** Projeção baseada em modelo numérico, atualizada diariamente conforme as novas execuções dos modelos.
        2. **Observação 2:** A tendência apresenta menor confiabilidade probabilística; recomenda-se aguardar os avisos oficiais e a previsão meteorológica de curto prazo da APAC.
        """
    )
