"""Menu interativo: o usuário escolhe planta, população, bloqueios e algoritmo."""
from __future__ import annotations

import argparse

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, FloatPrompt, IntPrompt, Prompt
from rich.table import Table

from .cli import (
    Parametros,
    acao_comparar,
    acao_passo,
    acao_rodar,
    adicionar_argumentos_benchmark,
    executar_benchmark,
)
from .modelos import ALGORITMOS_VALIDOS
from .plantas import PLANTAS, obter_planta

OPCOES = {
    "1": "Simulação ao vivo (animada)",
    "2": "Passo a passo (bloqueie células com o teclado)",
    "3": "Comparar algoritmos no mesmo cenário",
    "4": "Benchmark com várias seeds (gera CSV)",
    "5": "Ver as plantas disponíveis",
    "0": "Sair",
}


def _mostrar_menu(console: Console) -> None:
    tabela = Table.grid(padding=(0, 2))
    tabela.add_column(style="bold cyan")
    tabela.add_column()
    for chave, texto in OPCOES.items():
        tabela.add_row(chave, texto)
    console.print(Panel(tabela, title="Simulador de evacuação multiagente", subtitle="IMD3001", border_style="blue", box=box.ROUNDED))


def perguntar_parametros(console: Console, base: Parametros, com_algoritmo: bool = True) -> Parametros:
    """Pergunta cada parâmetro; Enter mantém o valor entre colchetes."""
    p = Parametros(**vars(base))
    p.planta = Prompt.ask("Planta", choices=sorted(PLANTAS), default=p.planta, console=console)
    limite = len(obter_planta(p.planta).posicionaveis)
    while True:
        p.pessoas = IntPrompt.ask(f"Número de pessoas (máx. {limite})", default=min(p.pessoas, limite), console=console)
        if 1 <= p.pessoas <= limite:
            break
        console.print(f"[red]Escolha entre 1 e {limite}.[/red]")
    p.bloqueios = max(0, IntPrompt.ask("Bloqueios durante a evacuação", default=p.bloqueios, console=console))
    p.seed = IntPrompt.ask("Seed (mesma seed = mesmo cenário)", default=p.seed, console=console)
    if com_algoritmo:
        p.algoritmo = Prompt.ask(
            "Algoritmo de busca", choices=list(ALGORITMOS_VALIDOS), default=p.algoritmo, console=console
        )
        p.coordenacao = Confirm.ask("Ligar o coordenador de fluxo?", default=p.coordenacao, console=console)
    if Confirm.ask("Ajustar parâmetros avançados (visão, paciência, pesos)?", default=False, console=console):
        p.raio = IntPrompt.ask("Raio de percepção (passos)", default=p.raio, console=console)
        p.paciencia = IntPrompt.ask("Paciência na fila (ticks)", default=p.paciencia, console=console)
        p.peso_ocupacao = FloatPrompt.ask("Peso da ocupação no custo (UCS e A*)", default=p.peso_ocupacao, console=console)
        p.peso_heuristica = FloatPrompt.ask("Peso da heurística w (A* ponderado, 1 = clássico)", default=p.peso_heuristica, console=console)
    return p


def _mostrar_plantas(console: Console) -> None:
    for nome in sorted(PLANTAS):
        planta = obter_planta(nome)
        console.print(
            Panel(
                "\n".join(planta.linhas),
                title=f"{nome} · {planta.altura}x{planta.largura} · {len(planta.saidas)} saídas · até {len(planta.posicionaveis)} pessoas",
                subtitle="# parede  . sala  , corredor  D porta  E saída",
                border_style="blue",
                expand=False,
            )
        )


def menu_principal(console: Console, inicial: Parametros | None = None) -> None:
    params = inicial or Parametros()
    while True:
        _mostrar_menu(console)
        escolha = Prompt.ask("Escolha", choices=list(OPCOES), default="1", console=console)
        try:
            if escolha == "0":
                console.print("Até a próxima!")
                return
            if escolha == "5":
                _mostrar_plantas(console)
            elif escolha == "4":
                parser = argparse.ArgumentParser()
                adicionar_argumentos_benchmark(parser)
                args = parser.parse_args([])
                args.plantas = [Prompt.ask("Planta", choices=sorted(PLANTAS), default="escritorio", console=console)]
                args.pessoas = IntPrompt.ask("Número de pessoas", default=args.pessoas, console=console)
                args.bloqueios = IntPrompt.ask("Bloqueios", default=args.bloqueios, console=console)
                args.seeds = IntPrompt.ask("Quantidade de seeds", default=args.seeds, console=console)
                executar_benchmark(args, console)
            else:
                params = perguntar_parametros(console, params, com_algoritmo=escolha in ("1", "2"))
                {"1": acao_rodar, "2": acao_passo, "3": acao_comparar}[escolha](params, console)
        except ValueError as erro:
            console.print(f"[red]{erro}[/red]")
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrompido.[/yellow]")
        console.print()
        if not Confirm.ask("Voltar ao menu?", default=True, console=console):
            return
