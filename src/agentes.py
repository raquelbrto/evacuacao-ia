"""Agente pessoa: percebe o entorno, escolhe uma saída, anda, espera e replaneja.

PEAS do agente pessoa
    Desempenho  alcançar uma saída com segurança e no menor tempo
    Ambiente    planta (grafo) com filas, capacidades e bloqueios
    Atuadores   mover, esperar, selecionar saída e replanejar a rota
    Sensores    vizinhos acessíveis, ocupação e bloqueios dentro do raio de visão

Arquitetura: agente baseado em objetivos com plano em cache. Ele só roda a
busca de novo quando algo invalida o plano (bloqueio no caminho, fila longa em
UCS/A*, recomendação do coordenador ou falta de rota).
"""
from __future__ import annotations

import random
import time

from .algoritmos import ALGORITMOS, USA_OCUPACAO
from .modelos import Acao, Celula, Config, EstadoPessoa, Percepcao, ResultadoBusca, TipoAcao
from .plantas import Planta

TENTAR_DE_NOVO_APOS = 5  # ticks entre tentativas quando não há rota


class AgentePessoa:
    def __init__(self, id: int, pos: Celula, planta: Planta, config: Config, rng: random.Random) -> None:
        self.id = id
        self.pos = pos
        self.planta = planta
        self.config = config
        self.rng = rng
        self.busca = ALGORITMOS[config.algoritmo]
        self.informada = USA_OCUPACAO[config.algoritmo]

        # conhecimento e plano
        self.conhecidos: set[Celula] = set()   # bloqueios que a pessoa já descobriu
        self.caminho: list[Celula] = []        # próximas células até a saída
        self.objetivo: Celula | None = None    # saída-alvo atual
        self.rec_aplicada: Celula | None = None
        self.sem_rota_flag = False   # a última busca não achou caminho
        self.proxima_tentativa = 0
        self.cooldown = 0

        # estado
        self.estado = EstadoPessoa.PARADO
        self.replanejou_agora = False
        self.ultimo_motivo = ""
        self.espera = 0          # ticks seguidos na fila
        self.evacuada_em: int | None = None

        # métricas
        self.espera_total = 0
        self.passos = 0
        self.planejamentos = 0
        self.recalculos = 0
        self.trocas_saida = 0
        self.nos_expandidos = 0
        self.tempo_busca = 0.0
        self.pico_fronteira = 0
        self.custo_plano = 0.0

    # -------------------------------------------------------------- decisão
    def agir(self, perc: Percepcao) -> Acao:
        self.replanejou_agora = False
        if self.cooldown > 0:
            self.cooldown -= 1
        self.conhecidos |= perc.bloqueios

        motivo = self._motivo_para_replanejar(perc)
        if motivo:
            self._planejar(perc, motivo)

        if not self.caminho:
            return Acao(TipoAcao.ESPERAR)

        if self.espera >= self.config.limite_travado:
            desvio = self._desvio(perc)
            if desvio is not None:
                return desvio
        return Acao(TipoAcao.MOVER, self.caminho[0])

    def _motivo_para_replanejar(self, perc: Percepcao) -> str | None:
        if self.objetivo is None:
            if self.planejamentos == 0:
                return "plano inicial"
            if perc.tick < self.proxima_tentativa:
                return None
            return "nova tentativa (sem rota)" if self.sem_rota_flag else "novo plano após desvio"
        if any(cel in self.conhecidos for cel in self.caminho):
            return "bloqueio no caminho"
        rec = perc.saida_recomendada
        if rec is not None and rec != self.rec_aplicada and rec not in self.conhecidos:
            return "recomendação do coordenador"
        if self.informada and self.espera >= self.config.paciencia and self.cooldown == 0:
            return "fila longa"
        return None

    def _objetivos(self, perc: Percepcao) -> frozenset:
        abertas = frozenset(s for s in self.planta.saidas if s not in self.conhecidos)
        rec = perc.saida_recomendada
        if rec is not None and rec in abertas:
            return frozenset({rec})
        return abertas

    def _planejar(self, perc: Percepcao, motivo: str) -> None:
        objetivos = self._objetivos(perc)
        resultado = self._buscar(perc, objetivos)
        if resultado.caminho is None and len(objetivos) == 1:
            # a saída recomendada não é alcançável: tenta qualquer outra saída aberta
            resultado = self._buscar(perc, frozenset(s for s in self.planta.saidas if s not in self.conhecidos))

        if self.planejamentos == 0:
            self.planejamentos = 1
        else:
            self.recalculos += 1
            if motivo == "recomendação do coordenador":
                self.trocas_saida += 1

        self.sem_rota_flag = not resultado.caminho
        if resultado.caminho:
            self.caminho = resultado.caminho[1:]
            self.objetivo = resultado.caminho[-1]
            self.custo_plano = resultado.custo
        else:
            self.caminho = []
            self.objetivo = None
            self.proxima_tentativa = perc.tick + TENTAR_DE_NOVO_APOS
        self.rec_aplicada = perc.saida_recomendada
        self.cooldown = 4 if motivo == "fila longa" else 0
        self.replanejou_agora = True
        self.ultimo_motivo = motivo

    def _buscar(self, perc: Percepcao, objetivos: frozenset) -> ResultadoBusca:
        if not objetivos:
            return ResultadoBusca(None, 0, float("inf"), 0)
        conhecidos = self.conhecidos
        planta = self.planta
        saidas = planta.conjunto_saidas
        capacidade = planta.capacidade
        custo_base = planta.custo_base
        ocupacao = perc.ocupacao
        peso = self.config.peso_ocupacao if self.informada else 0.0
        alvos = tuple(objetivos)

        def vizinhos(no: Celula):
            # nunca atravessa uma saída que não é o objetivo: quem chega nela já evacuou
            return [v for v in planta.vizinhos[no] if v not in conhecidos and (v in objetivos or v not in saidas)]

        def custo(_u: Celula, v: Celula) -> float:
            extra = peso * ocupacao.get(v, 0) / capacidade[v] if peso else 0.0
            return custo_base[v] + extra

        def heuristica(no: Celula) -> float:
            # Manhattan até a saída mais próxima; com peso_heuristica > 1 vira A* ponderado
            return self.config.peso_heuristica * min(abs(no[0] - a) + abs(no[1] - b) for a, b in alvos)

        inicio = time.perf_counter()
        resultado = self.busca(self.pos, objetivos, vizinhos, custo, heuristica)
        self.tempo_busca += time.perf_counter() - inicio
        self.nos_expandidos += resultado.nos_expandidos
        self.pico_fronteira = max(self.pico_fronteira, resultado.pico_fronteira)
        return resultado

    def _desvio(self, perc: Percepcao) -> Acao | None:
        """Passo lateral aleatório para destravar filas que não andam."""
        livres = [
            v
            for v in self.planta.vizinhos[self.pos]
            if v not in self.conhecidos
            and (v in self.planta.conjunto_saidas or perc.ocupacao.get(v, 0) < self.planta.capacidade[v])
            and v != (self.caminho[0] if self.caminho else None)
        ]
        if not livres:
            return None
        return Acao(TipoAcao.MOVER, self.rng.choice(livres), desvio=True)

    # ------------------------------------------- retorno do ambiente (feedback)
    def mover_para(self, destino: Celula, tick: int, saiu: bool) -> None:
        if self.caminho and destino == self.caminho[0]:
            self.caminho.pop(0)
        else:  # desvio: o plano antigo deixou de valer
            self.caminho = []
            self.objetivo = None
            self.proxima_tentativa = tick + 1
        self.pos = destino
        self.passos += 1
        self.espera = 0
        if saiu:
            self.estado = EstadoPessoa.EVACUADA
            self.evacuada_em = tick
        else:
            self.estado = EstadoPessoa.MOVENDO

    def recusado(self) -> None:
        self.espera += 1
        self.espera_total += 1
        self.estado = EstadoPessoa.ESPERANDO

    def sem_rota(self) -> None:
        self.estado = EstadoPessoa.PRESO

    @property
    def evacuada(self) -> bool:
        return self.estado is EstadoPessoa.EVACUADA
