import unittest

from src.plantas import PLANTAS, Planta, obter_planta


class TestPlantas(unittest.TestCase):
    def test_plantas_embutidas_sao_validas_e_conectadas(self):
        for nome in PLANTAS:
            planta = obter_planta(nome)
            self.assertGreaterEqual(len(planta.saidas), 2)
            alcancaveis = set()
            for saida in planta.saidas:
                alcancaveis.update(planta.distancias_a(saida))
            self.assertEqual(alcancaveis, set(planta.tipo), nome)

    def test_capacidade_e_tipos(self):
        planta = Planta.de_texto("t", "#####\nE.D,E\n#####")
        self.assertEqual(planta.capacidade[(1, 1)], 2)
        self.assertEqual(planta.capacidade[(1, 2)], 1) 
        self.assertEqual(planta.portas, ((1, 2),))
        self.assertEqual(planta.saidas, ((1, 0), (1, 4)))

    def test_planta_invalida(self):
        with self.assertRaises(ValueError):
            Planta.de_texto("x", "#####\n#.X.#\n#####")  
        with self.assertRaises(ValueError):
            Planta.de_texto("x", "#####\n#...#\n#####")
        with self.assertRaises(ValueError):
            obter_planta("planta-que-nao-existe")

    def test_alcance_usa_distancia_no_grafo_e_nao_atravessa_parede(self):
        planta = Planta.de_texto("t", "#########\n#..#,,,E#\n#########")
        visiveis = planta.alcance(3)[(1, 2)]
        self.assertIn((1, 1), visiveis)
        self.assertNotIn((1, 4), visiveis) 

    def test_distancias_nao_atravessam_outras_saidas(self):
        planta = Planta.de_texto("t", "#####\nE...E\n#####")
        dist = planta.distancias_a((1, 0))
        self.assertNotIn((1, 4), dist)
        self.assertEqual(dist[(1, 3)], 3)

    def test_distancias_evitam_bloqueios(self):
        planta = Planta.de_texto("t", "#####\nE...#\n#...#\n#####")
        livre = planta.distancias_a((1, 0))
        com_bloqueio = planta.distancias_a((1, 0), frozenset({(1, 1)}))
        self.assertEqual(livre[(1, 3)], 3)
        self.assertEqual(com_bloqueio.get((1, 3)), None) 


if __name__ == "__main__":
    unittest.main()
