"""
coleta.py: orquestra o fluxo completo de coleta (API -> banco)
===============================================================
Responsabilidade única: ligar as peças na ordem certa. Quem busca na API é o
api.py, quem cria as tabelas é o database.py e quem grava é o carga.py; aqui só
se decide "o que rodar e em que sequência".

Fluxo:
    1. conectar e criar (ou recriar, com --reset) as tabelas
    2. buscar e salvar os deputados em exercício
    3. para cada ano e cada deputado: pular se já coletado, senão buscar as despesas na API e gravar

Funções:
    coletar(anos, limite, resetar)-> executa o fluxo acima.
    main()-> lê os argumentos da linha de comando e chama coletar().

Como rodar (sempre a partir da raiz do projeto):
    python -m src.coleta --limite 5 # teste rápido com 5 deputados
    python -m src.coleta # coleta completa do ano padrão
    python -m src.coleta --ano 2024 2025 # vários anos
    python -m src.coleta --reset # apaga e recria as tabelas antes de coletar
"""
import argparse
import time

import requests

from src import api, carga, database
from src.config import ANO_PADRAO, PAUSA_ENTRE_REQUISICOES


def coletar(anos: list[int], limite: int | None = None, resetar: bool = False) -> None:
    #Coleta deputados e despesas e grava no banco. Dá pra interromper e retomar.
    sessao = api.criar_sessao()

    with database.conectar() as conn:
        if resetar:
            database.recriar_tabelas(conn)
        else:
            database.criar_tabelas(conn)

        deputados = api.buscar_deputados(sessao)
        carga.salvar_deputados(conn, deputados)
        print(f"{len(deputados)} deputados salvos.")

        ids = [d["id"] for d in deputados][:limite]
        falhas: list[tuple[int, int]] = []
        total = 0

        for ano in anos:
            for i, deputado_id in enumerate(ids, start=1):
                if carga.ja_coletado(conn, deputado_id, ano):
                    continue
                try:
                    despesas = api.buscar_despesas(sessao, deputado_id, ano)
                    qtd = carga.salvar_despesas(conn, deputado_id, ano, despesas)
                except requests.RequestException as erro:
                    print(f"[{ano}] [{i}/{len(ids)}] deputado {deputado_id}: erro ({erro}), pulando")
                    falhas.append((deputado_id, ano))
                    continue
                total += qtd
                print(f"[{ano}] [{i}/{len(ids)}] deputado {deputado_id}: {qtd} despesas")
                time.sleep(PAUSA_ENTRE_REQUISICOES)

    print(f"Pronto. {total} despesas novas salvas.")
    if falhas:
        print(f"{len(falhas)} coletas falharam; rode o comando de novo para tentar só elas.")


def main() -> None:
    #Interface de linha de comando da coleta.
    parser = argparse.ArgumentParser(description="Coleta a cota parlamentar da Câmara dos Deputados.")
    parser.add_argument("--ano", type=int, nargs="+", default=[ANO_PADRAO], help="ano(s) a coletar")
    parser.add_argument("--limite", type=int, help="coleta só os N primeiros deputados (para testes)")
    parser.add_argument("--reset", action="store_true", help="apaga e recria as tabelas antes de coletar")
    args = parser.parse_args()
    coletar(anos=args.ano, limite=args.limite, resetar=args.reset)


if __name__ == "__main__":
    main()
