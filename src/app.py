import re
import altair as alt
import pandas as pd
import streamlit as st

from extractor import extrair_boletins
from indexer import Indexador
from rainfall_view import renderizar_tela_chuvas
from searcher import Buscador


# =========================================================
# CONFIGURAÇÃO DA PÁGINA
# =========================================================

st.set_page_config(
    page_title="HydroSearchPE",
    layout="centered"
)


# =========================================================
# NAVBAR FIXA
# =========================================================

st.markdown(
    """
    <style>
    [data-testid="stHeader"] {
        background: transparent !important;
        height: 32px;
        z-index: 999;
    }

    [data-testid="stToolbar"] {
        top: 12px;
    }

    .hydro-navbar {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        height: 64px;
        z-index: 1000;
        display: flex;
        align-items: center;
        padding: 0 2rem;
        background: transparent;
        color: inherit;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.16);
        font-size: 1.35rem;
        font-weight: 700;
        letter-spacing: 0.01em;
    }

    .hydro-navbar::before {
        content: "";
        position: absolute;
        inset: 0;
        z-index: -1;
        background: currentColor;
        filter: grayscale(1) contrast(1000%) invert(1);
    }

    [data-testid="stAppViewContainer"] {
        padding-top: 64px;
    }

    [data-testid="stMainBlockContainer"] {
        padding-top: 5.5rem !important;
    }
    </style>
    <div class="hydro-navbar">HydroSearchPE</div>
    """,
    unsafe_allow_html=True
)


# =========================================================
# NAVEGAÇÃO ENTRE TELAS
# =========================================================

if "tela_atual" not in st.session_state:
    st.session_state["tela_atual"] = "Busca nos Boletins"

col_nav1, col_nav2 = st.columns(2)
with col_nav1:
    if st.button(
        "Busca nos Boletins",
        type="primary" if st.session_state["tela_atual"] == "Busca nos Boletins" else "secondary",
        width="stretch",
    ):
        st.session_state["tela_atual"] = "Busca nos Boletins"
        st.rerun()
with col_nav2:
    if st.button(
        "Áreas Afetadas por Chuva",
        type="primary" if st.session_state["tela_atual"] == "Áreas Afetadas por Chuva" else "secondary",
        width="stretch",
    ):
        st.session_state["tela_atual"] = "Áreas Afetadas por Chuva"
        st.rerun()

if st.session_state["tela_atual"] == "Áreas Afetadas por Chuva":
    renderizar_tela_chuvas()
    st.stop()


# =========================================================
# INICIALIZAÇÃO DO SISTEMA
# =========================================================

@st.cache_resource
def inicializar_sistema():

    indexador = Indexador()

    boletins = extrair_boletins()

    for doc_id, boletim in enumerate(
        boletins,
        start=1
    ):

        indexador.adicionar_documento(
            doc_id=doc_id,
            texto=boletim["texto"],
            titulo=boletim["titulo"],
            arquivo=boletim["arquivo"]
        )

        boletim["doc_id"] = doc_id

    buscador = Buscador(indexador)

    return indexador, buscador, boletins


indexador, buscador, boletins = inicializar_sistema()


# =========================================================
# FUNÇÃO PARA ENCONTRAR UM TRECHO RELEVANTE
# =========================================================

def obter_trecho(texto, termo, tamanho=280):

    if not texto:
        return ""

    texto = " ".join(
        texto.split()
    )

    correspondencia = re.search(
        re.escape(termo),
        texto,
        re.IGNORECASE
    )

    if not correspondencia:

        if len(texto) > tamanho:
            return texto[:tamanho] + "..."

        return texto

    inicio = max(
        0,
        correspondencia.start() - 120
    )

    fim = min(
        len(texto),
        correspondencia.end() + 160
    )

    trecho = texto[inicio:fim]

    if inicio > 0:
        trecho = "... " + trecho

    if fim < len(texto):
        trecho += " ..."

    return trecho


# =========================================================
# CABEÇALHO
# =========================================================

