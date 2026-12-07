"""Algoritmos de busca em grafo: BFS, DFS, UCS, Greedy Best-First e A*.

Todos compartilham a mesma assinatura para serem trocados sem mexer no agente:

    busca(inicio, objetivos, vizinhos, custo, heuristica) -> ResultadoBusca

* `objetivos`   conjunto de células-alvo (várias saídas); vale chegar a qualquer uma.
* `vizinhos(n)` células alcançáveis a partir de n (já sem os bloqueios conhecidos).
* `custo(u,v)`  custo da aresta u->v (UCS e A* usam na decisão; os demais só somam no fim).
* `heuristica(n)` estimativa do custo restante até o objetivo mais próximo.

`nos_expandidos` conta os nós retirados da fronteira e `pico_fronteira` o maior
tamanho que ela atingiu, que serve de medida de memória da busca.
"""
from __future__ import annotations

import heapq
from collections import deque
from typing import Callable, Iterable

from .modelos import Celula, ResultadoBusca

Vizinhos = Callable[[Celula], Iterable[Celula]]
Custo = Callable[[Celula, Celula], float]
Heuristica = Callable[[Celula], float]


def _caminho(pais: dict[Celula, Celula | None], no: Celula) -> list[Celula]:
    caminho = []
    atual: Celula | None = no
    while atual is not None:
        caminho.append(atual)
        atual = pais[atual]
    caminho.reverse()
    return caminho


def _custo_total(caminho: list[Celula], custo: Custo) -> float:
    return sum(custo(u, v) for u, v in zip(caminho, caminho[1:]))


def bfs(inicio, objetivos, vizinhos, custo, heuristica=None) -> ResultadoBusca:
    """Busca em largura: menor número de passos, sem informação do problema."""
    fronteira = deque([inicio])
    pais: dict[Celula, Celula | None] = {inicio: None}
    nos = 0
    pico = 1
    while fronteira:
        no = fronteira.popleft()
        nos += 1
        if no in objetivos:
            caminho = _caminho(pais, no)
            return ResultadoBusca(caminho, nos, _custo_total(caminho, custo), pico)
        for viz in vizinhos(no):
            if viz not in pais:
                pais[viz] = no
                fronteira.append(viz)
        pico = max(pico, len(fronteira))
    return ResultadoBusca(None, nos, float("inf"), pico)


def dfs(inicio, objetivos, vizinhos, custo, heuristica=None) -> ResultadoBusca:
    """Busca em profundidade (pilha LIFO, com conjunto de visitados).

    Pouca memória, mas não garante o menor caminho: costuma dar voltas enormes.
    O teste de objetivo ocorre na retirada da pilha (como no material da disciplina).
    """
    pilha: list[tuple[Celula, Celula | None]] = [(inicio, None)]
    pais: dict[Celula, Celula | None] = {}
    nos = 0
    pico = 1
    while pilha:
        no, pai = pilha.pop()
        if no in pais:
            continue
        pais[no] = pai
        nos += 1
        if no in objetivos:
            caminho = _caminho(pais, no)
            return ResultadoBusca(caminho, nos, _custo_total(caminho, custo), pico)
        # invertido para que o primeiro vizinho da lista seja explorado primeiro
        for viz in reversed(list(vizinhos(no))):
            if viz not in pais:
                pilha.append((viz, no))
        pico = max(pico, len(pilha))
    return ResultadoBusca(None, nos, float("inf"), pico)


def ucs(inicio, objetivos, vizinhos, custo, heuristica=None) -> ResultadoBusca:
    """Busca de custo uniforme: A* com h(n) = 0. Ótima para o custo dado, mas expande mais nós."""
    return a_estrela(inicio, objetivos, vizinhos, custo, lambda _n: 0.0)


def a_estrela(inicio, objetivos, vizinhos, custo, heuristica) -> ResultadoBusca:
    """A*: f(n) = g(n) + h(n). Ótimo com heurística admissível."""
    g = {inicio: 0.0}
    pais: dict[Celula, Celula | None] = {inicio: None}
    contador = 0
    # desempate por maior g: entre nós com o mesmo f, prefere os mais fundos (mais perto do objetivo)
    aberta = [(heuristica(inicio), -0.0, contador, inicio)]
    fechados: set[Celula] = set()
    nos = 0
    pico = 1
    while aberta:
        _, _, _, no = heapq.heappop(aberta)
        if no in fechados:
            continue
        fechados.add(no)
        nos += 1
        if no in objetivos:
            caminho = _caminho(pais, no)
            return ResultadoBusca(caminho, nos, g[no], pico)
        for viz in vizinhos(no):
            novo_g = g[no] + custo(no, viz)
            if viz not in g or novo_g < g[viz] - 1e-12:
                g[viz] = novo_g
                pais[viz] = no
                contador += 1
                heapq.heappush(aberta, (novo_g + heuristica(viz), -novo_g, contador, viz))
        pico = max(pico, len(aberta))
    return ResultadoBusca(None, nos, float("inf"), pico)


def gulosa(inicio, objetivos, vizinhos, custo, heuristica) -> ResultadoBusca:
    """Greedy Best-First: só olha h(n). Rápida, mas não garante o menor caminho."""
    visitados = {inicio}
    pais: dict[Celula, Celula | None] = {inicio: None}
    contador = 0
    aberta = [(heuristica(inicio), contador, inicio)]
    nos = 0
    pico = 1
    while aberta:
        _, _, no = heapq.heappop(aberta)
        nos += 1
        if no in objetivos:
            caminho = _caminho(pais, no)
            return ResultadoBusca(caminho, nos, _custo_total(caminho, custo), pico)
        for viz in vizinhos(no):
            if viz not in visitados:
                visitados.add(viz)
                pais[viz] = no
                contador += 1
                heapq.heappush(aberta, (heuristica(viz), contador, viz))
        pico = max(pico, len(aberta))
    return ResultadoBusca(None, nos, float("inf"), pico)


ALGORITMOS = {"bfs": bfs, "dfs": dfs, "ucs": ucs, "greedy": gulosa, "astar": a_estrela}

# UCS e A* usam a ocupação percebida no custo das arestas e replaneja nas filas.
USA_OCUPACAO = {"bfs": False, "dfs": False, "ucs": True, "greedy": False, "astar": True}

NOMES = {"bfs": "BFS", "dfs": "DFS", "ucs": "UCS", "greedy": "Greedy", "astar": "A*"}
