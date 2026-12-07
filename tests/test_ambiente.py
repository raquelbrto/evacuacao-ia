import unittest

from src.ambiente import Ambiente
from src.modelos import Config
from src.plantas import Planta


class TestAmbiente(unittest.TestCase):
    def setUp(self):
        self.planta = Planta.de_texto("t", "######\n#..DE#\n######")
        self.amb = Ambiente(self.planta, fluxo_saida=1)

    def test_capacidade_das_celulas(self):
        self.amb.colocar((1, 1))
        self.amb.colocar((1, 1))
        with self.assertRaises(ValueError):
            self.amb.colocar((1, 1))  
        self.amb.colocar((1, 3))
        with self.assertRaises(ValueError):
            self.amb.colocar((1, 3)) 

    def test_nao_coloca_em_saida_ou_parede(self):
        for celula in ((1, 4), (0, 0)):
            with self.assertRaises(ValueError):
                self.amb.colocar(celula)

    def test_movimento_respeita_capacidade(self):
        self.amb.colocar((1, 2))
        self.amb.colocar((1, 2))
        self.amb.colocar((1, 3))
        self.assertFalse(self.amb.tentar_mover((1, 2), (1, 3))) 
        self.assertTrue(self.amb.tentar_mover((1, 3), (1, 4)))   
        self.assertTrue(self.amb.tentar_mover((1, 2), (1, 3)))  
        self.assertEqual(self.amb.evacuados, 1)
        self.assertEqual(self.amb.presentes(), 2)

    def test_saida_passa_uma_pessoa_por_tick(self):
        planta = Planta.de_texto("t", "######\n#.DE.#\n######")
        amb = Ambiente(planta, fluxo_saida=1)
        amb.colocar((1, 2))
        amb.iniciar_tick()
        self.assertTrue(amb.tentar_mover((1, 2), (1, 3)))
        amb.colocar((1, 4))
        self.assertFalse(amb.tentar_mover((1, 4), (1, 3)))  
        amb.iniciar_tick()
        self.assertTrue(amb.tentar_mover((1, 4), (1, 3)))
        self.assertEqual(amb.evacuados, 2)
        self.assertEqual(amb.evacuados_por_saida[(1, 3)], 2)

    def test_bloqueio_impede_entrada(self):
        self.amb.colocar((1, 2))
        self.assertTrue(self.amb.bloquear((1, 3)))
        self.assertFalse(self.amb.bloquear((1, 3)))  
        self.assertFalse(self.amb.bloquear((0, 0)))  
        self.assertFalse(self.amb.tentar_mover((1, 2), (1, 3)))
        self.assertEqual(self.amb.versao_bloqueios, 1)

    def test_movimento_so_para_vizinhas(self):
        self.amb.colocar((1, 1))
        with self.assertRaises(ValueError):
            self.amb.tentar_mover((1, 1), (1, 3))

    def test_percepcao_local(self):
        self.amb.colocar((1, 2))
        self.amb.bloquear((1, 3))
        bloqueios, ocupacao = self.amb.percepcao_local((1, 1), 2)
        self.assertEqual(bloqueios, frozenset({(1, 3)}))
        self.assertEqual(ocupacao, {(1, 2): 1})
        bloqueios, _ = self.amb.percepcao_local((1, 1), 1)
        self.assertEqual(bloqueios, frozenset()) 


class TestConfig(unittest.TestCase):
    def test_validacao(self):
        with self.assertRaises(ValueError):
            Config(algoritmo="inexistente")
        with self.assertRaises(ValueError):
            Config(raio_percepcao=0)
        with self.assertRaises(ValueError):
            Config(peso_heuristica=0)
        with self.assertRaises(ValueError):
            Config(peso_ocupacao=-1)
        self.assertEqual(Config().algoritmo, "astar")


if __name__ == "__main__":
    unittest.main()