st.caption(
    "Motor de Recuperação de Informação "
    "para boletins da APAC (Agência Pernambucana de Águas e Clima)"
)

st.write("")


# =========================================================
# ESTATÍSTICAS DO CORPUS
# =========================================================

total_docs, total_termos = (
    indexador.obter_estatisticas()
)

col1, col2 = st.columns(2)

with col1:
    st.metric(
        "Documentos Indexados",
        total_docs
    )

with col2:
    st.metric(
        "Vocabulário Único",
        f"{total_termos:,}".replace(",", ".")
    )

st.write("")


# =========================================================
# CAMPO DE BUSCA E SUGESTÕES RÁPIDAS
# =========================================================

if "input_busca" not in st.session_state:
    st.session_state["input_busca"] = ""


def definir_termo_busca(termo_sugerido):
    st.session_state["input_busca"] = termo_sugerido


consulta = st.text_input(
    "Pesquisar nos boletins",
    key="input_busca",
    placeholder="Digite uma palavra, por exemplo: chuva, alerta, rio, nivel, reservatorios...",
    label_visibility="visible"
)

st.caption("Sugestões para teste rápido:")
col_sugs = st.columns(6)
sugestoes_exemplo = ["chuva", "alerta", "rio", "reservatorios", "nivel", "cemaden"]

for i, sugestao in enumerate(sugestoes_exemplo):
    with col_sugs[i]:
        st.button(
            sugestao,
            key=f"sug_{sugestao}",
            on_click=definir_termo_busca,
            args=(sugestao,),
            use_container_width=True
        )

st.write("")


# =========================================================
# RESULTADOS DA BUSCA OU PANORAMA DO ACERVO
# =========================================================

resultados = []

