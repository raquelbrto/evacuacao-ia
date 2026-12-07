""" Cada planta é um mapa de texto. Cada célula caminhável vira um nó e células
vizinhas (4 direções) são ligadas por arestas. Legenda do mapa:

    #  parede            .  piso de sala          ,  corredor
    D  porta (capacidade 1)                       E  saída
    (espaço) vazio, fora do prédio

A capacidade de cada nó limita quantas pessoas cabem nele ao mesmo tempo, e é
isso que faz as filas surgirem em portas e saídas.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path

from .modelos import Celula

PAREDE, VAZIO = "#", " "
PISO, CORREDOR, PORTA, SAIDA = ".", ",", "D", "E"

CAPACIDADE = {PISO: 2, CORREDOR: 2, PORTA: 1, SAIDA: 1}
CUSTO_BASE = {PISO: 1.0, CORREDOR: 1.0, PORTA: 1.0, SAIDA: 1.0}
DIRECOES = ((-1, 0), (1, 0), (0, -1), (0, 1))
CARACTERES_VALIDOS = set(CAPACIDADE) | {PAREDE, VAZIO}


class Planta:


    def __init__(self, nome: str, linhas: list[str]) -> None:
        linhas = [linha.rstrip("\r\n") for linha in linhas]
        while linhas and not linhas[-1].strip():
            linhas.pop()
        if not linhas:
            raise ValueError("A planta está vazia.")
        largura = max(len(linha) for linha in linhas)
        linhas = [linha.ljust(largura, VAZIO) for linha in linhas]
        invalidos = {ch for linha in linhas for ch in linha} - CARACTERES_VALIDOS
        if invalidos:
            raise ValueError(f"Caracteres inválidos na planta: {sorted(invalidos)}")

        self.nome = nome
        self.linhas: tuple[str, ...] = tuple(linhas)
        self.altura = len(linhas)
        self.largura = largura

        self.tipo: dict[Celula, str] = {
            (r, c): ch
            for r, linha in enumerate(linhas)
            for c, ch in enumerate(linha)
            if ch in CAPACIDADE
        }
        self.capacidade = {cel: CAPACIDADE[t] for cel, t in self.tipo.items()}
        self.custo_base = {cel: CUSTO_BASE[t] for cel, t in self.tipo.items()}
        self.vizinhos: dict[Celula, tuple[Celula, ...]] = {
            (r, c): tuple(
                (r + dr, c + dc) for dr, dc in DIRECOES if (r + dr, c + dc) in self.tipo
            )
            for (r, c) in self.tipo
        }

        self.saidas: tuple[Celula, ...] = tuple(sorted(c for c, t in self.tipo.items() if t == SAIDA))
        self.conjunto_saidas = frozenset(self.saidas)
        self.portas: tuple[Celula, ...] = tuple(sorted(c for c, t in self.tipo.items() if t == PORTA))
        self.posicionaveis: tuple[Celula, ...] = tuple(
            sorted(c for c, t in self.tipo.items() if t in (PISO, CORREDOR))
        )

        self.candidatas_bloqueio: tuple[Celula, ...] = tuple(
            sorted(c for c, t in self.tipo.items() if t in (PORTA, SAIDA, CORREDOR))
        )
        if not self.saidas:
            raise ValueError("A planta precisa ter pelo menos uma saída (E).")
        self._alcance: dict[int, dict[Celula, tuple[Celula, ...]]] = {}

  
    def alcance(self, raio: int) -> dict[Celula, tuple[Celula, ...]]:

        if raio not in self._alcance:
            tabela: dict[Celula, tuple[Celula, ...]] = {}
            for origem in self.tipo:
                vistos = {origem}
                fila = deque([(origem, 0)])
                while fila:
                    no, d = fila.popleft()
                    if d == raio:
                        continue
                    for viz in self.vizinhos[no]:
                        if viz not in vistos:
                            vistos.add(viz)
                            fila.append((viz, d + 1))
                tabela[origem] = tuple(sorted(vistos))
            self._alcance[raio] = tabela
        return self._alcance[raio]

    def distancias_a(self, alvo: Celula, bloqueadas=frozenset()) -> dict[Celula, int]:
  
        if alvo in bloqueadas:
            return {}
        dist = {alvo: 0}
        fila = deque([alvo])
        while fila:
            no = fila.popleft()
            for viz in self.vizinhos[no]:
                if viz in dist or viz in bloqueadas or viz in self.conjunto_saidas:
                    continue
                dist[viz] = dist[no] + 1
                fila.append(viz)
        return dist

    @classmethod
    def de_texto(cls, nome: str, texto: str) -> "Planta":
        return cls(nome, texto.splitlines())

    @classmethod
    def de_arquivo(cls, caminho: str | Path) -> "Planta":
        caminho = Path(caminho)
        return cls.de_texto(caminho.stem, caminho.read_text(encoding="utf-8"))

    def __repr__(self) -> str:
        return f"Planta({self.nome!r}, {self.altura}x{self.largura}, {len(self.tipo)} nós, {len(self.saidas)} saídas)"


def _grade(altura: int, largura: int) -> list[list[str]]:
    return [[PAREDE] * largura for _ in range(altura)]


def _para_planta(nome: str, grade: list[list[str]]) -> Planta:
    return Planta(nome, ["".join(linha) for linha in grade])


def construir_escritorio() -> Planta:
  
    g = _grade(14, 41)
    centros = [4, 12, 20, 28, 36]
    for k in range(5):
        c0 = 1 + 8 * k
        for r in [*range(1, 5), *range(9, 13)]:
            for c in range(c0, c0 + 7):
                g[r][c] = PISO
    for r in (6, 7):
        for c in range(1, 40):
            g[r][c] = CORREDOR
    for c in centros:
        g[5][c] = PORTA
        g[8][c] = PORTA
    for r in (6, 7):
        g[r][0] = SAIDA
        g[r][40] = SAIDA
    g[13][20] = SAIDA
    return _para_planta("escritorio", g)


def construir_escola() -> Planta:
    g = _grade(16, 49)
    colunas_salas = [(1, 11), (13, 23), (25, 35), (37, 47)]
    for c0, c1 in colunas_salas:
        for r in range(1, 6):
            for c in range(c0, c1 + 1):
                g[r][c] = PISO
    for c0, c1 in [(1, 11), (13, 35), (37, 47)]:
        for r in range(10, 15):
            for c in range(c0, c1 + 1):
                g[r][c] = PISO
    for r in (7, 8):
        for c in range(1, 48):
            g[r][c] = CORREDOR
    for c in (6, 18, 30, 42):
        g[6][c] = PORTA
    for c in (6, 18, 30, 42):
        g[9][c] = PORTA
    for r in (7, 8):
        g[r][0] = SAIDA
        g[r][48] = SAIDA
    g[15][24] = SAIDA
    return _para_planta("escola", g)


PLANTAS = {
    "escritorio": construir_escritorio,
    "escola": construir_escola,
}


def obter_planta(nome_ou_caminho: str) -> Planta:
    if nome_ou_caminho in PLANTAS:
        return PLANTAS[nome_ou_caminho]()
    caminho = Path(nome_ou_caminho)
    if caminho.is_file():
        return Planta.de_arquivo(caminho)
    raise ValueError(
        f"Planta desconhecida: {nome_ou_caminho!r}. Use uma de {sorted(PLANTAS)} ou o caminho de um arquivo .txt."
    )
