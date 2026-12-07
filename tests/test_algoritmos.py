import unittest

from src.algoritmos import ALGORITMOS, USA_OCUPACAO, a_estrela, bfs, dfs, gulosa, ucs
from src.modelos import ALGORITMOS_VALIDOS
from src.plantas import PLANTAS, Planta, obter_planta


def _grade_aberta(n=7):
    linhas = ["#" * (n + 2)] + ["#" + "." * n + "#" for _ in range(n)] + ["#" * (n + 2)]
    linhas[1] = "E" + linhas[1][1:]  # saída em (1,0)
    return Planta("aberta", linhas)


def _manhattan(alvo):
    return lambda n: abs(n[0] - alvo[0]) + abs(n[1] - alvo[1])


class TestAlgoritmos(unittest.TestCase):
    def setUp(self):
        self.planta = _grade_aberta()
        self.saida = (1, 0)
        self.inicio = (7, 7)

    def _buscar(self, algoritmo, bloqueados=frozenset()):
        p = self.planta
        vizinhos = lambda n: [v for v in p.vizinhos[n] if v not in bloqueados]
        return algoritmo(self.inicio, {self.saida}, vizinhos, lambda u, v: p.custo_base[v], _manhattan(self.saida))

    def test_registro_consistente(self):
        self.assertEqual(set(ALGORITMOS), set(ALGORITMOS_VALIDOS))
        self.assertEqual(set(USA_OCUPACAO), set(ALGORITMOS_VALIDOS))

    def test_bfs_e_astar_acham_o_menor_caminho(self):
        esperado = abs(self.inicio[0] - self.saida[0]) + abs(self.inicio[1] - self.saida[1])
        for alg in (bfs, a_estrela):
            r = self._buscar(alg)
            self.assertEqual(len(r.caminho) - 1, esperado)
            self.assertEqual(r.custo, esperado)
            self.assertEqual(r.caminho[0], self.inicio)
            self.assertEqual(r.caminho[-1], self.saida)

    def test_greedy_acha_um_caminho_valido(self):
        r = self._buscar(gulosa)
        self.assertEqual(r.caminho[-1], self.saida)
        for u, v in zip(r.caminho, r.caminho[1:]):
            self.assertIn(v, self.planta.vizinhos[u])

    def test_informadas_expandem_menos_que_bfs(self):
        n_bfs = self._buscar(bfs).nos_expandidos
        self.assertLess(self._buscar(a_estrela).nos_expandidos, n_bfs)
        self.assertLess(self._buscar(gulosa).nos_expandidos, n_bfs)

    def test_contorna_bloqueios(self):
        bloqueados = frozenset((r, 3) for r in range(1, 7))  # muro quase completo na coluna 3
        for alg in (bfs, a_estrela, gulosa):
            r = self._buscar(alg, bloqueados)
            self.assertIsNotNone(r.caminho)
            self.assertFalse(set(r.caminho) & bloqueados)

    def test_sem_caminho(self):
        bloqueados = frozenset((r, 3) for r in range(1, 8))
        for alg in (bfs, a_estrela, gulosa):
            r = self._buscar(alg, bloqueados)
            self.assertIsNone(r.caminho)
            self.assertGreater(r.nos_expandidos, 0)

    def test_astar_usa_custos_dinamicos_para_desviar_de_congestionamento(self):
        # duas rotas de A até Z: curta (via B) com custo alto, longa (via C, D) mais barata
        grafo = {"A": ["B", "C"], "B": ["Z"], "C": ["D"], "D": ["Z"], "Z": []}
        custos = {("A", "B"): 1, ("B", "Z"): 10, ("A", "C"): 1, ("C", "D"): 1, ("D", "Z"): 1}
        viz = lambda n: grafo[n]
        custo = lambda u, v: custos[(u, v)]
        r_astar = a_estrela("A", {"Z"}, viz, custo, lambda n: 0)
        r_bfs = bfs("A", {"Z"}, viz, custo)
        self.assertEqual(r_astar.caminho, ["A", "C", "D", "Z"])
        self.assertEqual(r_bfs.caminho, ["A", "B", "Z"])  # menos passos, mas mais caro
        self.assertEqual(r_astar.custo, 3)
        self.assertEqual(r_bfs.custo, 11)

    def test_pico_da_fronteira_e_registrado(self):
        for alg in (bfs, a_estrela, gulosa):
            self.assertGreaterEqual(self._buscar(alg).pico_fronteira, 1)