if consulta.strip():

    resultados = buscador.buscar(
        consulta
    )

    if not resultados:

        st.warning(
            f'Nenhum documento encontrado para "{consulta}". '
            "Tente outra palavra-chave (ex: chuva, alerta, rio, nivel)."
        )

    else:

        termo = resultados[0]["termo"]

        st.subheader(
            f'Resultados para "{termo}"'
        )

        st.caption(
            f"{len(resultados)} documento(s) encontrado(s), "
            "ordenado(s) por relevância calculada via TF-IDF."
        )

        with st.container(border=True):

            st.markdown("### Ranqueamento de Relevância dos Documentos (TF-IDF)")
            st.caption(
                "Comparação dos boletins recuperados segundo a pontuação do modelo TF-IDF."
            )

            score_max = max(r["score"] for r in resultados)
            score_medio = sum(r["score"] for r in resultados) / len(resultados)
            idf_termo = resultados[0]["idf"]
            melhor_doc_id = resultados[0]["doc_id"]
            melhor_meta = indexador.obter_metadados(melhor_doc_id)
            melhor_titulo = melhor_meta.get("titulo", f"Doc {melhor_doc_id}")

            m1, m2, m3, m4 = st.columns(4)
            with m1:
                st.metric("Top 1", f"Doc #{melhor_doc_id}", help=melhor_titulo)
            with m2:
                st.metric("Score Máx.", f"{score_max:.5f}")
            with m3:
                st.metric("Score Médio", f"{score_medio:.5f}")
            with m4:
                st.metric(
                    "IDF do Termo",
                    f"{idf_termo:.4f}",
                    help="Frequência Inversa do Documento: mede o poder discriminativo do termo no acervo."
                )

            st.write("")

            dados_grafico = []
            for posicao, r in enumerate(resultados, start=1):
                meta = indexador.obter_metadados(r["doc_id"])
                titulo_orig = meta.get("titulo", f"Doc {r['doc_id']}")
                titulo_curto = (
                    (titulo_orig[:30] + "...")
                    if len(titulo_orig) > 30
                    else titulo_orig
                )
                rotulo = f"#{posicao} {titulo_curto}"

                dados_grafico.append({
                    "Posição": posicao,
                    "Documento": rotulo,
                    "Título Completo": titulo_orig,
                    "Score TF-IDF": r["score"],
                    "TF": r["tf"],
                    "IDF": r["idf"],
                    "Ocorrências": r["frequencia"],
                    "Tokens do Documento": r["tamanho_doc"],
                    "Arquivo": meta.get("arquivo", "")
                })

            df_res = pd.DataFrame(dados_grafico)

            if len(df_res) > 5:
                opcoes_vis = ["Top 5", "Top 10", "Todos os Resultados"]
                if len(df_res) < 10:
                    opcoes_vis = ["Top 5", "Todos os Resultados"]

                idx_def = 1 if "Top 10" in opcoes_vis else 0

                escolha_qtd = st.radio(
                    "Exibir no gráfico:",
                    opcoes_vis,
                    index=idx_def,
                    horizontal=True
                )

                if escolha_qtd == "Top 5":
                    df_plot = df_res.head(5)
                elif escolha_qtd == "Top 10":
                    df_plot = df_res.head(10)
                else:
                    df_plot = df_res
            else:
                df_plot = df_res

            tab_rank, tab_comp = st.tabs([
                "Ranking TF-IDF",
                "Frequência x Tamanho do Documento"
            ])

            with tab_rank:
                chart_relevancia = (
                    alt.Chart(df_plot)
                    .mark_bar(cornerRadiusEnd=5, color="#0288D1")
                    .encode(
                        x=alt.X(
                            "Score TF-IDF:Q",
                            title="Score de Relevância (TF-IDF)",
                            axis=alt.Axis(format=".4f", grid=True)
                        ),
                        y=alt.Y(
                            "Documento:N",
                            sort="-x",
                            title="Ranking e Boletim"
                        ),
                        tooltip=[
                            alt.Tooltip("Posição:Q", title="Ranking"),
                            alt.Tooltip("Título Completo:N", title="Documento"),
                            alt.Tooltip("Score TF-IDF:Q", title="Score TF-IDF", format=".6f"),
                            alt.Tooltip("Ocorrências:Q", title="Ocorrências f(t,d)"),
                            alt.Tooltip("Tokens do Documento:Q", title="Total de tokens |d|"),
                            alt.Tooltip("TF:Q", title="TF", format=".6f"),
                            alt.Tooltip("IDF:Q", title="IDF", format=".4f"),
                            alt.Tooltip("Arquivo:N", title="Arquivo")
                        ]
                    )
                    .properties(
                        height=max(180, len(df_plot) * 34)
                    )
                )

                st.altair_chart(chart_relevancia, width="stretch")

            with tab_comp:
                st.caption(
                    "Relação entre o total de tokens do boletim e o número de ocorrências do termo. "
                    "Como o TF divide as ocorrências pelo tamanho do documento, boletins menores podem alcançar scores mais altos."
                )
                chart_dispersao_busca = (
                    alt.Chart(df_res)
                    .mark_circle(size=120, opacity=0.85)
                    .encode(
                        x=alt.X(
                            "Tokens do Documento:Q",
                            title="Total de tokens válidos no boletim |d|",
                            axis=alt.Axis(grid=True)
                        ),
                        y=alt.Y(
                            "Ocorrências:Q",
                            title="Ocorrências do termo f(t,d)",
                            axis=alt.Axis(tickMinStep=1, grid=True)
                        ),
                        color=alt.Color(
                            "Score TF-IDF:Q",
                            title="Score TF-IDF",
                            scale=alt.Scale(scheme="blues")
                        ),
                        tooltip=[
                            alt.Tooltip("Posição:Q", title="Ranking"),
                            alt.Tooltip("Título Completo:N", title="Documento"),
                            alt.Tooltip("Ocorrências:Q", title="Ocorrências f(t,d)"),
                            alt.Tooltip("Tokens do Documento:Q", title="Total de tokens |d|"),
                            alt.Tooltip("TF:Q", title="TF", format=".6f"),
                            alt.Tooltip("Score TF-IDF:Q", title="Score TF-IDF", format=".6f")
                        ]
                    )
                    .properties(height=280)
                )

                st.altair_chart(chart_dispersao_busca, width="stretch")

        st.write("")

        for posicao, resultado in enumerate(
            resultados,
            start=1
        ):

            doc_id = resultado["doc_id"]
            texto = resultado["texto"]
            score = resultado["score"]

            metadados = indexador.obter_metadados(doc_id)
            titulo = metadados.get("titulo", "Documento sem título")
            arquivo = metadados.get("arquivo", "")

            with st.container(border=True):

                st.markdown(f"### {posicao}. {titulo}")

                st.caption(f"Arquivo: {arquivo}")

                st.write(
                    f"**Relevância (TF-IDF):** `{score:.6f}` "
                    f"(Ocorrências: `{resultado['frequencia']}` | "
                    f"Tokens no doc: `{resultado['tamanho_doc']}` | "
                    f"TF: `{resultado['tf']:.6f}` | IDF: `{resultado['idf']:.4f}`)"
                )

                trecho = obter_trecho(texto, termo)
                st.write(trecho)

                caminho_pdf = None
                for boletim in boletins:
                    if boletim["doc_id"] == doc_id:
                        caminho_pdf = boletim.get("caminho")
                        break

                if caminho_pdf:
                    try:
                        with open(caminho_pdf, "rb") as arquivo_pdf:
                            dados_pdf = arquivo_pdf.read()

                        st.download_button(
                            label="Abrir / baixar PDF",
                            data=dados_pdf,
                            file_name=arquivo,
                            mime="application/pdf",
                            key=f"pdf_{doc_id}"
                        )

                    except Exception:
                        st.caption("PDF não disponível para visualização.")

            st.write("")

