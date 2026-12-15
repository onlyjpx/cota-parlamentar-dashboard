"""
api.py: comunicação com a API de Dados Abertos da Câmara dos Deputados
=======================================================================
Responsabilidade única: buscar dados na API e devolvê-los "crus" (listas de
dicionários, do jeito que a API entrega). Não conhece o banco de dados.

Funções:
    criar_sessao() -> sessão HTTP com retry automático para erros temporários (429, 5xx) e backoff crescente.
    buscar_paginado(sessao, url, ...) -> percorre todas as páginas de um endpoint e devolve todos os registros numa lista só.
    buscar_deputados(sessao) -> lista dos deputados em exercício.
    buscar_despesas(sessao, id, ano) -> despesas da cota parlamentar (CEAP) de um deputado em um ano.
"""
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import (
    API_BASE_URL,
    ITENS_POR_PAGINA,
    PAUSA_ENTRE_REQUISICOES,
    TIMEOUT_REQUISICAO,
)


def criar_sessao() -> requests.Session:
    """Cria uma sessão HTTP que tenta de novo sozinha em erros temporários."""
    sessao = requests.Session()
    retry = Retry(total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    sessao.mount("https://", HTTPAdapter(max_retries=retry))
    sessao.headers.update({"Accept": "application/json"})
    return sessao


def buscar_paginado(sessao: requests.Session, url: str, params: dict | None = None) -> list[dict]:
    """Segue os links de paginação da API até acabarem e devolve todos os registros."""
    params = {**(params or {}), "itens": ITENS_POR_PAGINA, "pagina": 1}
    registros: list[dict] = []

    while True:
        resposta = sessao.get(url, params=params, timeout=TIMEOUT_REQUISICAO)
        resposta.raise_for_status()
        corpo = resposta.json()
        registros.extend(corpo["dados"])

        if not any(link["rel"] == "next" for link in corpo.get("links", [])):
            return registros

        params["pagina"] += 1
        time.sleep(PAUSA_ENTRE_REQUISICOES)


def buscar_deputados(sessao: requests.Session) -> list[dict]:
    """Busca os deputados em exercício (id, nome, siglaPartido, siglaUf...)."""
    return buscar_paginado(sessao, f"{API_BASE_URL}/deputados")


def buscar_despesas(sessao: requests.Session, deputado_id: int, ano: int) -> list[dict]:
    """Busca todas as despesas da cota parlamentar de um deputado em um ano."""
    return buscar_paginado(
        sessao, f"{API_BASE_URL}/deputados/{deputado_id}/despesas", {"ano": ano}
    )
