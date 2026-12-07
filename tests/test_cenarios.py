import unittest

from src.cenarios import gerar_cenario
from src.plantas import obter_planta


class TestCenarios(unittest.TestCase):
    def setUp(self):
        self.planta = obter_planta("escritorio")

    def test_mesma_seed_gera_o_mesmo_cenario(self):
        a = gerar_cenario(self.planta, 60, 3, seed=7)
        b = gerar_cenario(self.planta, 60, 3, seed=7)
        c = gerar_cenario(self.planta, 60, 3, seed=8)
        self.assertEqual(a, b)
        self.assertNotEqual(a.posicoes, c.posicoes)

    def test_posicoes_validas_e_sem_repeticao(self):
        cen = gerar_cenario(self.planta, 120, 2, seed=1)
        self.assertEqual(len(cen.posicoes), 120)
        self.assertEqual(len(set(cen.posicoes)), 120)
        self.assertTrue(set(cen.posicoes) <= set(self.planta.posicionaveis))

    def test_bloqueios_nunca_isolam_ninguem(self):
        for seed in range(30):
            cen = gerar_cenario(self.planta, 150, 4, seed=seed)
            bloqueadas = frozenset(e.celula for e in cen.eventos)
            alcancaveis = set()
            for saida in self.planta.saidas:
                alcancaveis.update(self.planta.distancias_a(saida, bloqueadas))
            self.assertTrue(set(cen.posicoes) <= alcancaveis, f"seed {seed}")

    def test_eventos_dentro_da_janela_e_ordenados(self):
        cen = gerar_cenario(self.planta, 50, 3, seed=2, janela=(10, 20))
        ticks = [e.tick for e in cen.eventos]
        self.assertEqual(ticks, sorted(ticks))
        self.assertTrue(all(10 <= t <= 20 for t in ticks))
        self.assertLessEqual(len(cen.eventos), 3)

    def test_sem_bloqueios(self):
        self.assertEqual(gerar_cenario(self.planta, 10, 0, seed=1).eventos, ())

    def test_parametros_invalidos(self):
        with self.assertRaises(ValueError):
            gerar_cenario(self.planta, 0, 1, 1)
        with self.assertRaises(ValueError):
            gerar_cenario(self.planta, 10_000, 1, 1)
        with self.assertRaises(ValueError):
            gerar_cenario(self.planta, 10, -1, 1)
        with self.assertRaises(ValueError):
            gerar_cenario(self.planta, 10, 1, 1, janela=(0, 5))


if __name__ == "__main__":
    unittest.main()
