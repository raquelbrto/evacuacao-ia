from __future__ import annotations

import random

from .modelos import Cenario, Celula, EventoBloqueio
from .plantas import Planta

JANELA_PADRAO = (5, 35) 

def _todos_alcancam_saida(planta: Planta, posicoes, bloqueadas: frozenset) -> bool:
    alcancaveis: set[Celula] = set()
    for saida in planta.saidas:
        alcancaveis.update(planta.distancias_a(saida, bloqueadas))
    return all(pos in alcancaveis for pos in posicoes)


def gerar_cenario(
    planta: Planta,
    pessoas: int,
    bloqueios: int,
    seed: int,
    janela: tuple[int, int] = JANELA_PADRAO,
) -> Cenario:

    if pessoas < 1:
        raise ValueError("É preciso pelo menos 1 pessoa.")
    if pessoas > len(planta.posicionaveis):
        raise ValueError(f"A planta {planta.nome!r} comporta no máximo {len(planta.posicionaveis)} pessoas.")
    if bloqueios < 0:
        raise ValueError("O número de bloqueios não pode ser negativo.")
    t0, t1 = janela
    if t0 < 1 or t1 < t0:
        raise ValueError("Janela de bloqueios inválida.")

    rng = random.Random(seed)
    posicoes = tuple(sorted(rng.sample(planta.posicionaveis, pessoas)))

    escolhidas: list[Celula] = []
    for quantidade in range(min(bloqueios, len(planta.candidatas_bloqueio)), 0, -1):
        for _ in range(200):
            candidatas = rng.sample(planta.candidatas_bloqueio, quantidade)
            if _todos_alcancam_saida(planta, posicoes, frozenset(candidatas)):
                escolhidas = candidatas
                break
        if escolhidas:
            break

    eventos = sorted((EventoBloqueio(rng.randint(t0, t1), cel) for cel in escolhidas), key=lambda e: (e.tick, e.celula))
    return Cenario(planta=planta.nome, seed=seed, posicoes=posicoes, eventos=tuple(eventos))
