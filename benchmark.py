#!/usr/bin/env python3
"""Benchmark comparativo (várias seeds, CSV). Equivale a `python main.py benchmark`.

Exemplo:
    python benchmark.py --plantas escritorio escola --pessoas 120 --bloqueios 3 --seeds 20
"""
from __future__ import annotations

import argparse
import sys

try:
    from rich.console import Console
except ImportError:
    sys.exit("A biblioteca 'rich' não está instalada. Rode: pip install -r requirements.txt")

from src.cli import adicionar_argumentos_benchmark, executar_benchmark


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark multi-seed do simulador de evacuação.")
    adicionar_argumentos_benchmark(parser)
    args = parser.parse_args(argv)
    try:
        executar_benchmark(args, Console())
    except ValueError as erro:
        Console().print(f"[red]Erro:[/red] {erro}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
