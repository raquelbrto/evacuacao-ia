"""Tipos compartilhados entre ambiente, agentes, simulação, métricas e interface."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping

Celula = tuple[int, int]  # (linha, coluna) na planta

ALGORITMOS_VALIDOS = ("bfs", "dfs", "ucs", "greedy", "astar")


class EstadoPessoa(str, Enum):
    PARADO = "parado"        # ainda não agiu
    MOVENDO = "movendo"      # andou no último tick
    ESPERANDO = "esperando"  # na fila: o destino estava cheio
    PRESO = "preso"          # nenhuma rota conhecida até uma saída
    EVACUADA = "evacuada"


class TipoAcao(str, Enum):
    MOVER = "mover"
    ESPERAR = "esperar"


@dataclass(frozen=True)
class Acao:
    """Intenção do agente. Quem decide se ela acontece é o ambiente."""

    tipo: TipoAcao
    destino: Celula | None = None
    desvio: bool = False  # passo lateral para destravar um congestionamento


@dataclass(frozen=True)
class Percepcao:
    """Tudo que a pessoa sabe sobre o ambiente em um tick (sensores do PEAS)."""

    tick: int
    pos: Celula
    bloqueios: frozenset            # células bloqueadas que ela percebe
    ocupacao: Mapping[Celula, int]  # ocupação das células ao alcance da visão
    saida_recomendada: Celula | None = None  # só existe com o coordenador


@dataclass(frozen=True)
class Config:
    """Parâmetros do comportamento dos agentes e da simulação."""

    algoritmo: str = "astar"
    coordenacao: bool = False
    raio_percepcao: int = 4       # alcance da visão, em passos no grafo
    paciencia: int = 3            # ticks na fila antes de recalcular (A*)
    peso_ocupacao: float = 3.0    # quanto a ocupação encarece uma aresta (UCS e A*)
    peso_heuristica: float = 1.0  # w do A* ponderado: f = g + w*h (w > 1 perde a garantia de otimalidade)
    fluxo_saida: int = 1          # pessoas por tick em cada célula de saída
    max_ticks: int = 600
    intervalo_coordenacao: int = 8
    limite_travado: int = 12      # ticks esperando até tentar um desvio

    def __post_init__(self) -> None:
        if self.algoritmo not in ALGORITMOS_VALIDOS:
            raise ValueError(f"Algoritmo inválido: {self.algoritmo!r}. Use um de {ALGORITMOS_VALIDOS}.")
        if self.raio_percepcao < 1:
            raise ValueError("raio_percepcao deve ser >= 1.")
        if self.fluxo_saida < 1 or self.max_ticks < 1 or self.paciencia < 1:
            raise ValueError("fluxo_saida, max_ticks e paciencia devem ser >= 1.")
        if self.intervalo_coordenacao < 1 or self.limite_travado < 1:
            raise ValueError("intervalo_coordenacao e limite_travado devem ser >= 1.")
        if self.peso_heuristica <= 0:
            raise ValueError("peso_heuristica deve ser > 0.")
        if self.peso_ocupacao < 0:
            raise ValueError("peso_ocupacao não pode ser negativo.")


@dataclass(frozen=True)
class EventoBloqueio:
    tick: int
    celula: Celula


@dataclass(frozen=True)
class Cenario:
    """Planta + população inicial + bloqueios. Independe do algoritmo, então
    pode ser reaproveitado para comparar estratégias em condições idênticas."""

    planta: str
    seed: int
    posicoes: tuple[Celula, ...]
    eventos: tuple[EventoBloqueio, ...]


@dataclass
class ResultadoBusca:
    caminho: list[Celula] | None  # inclui a célula inicial e o objetivo
    nos_expandidos: int
    custo: float
    pico_fronteira: int           # maior tamanho da fronteira (proxy de memória)


@dataclass
class Resultado:
    """Métricas de uma simulação completa (uma linha do CSV)."""

    planta: str
    seed: int
    algoritmo: str
    coordenacao: bool
    pessoas: int
    bloqueios: int
    evacuados: int
    pct_evacuado: float
    completo: bool
    ticks: int
    tempo_total: int
    tempo_medio: float
    espera_media: float
    pico_fila: int
    nos_expandidos: int
    planejamentos: int
    recalculos: int
    reatribuicoes: int
    tempo_busca_ms: float
    pico_fronteira: int
    pico_memoria_kb: float | None = None