class TestAvaliacaoDosMetodos(unittest.TestCase):
    """Verificações no estilo do capítulo "Avaliação de Desempenho e Completude" da disciplina."""

    def setUp(self):
        self.planta = _grade_aberta()
        self.saida = (1, 0)
        self.inicio = (7, 7)

    def _buscar(self, algoritmo, objetivos=None, bloqueados=frozenset(), heuristica=None):
        p = self.planta
        vizinhos = lambda n: [v for v in p.vizinhos[n] if v not in bloqueados]
        return algoritmo(
            self.inicio,
            objetivos or {self.saida},
            vizinhos,
            lambda u, v: p.custo_base[v],
            heuristica or _manhattan(self.saida),
        )

    # completude
    def test_objetivo_inalcancavel_devolve_sem_solucao_sem_travar(self):
        muro = {(r, 3) for r in range(1, 8)}  # corta a grade ao meio
        for alg in (bfs, dfs, ucs, gulosa, a_estrela):
            r = self._buscar(alg, bloqueados=muro)
            self.assertIsNone(r.caminho, alg.__name__)
            self.assertEqual(r.custo, float("inf"))

    def test_dfs_termina_em_grafo_com_ciclos(self):
        r = self._buscar(dfs)  # a grade aberta é cheia de ciclos
        self.assertIsNotNone(r.caminho)
        self.assertEqual(len(set(r.caminho)), len(r.caminho))  # sem células repetidas

    # otimalidade
    def test_dfs_acha_caminho_valido_mas_nao_otimo(self):
        r_dfs, r_bfs = self._buscar(dfs), self._buscar(bfs)
        self.assertEqual(r_dfs.caminho[0], self.inicio)
        self.assertEqual(r_dfs.caminho[-1], self.saida)
        self.assertGreater(r_dfs.custo, r_bfs.custo)

    def test_ucs_e_astar_tem_o_mesmo_custo_e_astar_expande_menos(self):
        r_ucs, r_astar = self._buscar(ucs), self._buscar(a_estrela)
        self.assertEqual(r_ucs.custo, r_astar.custo)
        self.assertLess(r_astar.nos_expandidos, r_ucs.nos_expandidos)

    def test_ucs_coincide_com_bfs_quando_os_custos_sao_iguais(self):
        self.assertEqual(self._buscar(ucs).custo, self._buscar(bfs).custo)

    # heurística
    def test_manhattan_e_admissivel_nas_plantas_embutidas(self):
        """h(n) <= custo real até a saída mais próxima, em todas as células caminháveis."""
        for nome in sorted(PLANTAS):
            planta = obter_planta(nome)
            for saida in planta.saidas:
                real = planta.distancias_a(saida, frozenset())
                for no, d in real.items():
                    self.assertLessEqual(abs(no[0] - saida[0]) + abs(no[1] - saida[1]), d, (nome, no))

    def test_heuristica_ponderada_expande_menos_e_pode_perder_otimalidade(self):
        h = _manhattan(self.saida)
        normal = self._buscar(a_estrela)
        ponderado = self._buscar(a_estrela, heuristica=lambda n: 5 * h(n))
        self.assertLessEqual(ponderado.nos_expandidos, normal.nos_expandidos)
        self.assertGreaterEqual(ponderado.custo, normal.custo)


if __name__ == "__main__":
    unittest.main()
