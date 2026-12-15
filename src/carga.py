"""
carga.py: preenchimento do banco com os dados vindos da API
============================================================
Responsabilidade única: transformar os registros crus da API em linhas e gravá-los
no Postgres. Não faz requisições HTTP (api.py) nem define tabelas (database.py).

Funções:
    salvar_deputados(conn, deputados) -> insere/atualiza os deputados (upsert: rodar de novo não duplica).
    ja_coletado(conn, deputado_id, ano) -> True se esse deputado/ano já foi baixado antes (permite retomar).
    salvar_despesas(conn, deputado_id, ano, desp.) -> grava as despesas e marca o deputado/ano como coletado, tudo na
    mesma transação (ou salva tudo, ou nada).
    _linha_despesa(deputado_id, despesa) -> (interna) converte um dicionário da API na tupla na ordem das colunas.
"""
import psycopg

# Ordem das colunas do INSERT; precisa bater com a tupla devolvida por _linha_despesa.
_COLUNAS_DESPESA = (
    "deputado_id", "ano", "mes", "tipo_despesa", "tipo_documento", "data_documento",
    "valor_documento", "valor_glosa", "valor_liquido", "nome_fornecedor",
    "cnpj_cpf_fornecedor", "cod_documento", "url_documento",
)
_INSERT_DESPESA = (
    f"INSERT INTO despesas ({', '.join(_COLUNAS_DESPESA)}) "
    f"VALUES ({', '.join(['%s'] * len(_COLUNAS_DESPESA))})"
)


def _linha_despesa(deputado_id: int, despesa: dict) -> tuple:
    """Converte uma despesa no formato da API na tupla esperada pelo INSERT."""
    return (
        deputado_id,
        despesa.get("ano"),
        despesa.get("mes"),
        despesa.get("tipoDespesa"),
        despesa.get("tipoDocumento"),
        despesa.get("dataDocumento") or None,  # string vazia vira NULL
        despesa.get("valorDocumento"),
        despesa.get("valorGlosa"),
        despesa.get("valorLiquido"),
        despesa.get("nomeFornecedor"),
        despesa.get("cnpjCpfFornecedor"),
        despesa.get("codDocumento"),
        despesa.get("urlDocumento") or None,
    )


def salvar_deputados(conn: psycopg.Connection, deputados: list[dict]) -> int:
    """Insere os deputados; se o id já existir, atualiza nome, partido e UF."""
    linhas = [(d["id"], d["nome"], d["siglaPartido"], d["siglaUf"]) for d in deputados]
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO deputados (id, nome, sigla_partido, sigla_uf)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                nome = EXCLUDED.nome,
                sigla_partido = EXCLUDED.sigla_partido,
                sigla_uf = EXCLUDED.sigla_uf
            """,
            linhas,
        )
    return len(linhas)


def ja_coletado(conn: psycopg.Connection, deputado_id: int, ano: int) -> bool:
    """Informa se as despesas desse deputado nesse ano já foram baixadas."""
    achou = conn.execute(
        "SELECT 1 FROM coletas WHERE deputado_id = %s AND ano = %s", (deputado_id, ano)
    ).fetchone()
    return achou is not None


def salvar_despesas(
    conn: psycopg.Connection, deputado_id: int, ano: int, despesas: list[dict]
) -> int:
    """Grava as despesas e registra a coleta numa única transação. Devolve quantas gravou."""
    linhas = [_linha_despesa(deputado_id, d) for d in despesas]

    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(_INSERT_DESPESA, linhas)
        cur.execute(
            "INSERT INTO coletas (deputado_id, ano) VALUES (%s, %s)", (deputado_id, ano)
        )
    return len(linhas)
