"""Coordenador: recomenda saídas menos congestionadas e avisa dos bloqueios.

É a extensão de fluxo adaptativo do projeto, equivalente ao semáforo
inteligente do simulador de trânsito. Com ele ligado, as pessoas ganham duas
informações globais que não conseguiriam perceber sozinhas:

1. quais células estão bloqueadas em qualquer parte da planta; e
2. uma saída recomendada, escolhida para equilibrar a carga entre as saídas.

A estimativa de tempo de uma pessoa até a saída s é max(distância, carga/fluxo):
chegar lá leva `distância` ticks e a fila de s só anda `fluxo` pessoas por tick.
"""
from __future__ import annotations

from typing import Iterable

from .ambiente import Ambiente
from .modelos import Celula
from .plantas import Planta

INFINITO = float("inf")


class Coordenador:
    def __init__(self, planta: Planta, fluxo_saida: int, intervalo: int = 8, margem: float = 3.0) -> None:
        self.planta = planta
        self.fluxo = fluxo_saida
        self.intervalo = intervalo
        self.margem = margem  # histerese: só troca de saída se ganhar mais que isso
        self.recomendacoes: dict[int, Celula] = {}
        self.reatribuicoes = 0
        self._distancias: dict[Celula, dict[Celula, int]] = {}
        self._versao = -1

    def deve_atualizar(self, tick: int, versao_bloqueios: int) -> bool:
        return tick == 1 or tick % self.intervalo == 0 or versao_bloqueios != self._versao

    def _atualizar_distancias(self, ambiente: Ambiente) -> None:
        if ambiente.versao_bloqueios == self._versao:
            return
        bloqueadas = frozenset(ambiente.bloqueadas)
        self._distancias = {
            s: self.planta.distancias_a(s, bloqueadas) for s in self.planta.saidas if s not in bloqueadas
        }
        self._versao = ambiente.versao_bloqueios

    def atualizar(self, ambiente: Ambiente, pessoas: Iterable) -> None:
        """Recalcula as recomendações para todas as pessoas que ainda não saíram."""
        self._atualizar_distancias(ambiente)
        ativos = [p for p in pessoas if not p.evacuada]

        def mais_proxima(p) -> float:
            return min((d.get(p.pos, INFINITO) for d in self._distancias.values()), default=INFINITO)

        ativos.sort(key=lambda p: (mais_proxima(p), p.id))
        carga = {s: 0 for s in self._distancias}
        novas: dict[int, Celula] = {}
        for p in ativos:
            estimativas = {
                s: max(d[p.pos], carga[s] / self.fluxo) for s, d in self._distancias.items() if p.pos in d
            }
            if not estimativas:
                continue
            melhor = min(estimativas, key=lambda s: (estimativas[s], s))
            atual = self.recomendacoes.get(p.id)
            if atual in estimativas and estimativas[atual] <= estimativas[melhor] + self.margem:
                escolha = atual
            else:
                escolha = melhor
            if atual is not None and atual != escolha:
                self.reatribuicoes += 1
            novas[p.id] = escolha
            carga[escolha] += 1
        self.recomendacoes = novas
