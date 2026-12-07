"""Interface de terminal com Rich: planta colorida, filas, rotas e métricas.

A interface só lê o estado da simulação; nada aqui altera o comportamento dos
agentes. O mapa usa duas colunas de texto por célula (uma só no modo compacto).

    ██ parede   ▒▒ porta   ▓▓ saída   XX bloqueio   ·· rota da pessoa em foco
    ●  pessoa (ciano = andando, laranja = na fila, magenta = acabou de replanejar)
    ◆  pessoa em foco     ★ saída-alvo da pessoa em foco
"""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Callable, Iterable

from rich import box
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .algoritmos import NOMES
from .modelos import EstadoPessoa, Resultado
from .plantas import PAREDE, PORTA, SAIDA, VAZIO
from .simulacao import Simulacao

AJUDA = """[bold]Comandos[/bold]
  [cyan]Enter[/cyan]      avança 1 tick
  [cyan]N[/cyan]          avança N ticks (ex.: 10)
  [cyan]b L C[/cyan]      bloqueia a célula na linha L, coluna C (ex.: b 6 20)
  [cyan]f ID[/cyan]       põe a pessoa ID em foco e mostra a rota dela
  [cyan]c[/cyan]          liga ou desliga o mapa de gargalos
  [cyan]t[/cyan]          tabela de desempenho por pessoa (as 10 mais lentas até agora)
  [cyan]r[/cyan]          roda até o fim
  [cyan]q[/cyan]          sai"""


def nome_estrategia(algoritmo: str, coordenacao: bool) -> str:
    return NOMES[algoritmo] + (" + coordenador" if coordenacao else "")


# ---------------------------------------------------------------- mapa
def _cor_calor(valor: int, maximo: int) -> str | None:
    """Cor de fundo do mapa de gargalos: do azul-escuro (pouca espera) ao vermelho."""
    if not valor or not maximo:
        return None
    x = min(1.0, valor / maximo)
    return f"#{int(25 + 175 * x):02x}{int(35 + 10 * (1 - x)):02x}{int(95 * (1 - x) + 25):02x}"


def _estilo_pessoa(pessoa, foco) -> str:
    if pessoa is foco:
        return "bold bright_white on blue"
    if pessoa.replanejou_agora:
        return "bold bright_magenta"
    if pessoa.estado is EstadoPessoa.ESPERANDO:
        return "bold orange1"
    if pessoa.estado is EstadoPessoa.PRESO:
        return "bold red"
    return "bright_cyan"


def _segmentos_celula(sim, cel, ch, aqui, foco, rota, calor_max, mostrar_calor, largura):
    amb = sim.ambiente
    fundo = _cor_calor(amb.fila_acumulada.get(cel, 0), calor_max) if mostrar_calor else None
    bloqueada = cel in amb.bloqueadas

    def com_fundo(estilo: str) -> str:
        if " on " in estilo:
            return estilo
        if bloqueada:
            return f"{estilo} on red".strip()
        return f"{estilo} on {fundo}".strip() if fundo else estilo

    if ch == PAREDE:
        return [("█" * largura, "grey35")]
    if ch == VAZIO:
        return [(" " * largura, "")]
    if aqui:
        glifos = [("◆" if p is foco else "●", com_fundo(_estilo_pessoa(p, foco))) for p in aqui[:2]]
        if largura == 1:
            return glifos[:1]
        if len(glifos) == 1:
            glifos.append((" ", com_fundo("")))
        return glifos
    if ch == SAIDA:
        if bloqueada:
            return [("XX"[:largura], "bold white on red")]
        if foco is not None and foco.objetivo == cel:
            return [("★" + " " * (largura - 1), "bold black on bright_green")]
        return [("▓" * largura, "bold green")]
    if bloqueada:
        return [("XX"[:largura], "bold white on red")]
    if cel in rota:
        return [("·" * largura, com_fundo("bold cyan"))]
    if ch == PORTA:
        return [("▒" * largura, com_fundo("grey62"))]
    return [(" " * largura, com_fundo(""))]


def renderizar_mapa(sim: Simulacao, foco=None, calor: bool = False, compacto: bool = False) -> Text:
    """Desenha a planta com pessoas, bloqueios, rota em foco e (opcional) gargalos."""
    largura = 1 if compacto else 2
    por_celula = defaultdict(list)
    for p in sim.pessoas:
        if not p.evacuada:
            por_celula[p.pos].append(p)
    rota = set(foco.caminho) if foco is not None and not foco.evacuada else set()
    calor_max = max(sim.ambiente.fila_acumulada.values(), default=0)

    texto = Text(no_wrap=True, overflow="crop")
    for r, linha in enumerate(sim.planta.linhas):
        if r:
            texto.append("\n")
        for c, ch in enumerate(linha):
            segmentos = _segmentos_celula(
                sim, (r, c), ch, por_celula.get((r, c)), foco, rota, calor_max, calor, largura
            )
            for s, estilo in segmentos:
                texto.append(s, style=estilo or None)
    return texto


