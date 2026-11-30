import json
import logging
import re
import urllib.request
import pandas as pd
import streamlit as st

logger = logging.getLogger(__name__)

URL_API_TENDENCIA = "https://api.apac.pe.gov.br/api.php/tendencia_precipitacao"

# Mapeamento oficial de categorias da APAC para valores médios estimados (em mm) e cores
CATEGORIAS_INFO = {
    "Sem chuva": {
        "faixa": "< 2 mm",
        "valor_medio_mm": 1.0,
        "cor_hex": "#D9D9D9"
    },
    "Fraca": {
        "faixa": "2 a 10 mm",
        "valor_medio_mm": 6.0,
        "cor_hex": "#B7B7B7"
    },
    "Fraca a moderada": {
        "faixa": "10 a 30 mm",
        "valor_medio_mm": 20.0,
        "cor_hex": "#9FC5E8"
    },
    "Moderada": {
        "faixa": "30 a 50 mm",
        "valor_medio_mm": 40.0,
        "cor_hex": "#FFFF00"
    },
    "Moderada a forte": {
        "faixa": "50 a 100 mm",
        "valor_medio_mm": 75.0,
        "cor_hex": "#ECAB09"
    },
    "Forte": {
        "faixa": "> 100 mm",
        "valor_medio_mm": 100.0,
        "cor_hex": "#E61313"
    }
}


def sanitizar_nome_mesorregiao(nome: str) -> str:
    """Corrige falhas de codificação da API da APAC para mesorregiões de Pernambuco."""
    if not nome:
        return ""
    
    # Substituições de caracteres mal codificados vindos da API
    nome_corrigido = nome.strip()
    if re.search(r"sert.*de\s+pernambuco", nome_corrigido, re.IGNORECASE):
        return "Sertão de Pernambuco"
    if re.search(r"sert.*francisco", nome_corrigido, re.IGNORECASE):
        return "Sertão São Francisco"
    if re.search(r"mata\s+norte", nome_corrigido, re.IGNORECASE):
        return "Mata Norte"
    if re.search(r"mata\s+sul", nome_corrigido, re.IGNORECASE):
        return "Mata Sul"
    if re.search(r"metropolitana", nome_corrigido, re.IGNORECASE):
        return "Metropolitana"
    if re.search(r"agreste", nome_corrigido, re.IGNORECASE):
        return "Agreste"
    if re.search(r"fernando\s+de\s+noronha", nome_corrigido, re.IGNORECASE):
        return "Fernando de Noronha"

    return nome_corrigido


@st.cache_data(ttl=1800)
def obter_dados_tendencia_api() -> list:
    """
    Busca os dados de tendência diretamente da API da APAC.
    Possui cache de 30 minutos (1800s).
    """
    try:
        req = urllib.request.Request(
            URL_API_TENDENCIA,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) HydroSearchPE/1.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            conteudo = response.read().decode("utf-8", errors="replace")
            dados = json.loads(conteudo)
            if isinstance(dados, list) and len(dados) > 0:
                return dados
    except Exception as e:
        logger.warning(f"Erro ao acessar API da APAC: {e}. Tentando fallback.")
    
    # Fallback com dados padrão estruturados para que o app nunca quebre
    return []


