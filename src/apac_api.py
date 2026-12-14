import requests
import pandas as pd


BASE_URL = "https://api.apac.pe.gov.br/api.php"

JANELAS_PRECIPITACAO = {
    "1 hora": "1_hora",
    "3 horas": "3_horas",
    "6 horas": "6_horas",
    "12 horas": "12_horas",
    "24 horas": "24_horas",
    "48 horas": "48_horas",
    "72 horas": "72_horas",
    "96 horas": "96_horas",
    "120 horas": "120_horas",
}


def _para_float(valor, apenas_nao_negativo: bool = False):
    """Converte valores numéricos da API para float, retornando None quando ausentes."""
    if valor in (None, "", "-", "null"):
        return None
    try:
        numero = float(valor)
        if apenas_nao_negativo and numero < 0:
            return None
        return numero
    except (TypeError, ValueError):
        return None


def _requisitar_json(endpoint: str, timeout: int = 20):
    """Realiza requisição GET na API pública da APAC e retorna o JSON decodificado."""
    url = f"{BASE_URL}{endpoint}"
    resposta = requests.get(url, timeout=timeout)
    resposta.raise_for_status()
    return resposta.json()


def carregar_mapa_municipios() -> dict:
    """
    Consulta /municipio e retorna um dicionário:
    codigo_municipio -> {"nome": ..., "mesoregiao": ...}
    """
    dados = _requisitar_json("/municipio")
    mapa = {}
    for item in dados:
        codigo = item.get("codigo")
        if codigo is not None:
            mapa[int(codigo)] = {
                "nome": item.get("nome", ""),
                "mesoregiao": item.get("mesoregiao", "Não informada"),
            }
    return mapa


def carregar_precipitacao_acumulada() -> pd.DataFrame:
    """
    Consulta /precipitacao_acumulada e /municipio, retornando um DataFrame
    estruturado com as medições de chuva por estação e mesorregião.
    """
    registros = _requisitar_json("/precipitacao_acumulada")
    try:
        mapa_municipios = carregar_mapa_municipios()
    except requests.RequestException:
        mapa_municipios = {}

    linhas = []
    for item in registros:
        cod_mun = item.get("codigo_municipio")
        info_mun = mapa_municipios.get(int(cod_mun), {}) if cod_mun is not None else {}

        linha = {
            "municipio": item.get("municipio") or info_mun.get("nome") or "Desconhecido",
            "codigo_municipio": cod_mun,
            "mesoregiao": info_mun.get("mesoregiao", "Não informada"),
            "bacia": item.get("bacia") or "Não informada",
            "estacao": item.get("estacao") or "Sem nome",
            "codigo_estacao": item.get("codigo_estacao") or "",
            "latitude": _para_float(item.get("latitude")),
            "longitude": _para_float(item.get("longitude")),
            "data_hora_ultima_leitura": item.get("data_hora_ultima_leitura") or "",
        }

        for col in JANELAS_PRECIPITACAO.values():
            linha[col] = _para_float(item.get(col), apenas_nao_negativo=True)

        linhas.append(linha)

    df = pd.DataFrame(linhas)
    if not df.empty and "data_hora_ultima_leitura" in df.columns:
        df["data_leitura_dt"] = pd.to_datetime(
            df["data_hora_ultima_leitura"],
            errors="coerce"
        )
    return df


def carregar_alertas() -> list:
    """Consulta /alertas e retorna a lista de avisos meteorológicos."""
    dados = _requisitar_json("/alertas")
    return dados if isinstance(dados, list) else []