def legenda(compacto: bool = False) -> Text:
    w = 1 if compacto else 2
    t = Text()
    itens = [
        ("█" * w, "grey35", "parede"),
        ("▒" * w, "grey62", "porta"),
        ("▓" * w, "bold green", "saída"),
        ("XX"[:w], "bold white on red", "bloqueio"),
        ("●", "bright_cyan", "andando"),
        ("●", "bold orange1", "na fila"),
        ("●", "bold bright_magenta", "replanejou"),
        ("◆", "bold bright_white on blue", "em foco"),
        ("·" * w, "bold cyan", "rota"),
    ]
    for glifo, estilo, nome in itens:
        t.append(glifo, style=estilo)
        t.append(f" {nome}   ", style="dim")
    return t


# --------------------------------------------------------------- painéis
def _barra(pct: float, largura: int = 16) -> Text:
    cheio = round(largura * pct / 100)
    t = Text()
    t.append("█" * cheio, style="green")
    t.append("░" * (largura - cheio), style="grey37")
    t.append(f" {pct:5.1f}%")
    return t


def _tabela_chave_valor(pares: Iterable[tuple[str, object]]) -> Table:
    t = Table.grid(padding=(0, 2))
    t.add_column(style="dim", no_wrap=True)
    t.add_column()
    for chave, valor in pares:
        t.add_row(chave, valor if isinstance(valor, Text) else Text(str(valor)))
    return t


def painel_metricas(sim: Simulacao) -> Panel:
    n = len(sim.pessoas)
    amb = sim.ambiente
    ativas = sim.ativas
    na_fila = sum(1 for p in ativas if p.estado is EstadoPessoa.ESPERANDO)
    presos = sum(1 for p in ativas if p.estado is EstadoPessoa.PRESO)
    recalculos = sum(p.recalculos for p in ativas) + sum(p.recalculos for p in sim.pessoas if p.evacuada)
    reatrib = sim.coordenador.reatribuicoes if sim.coordenador else 0
    pares = [
        ("Estratégia", nome_estrategia(sim.config.algoritmo, sim.config.coordenacao)),
        ("Tick", f"{sim.tick} / {sim.config.max_ticks}"),
        ("Evacuados", f"{amb.evacuados} de {n}"),
        ("", _barra(100 * amb.evacuados / n)),
        ("Na fila agora", f"{na_fila}  (pico {sim.pico_fila})"),
        ("Sem rota", presos),
        ("Bloqueios ativos", len(amb.bloqueadas)),
        ("Nós expandidos", sum(p.nos_expandidos for p in sim.pessoas)),
        ("Recálculos", f"{recalculos}" + (f"  (coordenador trocou {reatrib})" if sim.coordenador else "")),
    ]
    return Panel(_tabela_chave_valor(pares), title="Métricas", border_style="bright_cyan", box=box.ROUNDED)


def painel_foco(sim: Simulacao, foco) -> Panel:
    if foco is None:
        return Panel(Text("Nenhuma pessoa em foco.", style="dim"), title="Pessoa em foco", border_style="bright_blue")
    alvo = foco.objetivo if foco.objetivo is not None else "—"
    pares = [
        ("Pessoa", f"#{foco.id}"),
        ("Estado", foco.estado.value),
        ("Posição", foco.pos),
        ("Saída-alvo", alvo),
        ("Passos restantes", len(foco.caminho)),
        ("Custo do plano", f"{foco.custo_plano:.1f}"),
        ("Nós expandidos", foco.nos_expandidos),
        ("Recálculos", foco.recalculos),
        ("Último motivo", foco.ultimo_motivo or "—"),
        ("Ticks na fila", foco.espera_total),
    ]
    return Panel(_tabela_chave_valor(pares), title="Pessoa em foco (rota)", border_style="bright_blue", box=box.ROUNDED)


def painel_log(sim: Simulacao, linhas: int = 5) -> Panel:
    recentes = list(sim.log)[-linhas:]
    if recentes:
        conteudo = Text("\n").join(Text(f"t={t:03d}  {msg}") for t, msg in recentes)
    else:
        conteudo = Text("Sem eventos ainda.", style="dim")
    return Panel(conteudo, title="Eventos", border_style="bright_yellow", box=box.ROUNDED)


