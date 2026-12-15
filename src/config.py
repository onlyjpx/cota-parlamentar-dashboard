"""
config.py: configurações centrais do projeto
=============================================
Único lugar onde ficam constantes e variáveis de ambiente. Os demais módulos
importam daqui, então ajustar um valor (ex.: pausa entre requisições) é mudar
uma linha só.

Conteúdo:
    RAIZ-> pasta raiz do projeto (calculada a partir deste arquivo)
    API_BASE_URL-> endereço base da API de Dados Abertos da Câmara
    ITENS_POR_PAGINA-> quantos registros pedir por página (máximo da API: 100)
    PAUSA_ENTRE_REQUISICOES→ espera (s) entre chamadas, pra não sobrecarregar a API
    TIMEOUT_REQUISICAO-> tempo limite (s) de cada chamada HTTP
    ANO_PADRAO-> ano coletado quando nenhum é informado na linha de comando

Funções:
    obter_database_url()-> lê DATABASE_URL do .env/ambiente; se não existir,
                            falha com uma mensagem clara em vez de um KeyError.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

API_BASE_URL = "https://dadosabertos.camara.leg.br/api/v2"
ITENS_POR_PAGINA = 100
PAUSA_ENTRE_REQUISICOES = 0.2
TIMEOUT_REQUISICAO = 30
ANO_PADRAO = 2025


def obter_database_url() -> str:
    #Devolve a URL de conexão do Postgres definida no .env (variável DATABASE_URL).
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "Variável DATABASE_URL não encontrada. Crie um arquivo .env na raiz do "
            "projeto (use o .env.example como modelo)."
        )
    return url
