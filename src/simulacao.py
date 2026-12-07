"""Laço principal da simulação, em passos discretos (ticks).

Em cada tick:
  1. eventos de bloqueio agendados acontecem;
  2. o coordenador (se ligado) atualiza as recomendações;
  3. as pessoas ainda no prédio agem em ordem aleatória (mesma seed = mesma ordem);
  4. o ambiente aceita ou recusa cada movimento (capacidade, bloqueio, fluxo).
"""
from __future__ import annotations

import random
import tracemalloc
from collections import deque

from .agentes import AgentePessoa
from .ambiente import Ambiente
from .coordenador import Coordenador
from .modelos import Celula, Cenario, Config, EstadoPessoa, Percepcao, Resultado, TipoAcao
from .plantas import Planta


class Simulacao:
    def __init__(self, planta: Planta, cenario: Cenario, config: Config | None = None) -> None:
        self.planta = planta
        self.cenario = cenario
        self.config = config or Config()
        self.ambiente = Ambiente(planta, self.config.fluxo_saida)
        self.rng = random.Random(cenario.seed * 7919 + 13)

        self.pessoas: list[AgentePessoa] = []
        for i, pos in enumerate(cenario.posicoes):
            self.ambiente.colocar(pos)
            self.pessoas.append(
                AgentePessoa(i, pos, planta, self.config, random.Random(cenario.seed * 104729 + i))
            )
        self._ocupantes: dict[Celula, list[AgentePessoa]] = {}
        for pessoa in self.pessoas:
            self._ocupantes.setdefault(pessoa.pos, []).append(pessoa)
        self.trocas = 0  # pessoas que trocaram de lugar em corredores com fluxo oposto
        self.coordenador = (
            Coordenador(planta, self.config.fluxo_saida, self.config.intervalo_coordenacao)
            if self.config.coordenacao
            else None
        )

        self.tick = 0
        self.motivo_termino: str | None = None
        self.log: deque[tuple[int, str]] = deque(maxlen=200)
        self.fila_por_tick: list[int] = []
        self.evacuados_por_tick: list[int] = []
        self.pico_fila = 0
        self.ultima_evacuacao = 0
        self._eventos = sorted(cenario.eventos, key=lambda e: (e.tick, e.celula))
        self._marcos = [25, 50, 75, 100]

    # ---------------------------------------------------------------- estado
    @property
    def terminada(self) -> bool:
        return self.motivo_termino is not None

    @property
    def ativas(self) -> list[AgentePessoa]:
        return [p for p in self.pessoas if not p.evacuada]

    def registrar(self, texto: str) -> None:
        self.log.append((self.tick, texto))

    def bloquear_agora(self, celula: Celula) -> bool:
        """Bloqueio manual (usado no modo passo a passo)."""
        ok = self.ambiente.bloquear(celula)
        if ok:
            self.registrar(f"Bloqueio manual em {celula}")
        return ok

    # ----------------------------------------------------------------- passo
    def passo(self) -> None:
        if self.terminada:
            return
        self.tick += 1
        t = self.tick
        amb = self.ambiente
        amb.iniciar_tick()

        while self._eventos and self._eventos[0].tick <= t:
            evento = self._eventos.pop(0)
            if amb.bloquear(evento.celula):
                self.registrar(f"Bloqueio em {evento.celula}")

        ativos = self.ativas
        if self.coordenador and self.coordenador.deve_atualizar(t, amb.versao_bloqueios):
            antes = self.coordenador.reatribuicoes
            self.coordenador.atualizar(amb, ativos)
            trocas = self.coordenador.reatribuicoes - antes
            if trocas and t > 1:
                self.registrar(f"Coordenador redistribuiu {trocas} pessoa(s) entre as saídas")

        bloqueios_globais = frozenset(amb.bloqueadas) if self.coordenador else None
        raio = self.config.raio_percepcao
        self.rng.shuffle(ativos)

        fila = 0
        agiram: set[int] = set()  # quem já usou a vez neste tick (por ação própria ou por troca)
        for p in ativos:
            if p.id in agiram:
                continue
            agiram.add(p.id)
            bloqueios, ocupacao = amb.percepcao_local(p.pos, raio)
            if bloqueios_globais is not None:
                bloqueios = bloqueios_globais
            rec = self.coordenador.recomendacoes.get(p.id) if self.coordenador else None
            acao = p.agir(Percepcao(t, p.pos, bloqueios, ocupacao, rec))
            if acao.tipo is TipoAcao.MOVER:
                origem, destino = p.pos, acao.destino
                if amb.tentar_mover(origem, destino):
                    saiu = destino in self.planta.conjunto_saidas
                    self._ocupantes[origem].remove(p)
                    if not saiu:
                        self._ocupantes.setdefault(destino, []).append(p)
                    p.mover_para(destino, t, saiu)
                    if saiu:
                        self.ultima_evacuacao = t
                    continue
                parceiro = self._parceiro_de_troca(p, origem, destino, agiram)
                if parceiro is not None:
                    self._trocar(p, parceiro, t)
                    agiram.add(parceiro.id)
                else:
                    p.recusado()
                    amb.registrar_espera(origem)
                    fila += 1
            else:
                p.sem_rota()

        self.fila_por_tick.append(fila)
        self.evacuados_por_tick.append(amb.evacuados)
        self.pico_fila = max(self.pico_fila, fila)
        self._registrar_marcos()
        self._verificar_termino()

    def _parceiro_de_troca(self, p: AgentePessoa, origem: Celula, destino: Celula, agiram: set[int]):
        """Alguém no destino que ainda não agiu e quer vir exatamente para a minha célula."""
        if destino in self.planta.conjunto_saidas or destino in self.ambiente.bloqueadas:
            return None
        for q in self._ocupantes.get(destino, ()):
            if q.id not in agiram and q.caminho and q.caminho[0] == origem:
                return q
        return None

    def _trocar(self, p: AgentePessoa, q: AgentePessoa, tick: int) -> None:
        """Duas pessoas de frente uma para a outra trocam de lugar (a ocupação não muda)."""
        a, b = p.pos, q.pos
        self._ocupantes[a].remove(p)
        self._ocupantes[b].remove(q)
        self._ocupantes[a].append(q)
        self._ocupantes[b].append(p)
        p.mover_para(b, tick, False)
        q.mover_para(a, tick, False)
        self.trocas += 1

    def _registrar_marcos(self) -> None:
        pct = 100 * self.ambiente.evacuados / len(self.pessoas)
        while self._marcos and pct >= self._marcos[0]:
            self.registrar(f"{self._marcos.pop(0)}% das pessoas evacuadas")

    def _verificar_termino(self) -> None:
        restantes = self.ativas
        if not restantes:
            self.motivo_termino = "todos evacuados"
        elif self.tick >= self.config.max_ticks:
            self.motivo_termino = "tempo esgotado"
        elif not self._eventos and all(p.estado is EstadoPessoa.PRESO for p in restantes):
            self.motivo_termino = "pessoas sem rota até uma saída"

    def executar(self) -> None:
        while not self.terminada:
            self.passo()

    # ------------------------------------------------------------- resultado
    def resultado(self, pico_memoria_kb: float | None = None) -> Resultado:
        from .metricas import construir_resultado

        return construir_resultado(self, pico_memoria_kb)


def executar_cenario(
    planta: Planta, cenario: Cenario, config: Config | None = None, medir_memoria: bool = False
) -> Resultado:
    """Roda um cenário até o fim e devolve as métricas."""
    iniciou_trace = medir_memoria and not tracemalloc.is_tracing()
    if iniciou_trace:
        tracemalloc.start()
    try:
        sim = Simulacao(planta, cenario, config)
        sim.executar()
        pico = tracemalloc.get_traced_memory()[1] / 1024 if medir_memoria else None
    finally:
        if iniciou_trace:
            tracemalloc.stop()
    return sim.resultado(pico)
