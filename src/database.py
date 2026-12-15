"""
database.py: conexão e criação da estrutura do banco (PostgreSQL)
=================================================================
Responsabilidade única: abrir conexões e definir o esquema (tabelas e índices).
Não busca dados na API nem insere registros (isso é papel de api.py e carga.py).

Tabelas:
    deputados -> um registro por deputado (id, nome, partido, UF).
    despesas -> uma linha por documento de despesa da cota parlamentar.
        Observação importante: a API devolve `valorLiquido` com o sinal
        invertido. Guardamos o valor bruto em `valor_liquido` e usamos
        a coluna calculada `valor_efetivo` (= documento - glosa) nas análises.
    coletas -> controle de "o que já foi baixado" (deputado + ano), que permite interromper e retomar a coleta sem duplicar dados.

Funções:
    conectar() -> abre uma conexão (autocommit ligado; use em `with`).
    criar_tabelas(conn) -> cria tabelas e índices se ainda não existirem.
    recriar_tabelas(conn) -> APAGA tudo e recria do zero (útil em desenvolvimento, ou quando o esquema mudou).
"""
import psycopg

from src.config import obter_database_url

_DDL = """
CREATE TABLE IF NOT EXISTS deputados (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    sigla_partido TEXT,
    sigla_uf TEXT
);

CREATE TABLE IF NOT EXISTS despesas (
    id BIGSERIAL PRIMARY KEY,
    deputado_id INTEGER NOT NULL REFERENCES deputados (id),
    ano INTEGER,
    mes INTEGER,
    tipo_despesa TEXT,
    tipo_documento TEXT,
    data_documento DATE,
    valor_documento NUMERIC(14, 2),
    valor_glosa NUMERIC(14, 2),
    valor_liquido NUMERIC(14, 2),  
    valor_efetivo NUMERIC(14, 2)
        GENERATED ALWAYS AS (valor_documento - COALESCE(valor_glosa, 0)) STORED,
    nome_fornecedor TEXT,
    cnpj_cpf_fornecedor TEXT,
    cod_documento TEXT,
    url_documento TEXT
);

CREATE INDEX IF NOT EXISTS idx_despesas_deputado_ano ON despesas (deputado_id, ano);

CREATE TABLE IF NOT EXISTS coletas (
    deputado_id INTEGER REFERENCES deputados (id),
    ano INTEGER,
    PRIMARY KEY (deputado_id, ano)
);
"""


def conectar() -> psycopg.Connection:
    #Abre uma conexão com o Postgres. Com autocommit, cada `conn.transaction()` é real.
    return psycopg.connect(obter_database_url(), autocommit=True)


def criar_tabelas(conn: psycopg.Connection) -> None:
    #Cria o esquema, sem mexer em tabelas que já existem.
    conn.execute(_DDL)


def recriar_tabelas(conn: psycopg.Connection) -> None:
    #Apaga todas as tabelas do projeto e recria o esquema do zero.
    conn.execute("DROP TABLE IF EXISTS despesas, coletas, deputados CASCADE")
    criar_tabelas(conn)