else:

    # =====================================================
    # PANORAMA GERAL DO ACERVO (GRÁFICOS DA BASE INDEXADA)
    # =====================================================
    with st.container(border=True):

        st.markdown("### Panorama do Acervo da APAC")
        st.caption(
            "Estatísticas extraídas do índice invertido dos boletins da APAC. "
            "Pesquise uma palavra acima para visualizar o ranqueamento por TF-IDF."
        )

        if total_docs == 0:
            st.info(
                "Nenhum boletim PDF encontrado nas pastas de dados. "
                "Execute o crawler para baixar os boletins da APAC."
            )
        else:
            tab_idf, tab_termos, tab_extensao, tab_categorias = st.tabs([
                "Cobertura e IDF dos Termos",
                "Termos Mais Frequentes",
                "Extensão dos Boletins",
                "Categorias dos Boletins"
            ])

            with tab_idf:
                st.markdown("#### Poder Discriminativo (IDF) x Cobertura nos Boletins")
                st.caption(
                    "Relação entre o percentual de boletins em que cada termo aparece, o total de ocorrências "
                    "e seu peso IDF. Termos presentes em poucos boletins recebem IDF maior e têm maior poder "
                    "para diferenciar documentos na busca."
                )

                stats_termos = indexador.obter_estatisticas_termos(n=20, min_len=3)
                if not stats_termos:
                    st.info("Não há termos suficientes para exibir a análise de IDF.")
                else:
                    df_idf = pd.DataFrame(stats_termos)

                    base_idf = alt.Chart(df_idf).encode(
                        x=alt.X(
                            "cobertura_pct:Q",
                            title="Cobertura no acervo (% de boletins com o termo)",
                            scale=alt.Scale(domain=[0, 105]),
                            axis=alt.Axis(grid=True)
                        ),
                        y=alt.Y(
                            "ocorrencias:Q",
                            title="Ocorrências totais no acervo",
                            axis=alt.Axis(grid=True)
                        )
                    )

                    pontos_idf = base_idf.mark_circle(size=120, opacity=0.85).encode(
                        color=alt.Color(
                            "idf:Q",
                            title="IDF",
                            scale=alt.Scale(scheme="tealblues")
                        ),
                        tooltip=[
                            alt.Tooltip("termo:N", title="Termo"),
                            alt.Tooltip("docs_com_termo:Q", title="Boletins com o termo (nt)"),
                            alt.Tooltip("cobertura_pct:Q", title="Cobertura (%)", format=".1f"),
                            alt.Tooltip("ocorrencias:Q", title="Ocorrências totais"),
                            alt.Tooltip("idf:Q", title="IDF ln(N/nt)", format=".4f")
                        ]
                    )

                    rotulos_idf = base_idf.mark_text(
                        align="center",
                        baseline="bottom",
                        dy=-8,
                        fontSize=11
                    ).encode(
                        text="termo:N"
                    )

                    st.altair_chart((pontos_idf + rotulos_idf).properties(height=360), width="stretch")

            with tab_termos:
                st.markdown("#### Top 10 Termos Mais Recorrentes")
                st.caption(
                    "Frequência acumulada das palavras nos boletins após tokenização e remoção de stopwords."
                )

                termos_frequentes = indexador.obter_termos_mais_frequentes(n=10, min_len=3)
                df_termos = pd.DataFrame(
                    termos_frequentes,
                    columns=["Termo", "Ocorrências"]
                )

                chart_termos = (
                    alt.Chart(df_termos)
                    .mark_bar(cornerRadiusEnd=5, color="#00897B")
                    .encode(
                        x=alt.X(
                            "Ocorrências:Q",
                            title="Ocorrências no Acervo",
                            axis=alt.Axis(grid=True)
                        ),
                        y=alt.Y(
                            "Termo:N",
                            sort="-x",
                            title="Termo Indexado"
                        ),
                        tooltip=[
                            alt.Tooltip("Termo:N", title="Termo"),
                            alt.Tooltip("Ocorrências:Q", title="Total de Ocorrências")
                        ]
                    )
                    .properties(height=320)
                )

                st.altair_chart(chart_termos, width="stretch")

            with tab_extensao:
                st.markdown("#### Extensão dos Boletins (Tokens Válidos por Documento)")
                st.caption(
                    "Quantidade de tokens válidos (|d|) dos maiores boletins indexados. "
                    "Esse valor é o denominador no cálculo do TF para evitar que documentos longos dominem o ranking."
                )

                stats_docs = indexador.obter_estatisticas_documentos(n=15)
                if not stats_docs:
                    st.info("Não há documentos disponíveis para exibir a extensão em tokens.")
                else:
                    for item in stats_docs:
                        titulo_doc = item["titulo"]
                        item["documento_curto"] = (
                            titulo_doc[:32] + "..." if len(titulo_doc) > 32 else titulo_doc
                        )

                    df_docs = pd.DataFrame(stats_docs)

                    chart_docs = (
                        alt.Chart(df_docs)
                        .mark_bar(cornerRadiusEnd=5, color="#1E88E5")
                        .encode(
                            x=alt.X(
                                "total_tokens:Q",
                                title="Total de tokens válidos |d|",
                                axis=alt.Axis(grid=True)
                            ),
                            y=alt.Y(
                                "documento_curto:N",
                                sort="-x",
                                title="Boletim"
                            ),
                            tooltip=[
                                alt.Tooltip("titulo:N", title="Boletim"),
                                alt.Tooltip("total_tokens:Q", title="Tokens válidos |d|"),
                                alt.Tooltip("termos_unicos:Q", title="Termos únicos"),
                                alt.Tooltip("arquivo:N", title="Arquivo")
                            ]
                        )
                        .properties(height=max(220, len(df_docs) * 28))
                    )

                    st.altair_chart(chart_docs, width="stretch")

            with tab_categorias:
                st.markdown("#### Distribuição de Boletins por Categoria")
                st.caption("Classificação dos documentos catalogados da APAC no acervo.")

                dist_cat = indexador.obter_distribuicao_categorias()
                df_cat = pd.DataFrame(
                    list(dist_cat.items()),
                    columns=["Categoria", "Quantidade"]
                ).sort_values("Quantidade", ascending=False)

                chart_cat = (
                    alt.Chart(df_cat)
                    .mark_bar(cornerRadiusEnd=5, color="#3949AB")
                    .encode(
                        x=alt.X(
                            "Quantidade:Q",
                            title="Quantidade de Documentos",
                            axis=alt.Axis(tickMinStep=1, grid=True)
                        ),
                        y=alt.Y(
                            "Categoria:N",
                            sort="-x",
                            title="Tipo de Boletim"
                        ),
                        tooltip=[
                            alt.Tooltip("Categoria:N", title="Categoria"),
                            alt.Tooltip("Quantidade:Q", title="Documentos")
                        ]
                    )
                    .properties(height=260)
                )

                st.altair_chart(chart_cat, width="stretch")

    st.write("")