def montar_quadro(sim: Simulacao, foco=None, calor: bool = False, compacto: bool = False) -> Group:
    titulo = f"Simulador de evacuação · {sim.planta.nome} · {nome_estrategia(sim.config.algoritmo, sim.config.coordenacao)}"
    mapa = Panel(
        renderizar_mapa(sim, foco, calor, compacto),
        title=titulo,
        subtitle="mapa de gargalos ligado" if calor else None,
        border_style="bright_blue",
        box=box.ROUNDED,
        expand=False,
    )
    inferior = Table.grid(expand=True)
    inferior.add_column(ratio=1)
    inferior.add_column(ratio=1)
    inferior.add_row(painel_metricas(sim), painel_foco(sim, foco))
    return Group(mapa, legenda(compacto), inferior, painel_log(sim))


# ----------------------------------------------------------------- foco
def escolher_foco(sim: Simulacao):
    """Pessoa com a rota mais longa: a melhor para mostrar a rota sendo recalculada."""
    ativas = sim.ativas
    if not ativas:
        return None
    if any(p.caminho for p in ativas):
        return max(ativas, key=lambda p: (len(p.caminho), -p.id))
    distancias = [sim.planta.distancias_a(s) for s in sim.planta.saidas]
    return max(ativas, key=lambda p: (min((d.get(p.pos, 0) for d in distancias), default=0), -p.id))


def _precisa_compacto(console: Console, sim: Simulacao) -> bool:
    return console.width < sim.planta.largura * 2 + 4


# --------------------------------------------------------- modo ao vivo
def _foco_inicial(sim: Simulacao, foco_id: int | None):
    if foco_id is not None and 0 <= foco_id < len(sim.pessoas):
        return sim.pessoas[foco_id]
    return escolher_foco(sim)


def executar_ao_vivo(
    sim: Simulacao,
    console: Console,
    fps: float = 8.0,
    calor: bool = False,
    compacto: bool | None = None,
    foco_id: int | None = None,
) -> None:
    """Anima a simulação no terminal. Ctrl+C interrompe e mostra o que já aconteceu."""
    if compacto is None:
        compacto = _precisa_compacto(console, sim)
    foco = _foco_inicial(sim, foco_id)
    atraso = 1.0 / fps if fps > 0 else 0.0
    animar = console.is_terminal
    try:
        with Live(
            montar_quadro(sim, foco, calor, compacto),
            console=console,
            screen=animar,
            auto_refresh=False,
            vertical_overflow="crop",
        ) as live:
            while not sim.terminada:
                sim.passo()
                if foco is None or foco.evacuada:
                    foco = escolher_foco(sim)
                live.update(montar_quadro(sim, foco, calor, compacto), refresh=True)
                if animar and atraso:
                    time.sleep(atraso)
    except KeyboardInterrupt:
        console.print("[yellow]Simulação interrompida.[/yellow]")


# ------------------------------------------------------- passo a passo
def interpretar_comando(texto: str) -> tuple[str, tuple]:
    t = texto.strip().lower()
    if t == "":
        return ("avancar", (1,))
    if t.isdigit():
        return ("avancar", (max(1, int(t)),))
    partes = t.split()
    if partes[0] == "b" and len(partes) == 3 and partes[1].isdigit() and partes[2].isdigit():
        return ("bloquear", (int(partes[1]), int(partes[2])))
    if partes[0] == "f" and len(partes) == 2 and partes[1].isdigit():
        return ("foco", (int(partes[1]),))
    return {"c": ("calor", ()), "t": ("tabela", ()), "r": ("rodar", ()), "q": ("sair", ()), "?": ("ajuda", ()), "h": ("ajuda", ())}.get(
        t, ("invalido", ())
    )


