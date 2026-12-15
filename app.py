"""
app.py: interface web (Streamlit) do dashboard da cota parlamentar
===================================================================
Responsabilidade única: mostrar os dados na tela e reagir aos cliques. Não escreve
SQL (isso fica em src/consultas.py) nem fala com a API da Câmara (src/api.py).

O que a tela oferece:
    - Seletor de ano (barra lateral), com os anos que existem no banco.
    - Busca por nome de deputado (ignora acento e maiúscula) com o painel de detalhes.
    - Botões "20 maiores gastos" e "20 menores gastos": ranking de deputados pelo
      total gasto no ano, cada linha com um botão "Detalhes" que abre uma janela
      mostrando COM O QUE o dinheiro foi gasto (categorias, maiores notas com
      fornecedor e link do documento, e evolução mês a mês).

Funções:
    formatar_reais(valor)-> 1234.5 vira "R$ 1.234,50".
    mostrar_detalhes(dep, ano)-> painel de detalhes de um deputado (usado tanto na
                                     busca quanto na janela do botão "Detalhes").
    abrir_detalhes(dep, ano)-> o mesmo painel dentro de uma janela (st.dialog).
    mostrar_busca(ano)-> seção de busca por nome.
    mostrar_ranking(ano, maiores)-> tabela dos 20 maiores/menores, com botões de detalhes.
    main()-> monta a página.

Como rodar (a partir da raiz do projeto):
    streamlit run app.py
"""
import pandas as pd
import psycopg
import streamlit as st

from src import consultas

st.set_page_config(page_title="Cota Parlamentar", page_icon="🏛️", layout="wide")

# Consultas com cache de 10 min: clicar em botões não refaz SQL à toa.
_cache = st.cache_data(ttl=600, show_spinner=False)
listar_anos = _cache(consultas.listar_anos)
ranking_deputados = _cache(consultas.ranking_deputados)
buscar_deputados_por_nome = _cache(consultas.buscar_deputados_por_nome)
resumo_deputado = _cache(consultas.resumo_deputado)
gastos_por_categoria = _cache(consultas.gastos_por_categoria)
maiores_despesas = _cache(consultas.maiores_despesas)
gasto_mensal = _cache(consultas.gasto_mensal)


def formatar_reais(valor: float) -> str:
    """Formata no padrão brasileiro: 1234.5 -> 'R$ 1.234,50'."""
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def mostrar_detalhes(deputado: dict, ano: int) -> None:
    """Painel completo de um deputado: total, categorias, maiores notas e evolução mensal."""
    partido_uf = f"{deputado['sigla_partido']}-{deputado['sigla_uf']}"
    st.subheader(f"{deputado['nome']} ({partido_uf})")

    resumo = resumo_deputado(deputado["id"], ano)
    if resumo is None:
        st.info("Sem despesas registradas para este deputado nesse ano.")
        return

    col_total, col_docs = st.columns(2)
    col_total.metric(f"Total gasto em {ano}", formatar_reais(resumo["total"]))
    col_docs.metric("Documentos (notas/recibos)", resumo["documentos"])

    st.markdown("**Com o que foi gasto**")
    categorias = pd.DataFrame(gastos_por_categoria(deputado["id"], ano))
    st.bar_chart(categorias.set_index("categoria")["total"], horizontal=True)

    st.markdown("**Maiores despesas**")
    notas = pd.DataFrame(maiores_despesas(deputado["id"], ano))
    notas["valor"] = notas["valor"].map(formatar_reais)
    st.dataframe(
        notas,
        hide_index=True,
        column_config={
            "documento": st.column_config.LinkColumn("documento", display_text="abrir"),
        },
    )

    st.markdown("**Gasto mês a mês**")
    meses = pd.DataFrame(gasto_mensal(deputado["id"], ano))
    if not meses.empty:
        st.bar_chart(meses.set_index("mes")["total"])


@st.dialog("Detalhes do gasto", width="large")
def abrir_detalhes(deputado: dict, ano: int) -> None:
    """Mostra o painel de detalhes numa janela sobreposta (modal)."""
    mostrar_detalhes(deputado, ano)


def mostrar_busca(ano: int) -> None:
    """Campo de texto para procurar um deputado pelo nome."""
    st.header("Buscar deputado")
    termo = st.text_input("Nome do deputado", placeholder="ex.: Acácio Favacho")
    if not termo.strip():
        return

    encontrados = buscar_deputados_por_nome(termo, ano)
    if not encontrados:
        st.info("Nenhum deputado com esse nome (com despesas nesse ano).")
        return

    if len(encontrados) == 1:
        escolhido = encontrados[0]
    else:
        escolhido = st.selectbox(
            f"{len(encontrados)} deputados encontrados",
            encontrados,
            format_func=lambda d: (
                f"{d['nome']} ({d['sigla_partido']}-{d['sigla_uf']}), {formatar_reais(d['total'])}"
            ),
        )
    mostrar_detalhes(escolhido, ano)


def mostrar_ranking(ano: int, maiores: bool) -> None:
    """Tabela com os 20 deputados de maior (ou menor) gasto total, com botão de detalhes."""
    linhas = ranking_deputados(ano, maiores=maiores)
    st.header("20 maiores gastos" if maiores else "20 menores gastos")
    if not maiores:
        st.caption(
            "Quem assumiu o mandato no meio do ano (ex.: suplentes) aparece aqui com totais "
            "baixos, porque só há gastos no período em que esteve em exercício."
        )

    for posicao, deputado in enumerate(linhas, start=1):
        col_pos, col_nome, col_valor, col_botao = st.columns([1, 5, 3, 2])
        col_pos.write(f"{posicao}º")
        col_nome.write(f"**{deputado['nome']}** · {deputado['sigla_partido']}-{deputado['sigla_uf']}")
        col_valor.write(formatar_reais(deputado["total"]))
        modo = "maiores" if maiores else "menores"
        if col_botao.button("Detalhes", key=f"detalhes_{modo}_{deputado['id']}"):
            abrir_detalhes(deputado, ano)


def main() -> None:
    """Monta a página: título, seletor de ano, busca e rankings."""
    st.title("🏛️ Cota parlamentar: para onde vai o dinheiro?")
    st.caption("Fonte: API de Dados Abertos da Câmara dos Deputados (CEAP).")

    try:
        anos = listar_anos()
    except (psycopg.OperationalError, RuntimeError) as erro:
        st.error(f"Não consegui conectar ao banco de dados: {erro}")
        st.stop()

    if not anos:
        st.warning("O banco está vazio. Rode `python -m src.coleta` para coletar os dados.")
        st.stop()

    ano = st.sidebar.selectbox("Ano", anos)

    mostrar_busca(ano)

    st.divider()
    col_maiores, col_menores, _ = st.columns([2, 2, 6])
    if col_maiores.button("20 maiores gastos", use_container_width=True):
        st.session_state["ranking"] = "maiores"
    if col_menores.button("20 menores gastos", use_container_width=True):
        st.session_state["ranking"] = "menores"

    if "ranking" in st.session_state:
        mostrar_ranking(ano, maiores=st.session_state["ranking"] == "maiores")


main()
