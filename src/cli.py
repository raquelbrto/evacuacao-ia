"""Ações de linha de comando compartilhadas por main.py, benchmark.py e pelo menu."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn

from .benchmark import rodar_benchmark
from .cenarios import JANELA_PADRAO, gerar_cenario
from .interface import (
    executar_ao_vivo,
    executar_passo_a_passo,
    mostrar_resumo,
    tabela_benchmark,
    tabela_resultados,
)
from .metricas import agregar, salvar_csv, salvar_resumo_csv
from .modelos import ALGORITMOS_VALIDOS, Cenario, Config
from .plantas import PLANTAS, Planta, obter_planta
from .simulacao import Simulacao, executar_cenario


@dataclass
class Parametros:
    """Tudo que o usuário pode ajustar na demonstração."""

    planta: str = "escritorio"
    pessoas: int = 80
    bloqueios: int = 2
    seed: int = 1
    algoritmo: str = "astar"
    coordenacao: bool = False
    raio: int = 4
    paciencia: int = 3
    peso_ocupacao: float = 3.0
    peso_heuristica: float = 1.0
    max_ticks: int = 600
    fps: float = 8.0
    calor: bool = False
    compacto: bool | None = None
    foco: int | None = None
    detalhe: int = 0  # quantas pessoas mostrar na tabela de desempenho individual (0 = nenhuma)
    janela: tuple[int, int] = JANELA_PADRAO

    def config(self, algoritmo: str | None = None, coordenacao: bool | None = None) -> Config:
        return Config(
            algoritmo=algoritmo or self.algoritmo,
            coordenacao=self.coordenacao if coordenacao is None else coordenacao,
            raio_percepcao=self.raio,
            paciencia=self.paciencia,
            peso_ocupacao=self.peso_ocupacao,
            peso_heuristica=self.peso_heuristica,
            max_ticks=self.max_ticks,
        )


def montar_cenario(p: Parametros) -> tuple[Planta, Cenario]:
    planta = obter_planta(p.planta)
    return planta, gerar_cenario(planta, p.pessoas, p.bloqueios, p.seed, p.janela)


def nova_simulacao(p: Parametros) -> Simulacao:
    planta, cenario = montar_cenario(p)
    return Simulacao(planta, cenario, p.config())


# ------------------------------------------------------------------ ações
def acao_rodar(p: Parametros, console: Console) -> None:
    sim = nova_simulacao(p)
    executar_ao_vivo(sim, console, p.fps, p.calor, p.compacto, p.foco)
    if not sim.terminada:
        sim.executar()
    console.print()
    mostrar_resumo(console, sim, detalhe=p.detalhe)


def acao_passo(p: Parametros, console: Console) -> None:
    sim = nova_simulacao(p)
    executar_passo_a_passo(sim, console, p.calor, p.compacto, foco_id=p.foco)
    if sim.terminada:
        mostrar_resumo(console, sim, detalhe=p.detalhe)


def acao_comparar(p: Parametros, console: Console, medir_memoria: bool = False) -> None:
    """Roda todos os algoritmos, com e sem coordenador, no MESMO cenário."""
    planta, cenario = montar_cenario(p)
    resultados = [
        executar_cenario(planta, cenario, p.config(algoritmo, coordenacao), medir_memoria)
        for coordenacao in (False, True)
        for algoritmo in ALGORITMOS_VALIDOS
    ]
    console.print(
        Panel(
            f"Planta [bold]{planta.nome}[/bold] · {p.pessoas} pessoas · {len(cenario.eventos)} bloqueio(s) · seed {p.seed}\n"
            "Todas as estratégias enfrentam as mesmas posições iniciais e os mesmos bloqueios.",
            title="Comparação no mesmo cenário",
            border_style="cyan",
        )
    )
    console.print(tabela_resultados(resultados, "Melhor valor de cada coluna em verde"))


# -------------------------------------------------------------- benchmark
def adicionar_argumentos_benchmark(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--plantas", nargs="+", default=sorted(PLANTAS), help="plantas embutidas ou arquivos .txt")
    parser.add_argument("--algoritmos", nargs="+", choices=ALGORITMOS_VALIDOS, default=list(ALGORITMOS_VALIDOS))
    parser.add_argument("--coordenacao", choices=("nao", "sim", "ambos"), default="ambos")
    parser.add_argument("--pessoas", type=int, default=100)
    parser.add_argument("--bloqueios", type=int, default=2)
    parser.add_argument("--seeds", type=int, default=10, help="quantidade de seeds (cenários) por planta")
    parser.add_argument("--seed-inicial", type=int, default=1)
    parser.add_argument("--max-ticks", type=int, default=600)
    parser.add_argument("--memoria", action="store_true", help="mede o pico de memória (tracemalloc; deixa mais lento)")
    parser.add_argument("--saida", default="resultados/benchmark.csv", help="CSV com uma linha por execução")


def executar_benchmark(args: argparse.Namespace, console: Console) -> None:
    coordenacoes = {"nao": [False], "sim": [True], "ambos": [False, True]}[args.coordenacao]
    seeds = list(range(args.seed_inicial, args.seed_inicial + args.seeds))
    base = Config(max_ticks=args.max_ticks)
    total = len(args.plantas) * len(seeds) * len(args.algoritmos) * len(coordenacoes)

    with Progress(
        TextColumn("[bold cyan]Benchmark"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    ) as barra:
        tarefa = barra.add_task("rodando", total=total)
        resultados = rodar_benchmark(
            args.plantas,
            args.algoritmos,
            coordenacoes,
            args.pessoas,
            args.bloqueios,
            seeds,
            base,
            args.memoria,
            progresso=lambda feito, _total: barra.update(tarefa, completed=feito),
        )

    linhas = agregar(resultados)
    caminho = salvar_csv(resultados, args.saida)
    resumo = salvar_resumo_csv(linhas, Path(args.saida).with_name(Path(args.saida).stem + "_resumo.csv"))
    console.print(
        tabela_benchmark(
            linhas,
            f"{len(seeds)} seeds · {args.pessoas} pessoas · {args.bloqueios} bloqueio(s) · média±desvio padrão",
        )
    )
    console.print(f"[green]CSV por execução:[/green] {caminho}\n[green]CSV resumido:[/green]    {resumo}")