def executar_passo_a_passo(
    sim: Simulacao,
    console: Console,
    calor: bool = False,
    compacto: bool | None = None,
    entrada: Callable[[str], str] | None = None,
    foco_id: int | None = None,
) -> None:
    """Controle manual: avança ticks, bloqueia células e escolhe quem acompanhar."""
    if compacto is None:
        compacto = _precisa_compacto(console, sim)
    ler = entrada or (lambda prompt: console.input(prompt))
    foco = _foco_inicial(sim, foco_id)
    mensagem = "Digite ? para ver os comandos."
    while True:
        if console.is_terminal:
            console.clear()
        console.print(montar_quadro(sim, foco, calor, compacto))
        if sim.terminada:
            console.print(f"[bold]Fim:[/bold] {sim.motivo_termino}.")
            return
        console.print(f"[dim]{mensagem}[/dim]")
        try:
            comando, args = interpretar_comando(ler("[bold cyan]comando[/bold cyan] > "))
        except (EOFError, KeyboardInterrupt):
            return
        mensagem = ""
        if comando == "avancar":
            for _ in range(args[0]):
                sim.passo()
                if sim.terminada:
                    break
        elif comando == "rodar":
            sim.executar()
        elif comando == "bloquear":
            linha, coluna = args
            ok = sim.bloquear_agora((linha, coluna))
            mensagem = f"Bloqueio em {(linha, coluna)} aplicado." if ok else "Essa célula não pode ser bloqueada (parede, fora da planta ou já bloqueada)."
        elif comando == "foco":
            if 0 <= args[0] < len(sim.pessoas):
                foco = sim.pessoas[args[0]]
            else:
                mensagem = f"Pessoa inexistente. Use um número de 0 a {len(sim.pessoas) - 1}."
        elif comando == "calor":
            calor = not calor
        elif comando == "tabela":
            console.print(tabela_pessoas(sim))
            ler("[dim]Enter para continuar[/dim] ")
        elif comando == "ajuda":
            console.print(Panel(AJUDA, title="Ajuda", border_style="cyan"))
            ler("[dim]Enter para continuar[/dim] ")
        elif comando == "sair":
            return
        else:
            mensagem = "Comando não reconhecido. Digite ? para ajuda."
        if foco is None or foco.evacuada:
            foco = escolher_foco(sim)


# ------------------------------------------------------------- resumos
def _linhas_resultado(r: Resultado) -> list[tuple[str, object]]:
    pares: list[tuple[str, object]] = [
        ("Estratégia", nome_estrategia(r.algoritmo, r.coordenacao)),
        ("Planta / seed", f"{r.planta} / {r.seed}"),
        ("Pessoas / bloqueios", f"{r.pessoas} / {r.bloqueios}"),
        ("Evacuados", f"{r.evacuados} ({r.pct_evacuado:.1f}%)"),
        ("Tempo total", f"{r.tempo_total} ticks"),
        ("Tempo médio", f"{r.tempo_medio:.1f} ticks"),
        ("Espera média por pessoa", f"{r.espera_media:.1f} ticks"),
        ("Pico de fila", f"{r.pico_fila} pessoas"),
        ("Nós expandidos", r.nos_expandidos),
        ("Planejamentos / recálculos", f"{r.planejamentos} / {r.recalculos}"),
        ("Tempo gasto em busca", f"{r.tempo_busca_ms:.1f} ms"),
        ("Pico da fronteira de busca", r.pico_fronteira),
    ]
    if r.coordenacao:
        pares.append(("Reatribuições de saída", r.reatribuicoes))
    if r.pico_memoria_kb is not None:
        pares.append(("Pico de memória", f"{r.pico_memoria_kb:.0f} KB"))
    return pares


def mostrar_resumo(console: Console, sim: Simulacao, resultado: Resultado | None = None, detalhe: int = 0) -> None:
    resultado = resultado or sim.resultado()
    status = "[green]concluída[/green]" if resultado.completo else f"[red]incompleta[/red] ({sim.motivo_termino})"
    console.print(
        Panel(_tabela_chave_valor(_linhas_resultado(resultado)), title=f"Resultado · {status}", border_style="green", box=box.ROUNDED)
    )
    console.print(
        Panel(
            renderizar_mapa(sim, None, calor=True, compacto=_precisa_compacto(console, sim)),
            title="Mapa de gargalos (quanto mais vermelho, mais tempo de espera acumulado)",
            border_style="red",
            box=box.ROUNDED,
            expand=False,
        )
    )
    if detalhe > 0:
        console.print(tabela_pessoas(sim, detalhe))


def tabela_pessoas(sim: Simulacao, limite: int = 10) -> Table:
    """Desempenho individual (equivalente ao painel por carro do projeto de trânsito).

    Mostra as pessoas com mais tempo de espera até agora, que são as que melhor
    explicam onde a evacuação está sofrendo.
    """
    t = Table(
        title=f"Desempenho individual · {limite} pessoas com mais espera",
        box=box.SIMPLE_HEAD,
        header_style="bold",
    )
    for nome in ("ID", "Estado", "Saiu", "Passos", "Espera", "Buscas", "Recalc.", "Trocas", "Nós", "Último motivo"):
        t.add_column(nome, justify="left" if nome in ("Estado", "Último motivo") else "right")
    for p in sorted(sim.pessoas, key=lambda x: (-x.espera_total, x.id))[:limite]:
        t.add_row(
            str(p.id),
            p.estado.value,
            "—" if p.evacuada_em is None else str(p.evacuada_em),
            str(p.passos),
            str(p.espera_total),
            str(p.planejamentos + p.recalculos),
            str(p.recalculos),
            str(p.trocas_saida),
            str(p.nos_expandidos),
            p.ultimo_motivo or "—",
        )
    return t