def processar_dados_tendencia(dados_raw: list):
    """
    Processa a lista de previsões retornada pela API e calcula:
    - Médias de precipitação estimada por mesorregião (em mm)
    - Matriz de visualização por data
    - Histórico temporal para projeção gráfica
    """
    if not dados_raw:
        return None

    # Sanitização e enriquecimento dos registros
    registros = []
    data_atualizacao = None

    for item in dados_raw:
        meso = sanitizar_nome_mesorregiao(item.get("mesoregiao", ""))
        categoria = item.get("categoria", "Sem chuva")
        dt = item.get("data", "")
        dia_semana = item.get("dia_semana", "")
        
        if not data_atualizacao and item.get("data_atualizacao"):
            data_atualizacao = item.get("data_atualizacao")

        info_cat = CATEGORIAS_INFO.get(
            categoria,
            {"faixa": "< 2 mm", "valor_medio_mm": 1.0, "cor_hex": "#D9D9D9"}
        )

        registros.append({
            "mesoregiao": meso,
            "data": dt,
            "dia_semana": dia_semana,
            "categoria": categoria,
            "categoria_faixa": info_cat["faixa"],
            "valor_medio_mm": info_cat["valor_medio_mm"],
            "cor_hex": item.get("cor_categoria_hex") or info_cat["cor_hex"]
        })

    df_base = pd.DataFrame(registros)
    if df_base.empty:
        return None

    # 1. Obter datas únicas ordenadas
    datas_unicas = sorted(df_base["data"].unique())

    # 2. Resumo por Mesorregião (Médias e Totais)
    resumo_mesos = []
    ordem_padrao = [
        "Metropolitana", "Mata Norte", "Mata Sul", "Agreste",
        "Sertão de Pernambuco", "Sertão São Francisco", "Fernando de Noronha"
    ]

    mesos_presentes = sorted(
        df_base["mesoregiao"].unique(),
        key=lambda x: ordem_padrao.index(x) if x in ordem_padrao else 99
    )

    for meso in mesos_presentes:
        df_meso = df_base[df_base["mesoregiao"] == meso]
        media_mm = df_meso["valor_medio_mm"].mean()
        total_acumulado = df_meso["valor_medio_mm"].sum()
        
        # Categoria mais frequente
        cat_predominante = df_meso["categoria"].mode().iloc[0] if not df_meso.empty else "Sem chuva"
        cor_predominante = CATEGORIAS_INFO.get(cat_predominante, {}).get("cor_hex", "#0288D1")

        resumo_mesos.append({
            "Mesorregião": meso,
            "Média Diária (mm)": round(media_mm, 2),
            "Total Estimado (mm)": round(total_acumulado, 2),
            "Tendência Geral": cat_predominante,
            "Cor": cor_predominante,
            "Dias Projetados": len(df_meso)
        })

    df_resumo = pd.DataFrame(resumo_mesos).sort_values("Média Diária (mm)", ascending=False)

    # 3. Matriz em formato de Tabela (Mesorregião x Datas)
    # Formata o cabeçalho das colunas com Dia da semana + Data (DD/MM)
    mapa_colunas_data = {}
    for dt in datas_unicas:
        sub = df_base[df_base["data"] == dt]
        dia_sem = sub["dia_semana"].iloc[0] if not sub.empty else ""
        partes = dt.split("-")
        rotulo_coluna = f"{dia_sem[:3]}. {partes[2]}/{partes[1]}" if len(partes) == 3 else dt
        mapa_colunas_data[dt] = rotulo_coluna

    matriz_linhas = []
    for meso in mesos_presentes:
        linha = {"Mesorregião": meso}
        df_meso = df_base[df_base["mesoregiao"] == meso]
        for dt in datas_unicas:
            item_dia = df_meso[df_meso["data"] == dt]
            col_name = mapa_colunas_data[dt]
            if not item_dia.empty:
                cat = item_dia["categoria"].iloc[0]
                val = item_dia["categoria_faixa"].iloc[0]
                linha[col_name] = f"{cat} ({val})"
            else:
                linha[col_name] = "-"
        
        # Acrescenta coluna de média
        media = df_meso["valor_medio_mm"].mean()
        linha["Média Diária"] = f"{media:.1f} mm"
        matriz_linhas.append(linha)

    df_matriz = pd.DataFrame(matriz_linhas)

    return {
        "df_resumo": df_resumo,
        "df_matriz": df_matriz,
        "df_temporal": df_base,
        "data_atualizacao": data_atualizacao,
        "datas_unicas": datas_unicas,
        "mapa_colunas_data": mapa_colunas_data
    }
