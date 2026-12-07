#!/usr/bin/env python3
"""Simulador de evacuação multiagente - ponto de entrada.

    python main.py                 menu interativo
    python main.py rodar           simulação ao vivo
    python main.py passo           passo a passo, com bloqueio manual de células
    python main.py comparar        todos os algoritmos no mesmo cenário
    python main.py benchmark       várias seeds, gera CSV

Use `python main.py <comando> --help` para ver as opções de cada comando.
"""
from __future__ import annotations

import argparse
import sys

try:
    from rich.console import Console
except ImportError:  # mensagem amigável quando as dependências não foram instaladas
    sys.exit("A biblioteca 'rich' não está instalada. Rode: pip install -r requirements.txt")

from src.cli import (
    Parametros,
    acao_comparar,
    acao_passo,
    acao_rodar,
    adicionar_argumentos_benchmark,
    executar_benchmark,
)
from src.menu import menu_principal
from src.modelos import ALGORITMOS_VALIDOS
from src.plantas import PLANTAS


def _argumentos_cenario(parser: argparse.ArgumentParser) -> None:
    padrao = Parametros()
    parser.add_argument("--planta", default=padrao.planta, help=f"{sorted(PLANTAS)} ou caminho de um .txt")
    parser.add_argument("--pessoas", type=int, default=padrao.pessoas)
    parser.add_argument("--bloqueios", type=int, default=padrao.bloqueios, help="quantidade de bloqueios durante a evacuação")
    parser.add_argument("--seed", type=int, default=padrao.seed, help="mesma seed = mesmo cenário")
    parser.add_argument("--algoritmo", choices=ALGORITMOS_VALIDOS, default=padrao.algoritmo)
    parser.add_argument("--coordenador", action="store_true", help="liga o coordenador de fluxo")
    parser.add_argument("--raio", type=int, default=padrao.raio, help="raio de percepção das pessoas (passos)")
    parser.add_argument("--paciencia", type=int, default=padrao.paciencia, help="ticks na fila antes de recalcular (UCS e A*)")
    parser.add_argument("--peso-ocupacao", type=float, default=padrao.peso_ocupacao, help="quanto a ocupação encarece uma aresta (UCS e A*)")
    parser.add_argument("--peso-heuristica", type=float, default=padrao.peso_heuristica, help="w do A* ponderado: f = g + w*h (1 = A* clássico)")
    parser.add_argument("--max-ticks", type=int, default=padrao.max_ticks)


def _parametros(args: argparse.Namespace) -> Parametros:
    return Parametros(
        planta=args.planta,
        pessoas=args.pessoas,
        bloqueios=args.bloqueios,
        seed=args.seed,
        algoritmo=args.algoritmo,
        coordenacao=args.coordenador,
        raio=args.raio,
        paciencia=args.paciencia,
        peso_ocupacao=args.peso_ocupacao,
        peso_heuristica=args.peso_heuristica,
        max_ticks=args.max_ticks,
        fps=getattr(args, "fps", Parametros.fps),
        calor=getattr(args, "calor", False),
        compacto=True if getattr(args, "compacto", False) else None,
        foco=getattr(args, "foco", None),
        detalhe=getattr(args, "detalhe", 0),
    )


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Simulador de evacuação multiagente (IMD3001).")
    sub = parser.add_subparsers(dest="comando")

    sub.add_parser("menu", help="menu interativo (padrão)")

    for nome, ajuda in (
        ("rodar", "simulação ao vivo"),
        ("passo", "passo a passo, com bloqueio manual de células"),
        ("comparar", "todos os algoritmos no mesmo cenário"),
    ):
        p = sub.add_parser(nome, help=ajuda)
        _argumentos_cenario(p)
        if nome in ("rodar", "passo"):
            p.add_argument("--calor", action="store_true", help="mostra o mapa de gargalos durante a execução")
            p.add_argument("--compacto", action="store_true", help="uma coluna por célula (terminais estreitos)")
            p.add_argument("--foco", type=int, help="id da pessoa cuja rota será destacada")
            p.add_argument("--detalhe", type=int, default=0, metavar="N", help="ao final, tabela de desempenho das N pessoas com mais espera")
        if nome == "rodar":
            p.add_argument("--fps", type=float, default=Parametros.fps, help="ticks por segundo (0 = sem pausa)")

    pb = sub.add_parser("benchmark", help="várias seeds, gera CSV")
    adicionar_argumentos_benchmark(pb)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    console = Console()
    try:
        if args.comando in (None, "menu"):
            menu_principal(console)
        elif args.comando == "benchmark":
            executar_benchmark(args, console)
        else:
            params = _parametros(args)
            {"rodar": acao_rodar, "passo": acao_passo, "comparar": acao_comparar}[args.comando](params, console)
    except ValueError as erro:
        console.print(f"[red]Erro:[/red] {erro}")
        return 2
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrompido.[/yellow]")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