def _destacar(valores: list[float], formatar: Callable[[float], str], melhor=min) -> list[Text]:
    alvo = melhor(valores)
    return [Text(formatar(v), style="bold green" if v == alvo and len(set(valores)) > 1 else "") for v in valores]


def tabela_resultados(resultados: list[Resultado], titulo: str) -> Table:
    """Comparação lado a lado de estratégias no mesmo cenário. O melhor valor fica em verde."""
    t = Table(title=titulo, box=box.SIMPLE_HEAD, header_style="bold cyan")
    for coluna in ("Estratégia", "Evac.", "Tempo total", "Tempo médio", "Espera média", "Pico fila", "Nós exp.", "Recálc.", "Busca (ms)", "Fronteira"):
        t.add_column(coluna, justify="left" if coluna == "Estratégia" else "right")
    colunas = [
        _destacar([r.pct_evacuado for r in resultados], lambda v: f"{v:.0f}%", max),
        _destacar([r.tempo_total for r in resultados], lambda v: f"{v:.0f}"),
        _destacar([r.tempo_medio for r in resultados], lambda v: f"{v:.1f}"),
        _destacar([r.espera_media for r in resultados], lambda v: f"{v:.1f}"),
        _destacar([r.pico_fila for r in resultados], lambda v: f"{v:.0f}"),
        _destacar([r.nos_expandidos for r in resultados], lambda v: f"{v:.0f}"),
        _destacar([r.recalculos for r in resultados], lambda v: f"{v:.0f}"),
        _destacar([r.tempo_busca_ms for r in resultados], lambda v: f"{v:.1f}"),
        _destacar([r.pico_fronteira for r in resultados], lambda v: f"{v:.0f}"),
    ]
    for i, r in enumerate(resultados):
        t.add_row(nome_estrategia(r.algoritmo, r.coordenacao), *[coluna[i] for coluna in colunas])
    return t


def _mdp(linha: dict, chave: str, casas: int = 1) -> str:
    media, desvio = linha.get(chave), linha.get(chave + "_dp")
    if media is None:
        return "—"
    return f"{media:.{casas}f}±{desvio:.{casas}f}"


def tabela_benchmark(linhas: list[dict], titulo: str) -> Table:
    """Resumo multi-seed: média±desvio e variação do tempo médio frente ao BFS."""
    base = {l["planta"]: l["tempo_medio"] for l in linhas if l["algoritmo"] == "bfs" and not l["coordenacao"]}
    t = Table(title=titulo, box=box.SIMPLE_HEAD, header_style="bold cyan")
    for coluna in ("Planta", "Estratégia", "Exec.", "Evac. %", "Tempo total", "Tempo médio", "Δ vs BFS", "Espera média", "Pico fila", "Nós exp.", "Recálc.", "Busca ms", "Mem. KB"):
        t.add_column(coluna, justify="left" if coluna in ("Planta", "Estratégia") else "right")
    for l in sorted(linhas, key=lambda x: (x["planta"], x["coordenacao"], x["algoritmo"])):
        ref = base.get(l["planta"])
        delta = Text("—")
        if ref and not (l["algoritmo"] == "bfs" and not l["coordenacao"]):
            variacao = 100 * (l["tempo_medio"] - ref) / ref
            delta = Text(f"{variacao:+.1f}%", style="green" if variacao < 0 else "red" if variacao > 0 else "")
        t.add_row(
            l["planta"],
            nome_estrategia(l["algoritmo"], l["coordenacao"]),
            f"{l['completas']}/{l['execucoes']}",
            f"{l['pct_evacuado']:.1f}",
            _mdp(l, "tempo_total"),
            _mdp(l, "tempo_medio"),
            delta,
            _mdp(l, "espera_media"),
            _mdp(l, "pico_fila"),
            _mdp(l, "nos_expandidos", 0),
            _mdp(l, "recalculos", 0),
            _mdp(l, "tempo_busca_ms"),
            _mdp(l, "pico_memoria_kb", 0),
        )
    return t
