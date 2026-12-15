"""
consultas.py: leituras (SQL) usadas pela interface
===================================================
Responsabilidade única: fazer perguntas ao banco e devolver listas de dicionários
simples (valores numéricos já como float). Só lê; nunca grava. A interface
(app.py) não escreve SQL: ela chama as funções daqui.

Todos os valores em reais usam a coluna `valor_efetivo` (documento - glosa), e não
o `valor_liquido` bruto da API, que vem com o sinal invertido.

Funções públicas:
    listar_anos()-> anos que têm despesas no banco (mais recente primeiro).
    ranking_deputados(ano, maiores, limite) -> deputados ordenados pelo gasto total no ano
    (maiores=True: do maior ao menor; False: do menor ao maior).
    buscar_deputados_por_nome(termo, ano)-> deputados cujo nome contém o termo (ignora acento e maiúsculas),
    já com o gasto total no ano.
    resumo_deputado(deputado_id, ano)-> total gasto e nº de documentos de um deputado.
    gastos_por_categoria(deputado_id, ano)-> "com o que foi gasto": total por tipo de despesa.
    maiores_despesas(deputado_id, ano, n)-> as n maiores notas, com fornecedor, data e link do documento.
    gasto_mensal(deputado_id, ano)-> total gasto em cada mês.

Funções internas:
    _consultar(sql, params)-> abre conexão, executa e devolve a lista de dicionários.
    _normalizar(texto)-> minúsculas e sem acentos, para a busca por nome.
"""
import unicodedata

from psycopg.rows import dict_row

from src.database import conectar

# Base comum do ranking e da busca por nome: total gasto por deputado em um ano.
_SQL_TOTAIS_POR_DEPUTADO = """
    SELECT d.id, d.nome, d.sigla_partido, d.sigla_uf,
           COALESCE(SUM(s.valor_efetivo), 0)::float8 AS total
    FROM deputados d
    JOIN despesas s ON s.deputado_id = d.id
    WHERE s.ano = %s
    GROUP BY d.id, d.nome, d.sigla_partido, d.sigla_uf
"""


def _consultar(sql: str, params: tuple = ()) -> list[dict]:
    #Executa uma consulta e devolve as linhas como dicionários.
    with conectar() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _normalizar(texto: str) -> str:
    #Minúsculas e sem acentos: 'Acácio' e 'acacio' passam a ser iguais.
    sem_acento = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).lower().strip()


def listar_anos() -> list[int]:
    #Anos com despesas no banco, do mais recente ao mais antigo.
    linhas = _consultar("SELECT DISTINCT ano FROM despesas WHERE ano IS NOT NULL ORDER BY ano DESC")
    return [linha["ano"] for linha in linhas]


def ranking_deputados(ano: int, maiores: bool = True, limite: int = 20) -> list[dict]:
    #Deputados ordenados pelo gasto total no ano. Só entram deputados com despesas.
    ordem = "DESC" if maiores else "ASC"  # valor fixo (nunca vem do usuário)
    sql = f"{_SQL_TOTAIS_POR_DEPUTADO} ORDER BY total {ordem}, d.nome LIMIT %s"
    return _consultar(sql, (ano, limite))


def buscar_deputados_por_nome(termo: str, ano: int, limite: int = 10) -> list[dict]:
    #Deputados cujo nome contém o termo (sem diferenciar acento ou maiúscula).
    alvo = _normalizar(termo)
    if not alvo:
        return []
    todos = _consultar(f"{_SQL_TOTAIS_POR_DEPUTADO} ORDER BY d.nome", (ano,))
    return [d for d in todos if alvo in _normalizar(d["nome"])][:limite]


def resumo_deputado(deputado_id: int, ano: int) -> dict | None:
    #Total gasto e quantidade de documentos de um deputado no ano.
    linhas = _consultar(
        """
        SELECT COALESCE(SUM(valor_efetivo), 0)::float8 AS total, COUNT(*) AS documentos
        FROM despesas
        WHERE deputado_id = %s AND ano = %s
        """,
        (deputado_id, ano),
    )
    return linhas[0] if linhas and linhas[0]["documentos"] else None


def gastos_por_categoria(deputado_id: int, ano: int) -> list[dict]:
    #Total gasto por tipo de despesa (combustível, divulgação, passagens...).
    return _consultar(
        """
        SELECT COALESCE(tipo_despesa, '(não informado)') AS categoria,
               COALESCE(SUM(valor_efetivo), 0)::float8 AS total,
               COUNT(*) AS documentos
        FROM despesas
        WHERE deputado_id = %s AND ano = %s
        GROUP BY 1
        ORDER BY total DESC
        """,
        (deputado_id, ano),
    )


def maiores_despesas(deputado_id: int, ano: int, limite: int = 10) -> list[dict]:
    #As maiores notas do deputado no ano, com fornecedor, data e link do documento.
    return _consultar(
        """
        SELECT data_documento AS data,
               COALESCE(tipo_despesa, '(não informado)') AS categoria,
               nome_fornecedor AS fornecedor,
               valor_efetivo::float8 AS valor,
               url_documento AS documento
        FROM despesas
        WHERE deputado_id = %s AND ano = %s
        ORDER BY valor_efetivo DESC NULLS LAST
        LIMIT %s
        """,
        (deputado_id, ano, limite),
    )


def gasto_mensal(deputado_id: int, ano: int) -> list[dict]:
    #Total gasto em cada mês do ano.
    return _consultar(
        """
        SELECT mes, COALESCE(SUM(valor_efetivo), 0)::float8 AS total
        FROM despesas
        WHERE deputado_id = %s AND ano = %s AND mes IS NOT NULL
        GROUP BY mes
        ORDER BY mes
        """,
        (deputado_id, ano),
    )
