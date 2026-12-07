from __future__ import annotations

from .modelos import Celula
from .plantas import Planta


class Ambiente:
    def __init__(self, planta: Planta, fluxo_saida: int = 1) -> None:
        self.planta = planta
        self.fluxo_saida = fluxo_saida
        self.ocupacao: dict[Celula, int] = {}
        self.bloqueadas: set[Celula] = set()
        self.versao_bloqueios = 0           
        self.evacuados = 0
        self.evacuados_por_saida: dict[Celula, int] = {}
        self.fila_acumulada: dict[Celula, int] = {} 
        self._fluxo_tick: dict[Celula, int] = {}

    def iniciar_tick(self) -> None:
        self._fluxo_tick.clear()

    def colocar(self, celula: Celula) -> None:

        if celula not in self.planta.tipo or celula in self.planta.conjunto_saidas:
            raise ValueError(f"Célula {celula} não aceita pessoas.")
        if self.ocupacao.get(celula, 0) >= self.planta.capacidade[celula]:
            raise ValueError(f"Célula {celula} já está na capacidade máxima.")
        self.ocupacao[celula] = self.ocupacao.get(celula, 0) + 1

    def bloquear(self, celula: Celula) -> bool:
        if celula not in self.planta.tipo or celula in self.bloqueadas:
            return False
        self.bloqueadas.add(celula)
        self.versao_bloqueios += 1
        return True

    def esta_bloqueada(self, celula: Celula) -> bool:
        return celula in self.bloqueadas

    def presentes(self) -> int:
        return sum(self.ocupacao.values())

    def registrar_espera(self, celula: Celula) -> None:
        self.fila_acumulada[celula] = self.fila_acumulada.get(celula, 0) + 1

    def percepcao_local(self, pos: Celula, raio: int) -> tuple[frozenset, dict[Celula, int]]:
        bloqueios = []
        ocupacao = {}
        for cel in self.planta.alcance(raio)[pos]:
            if cel in self.bloqueadas:
                bloqueios.append(cel)
            n = self.ocupacao.get(cel, 0)
            if n:
                ocupacao[cel] = n
        return frozenset(bloqueios), ocupacao


    def tentar_mover(self, origem: Celula, destino: Celula) -> bool:

        if destino not in self.planta.vizinhos[origem]:
            raise ValueError(f"{destino} não é vizinha de {origem}.")
        if destino in self.bloqueadas:
            return False
        if destino in self.planta.conjunto_saidas:
            if self._fluxo_tick.get(destino, 0) >= self.fluxo_saida:
                return False
            self._fluxo_tick[destino] = self._fluxo_tick.get(destino, 0) + 1
            self._sair(origem)
            self.evacuados += 1
            self.evacuados_por_saida[destino] = self.evacuados_por_saida.get(destino, 0) + 1
            return True
        if self.ocupacao.get(destino, 0) >= self.planta.capacidade[destino]:
            return False
        self._sair(origem)
        self.ocupacao[destino] = self.ocupacao.get(destino, 0) + 1
        return True

    def _sair(self, celula: Celula) -> None:
        n = self.ocupacao.get(celula, 0) - 1
        if n > 0:
            self.ocupacao[celula] = n
        else:
            self.ocupacao.pop(celula, None)