# =========================================================
# SEÇÃO EXPLICATIVA DA FÓRMULA PRINCIPAL (TF-IDF)
# =========================================================

with st.container(border=True):

    st.markdown("### Fórmula Principal: Ranqueamento por TF-IDF")

    st.write(
        "O motor de busca ordena os boletins utilizando o modelo **TF-IDF** "
        "(Term Frequency - Inverse Document Frequency), que combina a frequência "
        "local do termo no documento com sua raridade em todo o acervo."
    )

    col_tf, col_idf, col_score = st.columns(3)

    with col_tf:
        st.markdown("**1. Frequência do Termo (TF)**")
        st.latex(r"\text{TF}(t, d) = \frac{f(t, d)}{|d|}")
        st.caption(
            "Divide o número de ocorrências f(t, d) do termo t no boletim d pelo total de "
            "tokens válidos |d| desse boletim, normalizando textos curtos e longos."
        )

    with col_idf:
        st.markdown("**2. Frequência Inversa (IDF)**")
        st.latex(r"\text{IDF}(t) = \ln\left(\frac{N}{n_t}\right)")
        st.caption(
            "Mede o poder discriminativo do termo no acervo: N é o total de boletins "
            "indexados e n_t é a quantidade de boletins que contêm o termo t."
        )

    with col_score:
        st.markdown("**3. Score Final (TF-IDF)**")
        st.latex(r"\text{Score}(t, d) = \text{TF}(t, d) \times \text{IDF}(t)")
        st.caption(
            "Multiplica a representatividade local (TF) pela especificidade global (IDF). "
            "Boletins com maior pontuação aparecem primeiro no ranking."
        )

    if resultados:
        topo = resultados[0]
        meta_topo = indexador.obter_metadados(topo["doc_id"])
        titulo_topo = meta_topo.get("titulo", f"Doc {topo['doc_id']}")
        docs_com_termo = len(indexador.obter_documentos_termo(topo["termo"]))

        st.divider()
        st.markdown(f"**Aplicação prática no Top 1 da busca atual ({titulo_topo}):**")
        st.latex(
            rf"\text{{TF}} = \frac{{{topo['frequencia']}}}{{{topo['tamanho_doc']}}} = {topo['tf']:.6f}"
            rf"\quad;\quad"
            rf"\text{{IDF}} = \ln\left(\frac{{{total_docs}}}{{{docs_com_termo}}}\right) = {topo['idf']:.4f}"
            rf"\quad\Rightarrow\quad"
            rf"\text{{Score}} = {topo['score']:.6f}"
        )

st.write("")


# =========================================================
# DOCUMENTOS INDEXADOS
# =========================================================

with st.expander("Documentos indexados"):

    if not boletins:
        st.caption("Nenhum documento indexado no momento.")
    else:
        for boletim in boletins:
            st.write(f"**{boletim['titulo']}**")
            st.caption(boletim["arquivo"])


# =========================================================
# SOBRE O SISTEMA
# =========================================================

with st.expander("Sobre o sistema"):

    st.markdown(
        """
        O **HydroSearchPE** é um protótipo de
        Recuperação de Informação desenvolvido
        utilizando documentos públicos da APAC.

        **Etapas do sistema:**

        1. Coleta dos boletins;
        2. Extração do texto dos PDFs;
        3. Pré-processamento;
        4. Tokenização;
        5. Remoção de stop words;
        6. Construção do índice invertido;
        7. Cálculo de TF-IDF;
        8. Ranking dos documentos por relevância e visualização em gráfico.

        Atualmente, a busca utiliza uma palavra por vez.
        """
    )
