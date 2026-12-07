import unittest
from dataclasses import replace

from src.cenarios import gerar_cenario
from src.modelos import ALGORITMOS_VALIDOS, Cenario, Config
from src.plantas import Planta, obter_planta
from src.simulacao import Simulacao, executar_cenario


def _checar_invariantes(teste, sim):
    amb = sim.ambiente
    contagem = {}
    for p in sim.pessoas:
        if not p.evacuada:
            contagem[p.pos] = contagem.get(p.pos, 0) + 1
    teste.assertEqual(contagem, amb.ocupacao)                              # ocupação coerente com as pessoas
    teste.assertEqual(amb.presentes() + amb.evacuados, len(sim.pessoas))   # ninguém some nem aparece
    for cel, n in amb.ocupacao.items():
        teste.assertLessEqual(n, sim.planta.capacidade[cel])               # capacidade nunca é violada
    for cel, lista in sim._ocupantes.items():
        teste.assertEqual(len(lista), amb.ocupacao.get(cel, 0))


class TestSimulacao(unittest.TestCase):
    def test_invariantes_em_todos_os_ticks(self):
        planta = obter_planta("escritorio")
        cenario = gerar_cenario(planta, 130, 3, seed=4)
        for algoritmo in ALGORITMOS_VALIDOS:
            for coordenacao in (False, True):
                sim = Simulacao(planta, cenario, Config(algoritmo=algoritmo, coordenacao=coordenacao))
                while not sim.terminada:
                    sim.passo()
                    _checar_invariantes(self, sim)

    def test_todos_evacuam_sem_bloqueios(self):
        for nome in ("escritorio", "escola"):
            planta = obter_planta(nome)
            cenario = gerar_cenario(planta, 80, 0, seed=3)
            for algoritmo in ALGORITMOS_VALIDOS:
                r = executar_cenario(planta, cenario, Config(algoritmo=algoritmo))
                self.assertTrue(r.completo, f"{nome}/{algoritmo}")
                self.assertEqual(r.evacuados, 80)
                self.assertEqual(r.pct_evacuado, 100.0)

    def test_todos_evacuam_com_bloqueios(self):
        planta = obter_planta("escola")
        for seed in range(1, 6):
            cenario = gerar_cenario(planta, 100, 3, seed)
            for algoritmo in ALGORITMOS_VALIDOS:
                for coordenacao in (False, True):
                    r = executar_cenario(planta, cenario, Config(algoritmo=algoritmo, coordenacao=coordenacao))
                    self.assertTrue(r.completo, f"seed {seed} {algoritmo} coord={coordenacao}")

    def test_determinismo(self):
        planta = obter_planta("escritorio")
        cenario = gerar_cenario(planta, 90, 2, seed=11)
        cfg = Config(algoritmo="astar", coordenacao=True)
        a = executar_cenario(planta, cenario, cfg)
        b = executar_cenario(planta, cenario, cfg)
        # tudo igual, exceto o tempo de relógio gasto nas buscas
        self.assertEqual(replace(a, tempo_busca_ms=0), replace(b, tempo_busca_ms=0))

    def test_comparacao_justa_mesmo_cenario(self):
        planta = obter_planta("escritorio")
        cenario = gerar_cenario(planta, 70, 2, seed=5)
        resultados = [executar_cenario(planta, cenario, Config(algoritmo=a)) for a in ALGORITMOS_VALIDOS]
        self.assertEqual({r.pessoas for r in resultados}, {70})
        self.assertEqual({r.seed for r in resultados}, {5})
        for r in resultados:  # só contam os bloqueios que chegaram a acontecer antes do fim
            self.assertEqual(r.bloqueios, sum(1 for e in cenario.eventos if e.tick <= r.ticks))

    def test_pessoas_bloqueadas_ficam_sem_rota_e_a_simulacao_termina(self):
        planta = Planta.de_texto("t", "#####\n#.D.E\n#####")
        cenario = Cenario("t", 1, ((1, 1),), ())
        sim = Simulacao(planta, cenario, Config())
        sim.bloquear_agora((1, 4))  # única saída bloqueada antes de começar
        sim.executar()
        self.assertEqual(sim.motivo_termino, "pessoas sem rota até uma saída")
        r = sim.resultado()
        self.assertFalse(r.completo)
        self.assertEqual(r.evacuados, 0)

    def test_limite_de_ticks(self):
        planta = obter_planta("escritorio")
        cenario = gerar_cenario(planta, 100, 0, seed=1)
        r = executar_cenario(planta, cenario, Config(max_ticks=3))
        self.assertFalse(r.completo)
        self.assertEqual(r.ticks, 3)
        self.assertEqual(r.tempo_total, 3)

    def test_unica_saida_aberta_recebe_todos(self):
        planta = obter_planta("escritorio")
        cenario = gerar_cenario(planta, 40, 0, seed=2)
        for coordenacao in (False, True):
            sim = Simulacao(planta, cenario, Config(coordenacao=coordenacao))
            for saida in planta.saidas[:-1]:
                sim.bloquear_agora(saida)
            sim.executar()
            self.assertTrue(sim.resultado().completo)
            self.assertEqual(set(sim.ambiente.evacuados_por_saida), {planta.saidas[-1]})

    def test_pessoas_de_frente_trocam_de_lugar(self):
        # corredor só de portas (capacidade 1): sem troca, dois a dois travariam para sempre
        planta = Planta.de_texto("t", "########\nEDDDDDDE\n########")
        cenario = Cenario("t", 1, ((1, 3), (1, 4)), ())
        sim = Simulacao(planta, cenario, Config())
        a, b = sim.pessoas
        a.planejamentos = b.planejamentos = 1
        a.caminho, a.objetivo = [(1, 4), (1, 5), (1, 6), (1, 7)], (1, 7)
        b.caminho, b.objetivo = [(1, 3), (1, 2), (1, 1), (1, 0)], (1, 0)
        sim.passo()
        self.assertEqual((a.pos, b.pos), ((1, 4), (1, 3)))
        self.assertEqual(sim.trocas, 1)
        _checar_invariantes(self, sim)
        sim.executar()
        self.assertTrue(sim.resultado().completo)

    def test_medicao_de_memoria(self):
        planta = obter_planta("escritorio")
        cenario = gerar_cenario(planta, 30, 1, seed=1)
        r = executar_cenario(planta, cenario, Config(), medir_memoria=True)
        self.assertGreater(r.pico_memoria_kb, 0)
        self.assertIsNone(executar_cenario(planta, cenario, Config()).pico_memoria_kb)


class TestCoordenador(unittest.TestCase):
    def test_recomenda_varias_saidas_para_equilibrar_a_carga(self):
        planta = obter_planta("escritorio")
        cenario = gerar_cenario(planta, 140, 0, seed=6)
        sim = Simulacao(planta, cenario, Config(coordenacao=True))
        sim.passo()
        usadas = set(sim.coordenador.recomendacoes.values())
        self.assertGreaterEqual(len(usadas), 3)
        self.assertEqual(len(sim.coordenador.recomendacoes), 140)

    def test_nao_recomenda_saida_bloqueada(self):
        planta = obter_planta("escritorio")
        cenario = gerar_cenario(planta, 60, 0, seed=6)
        sim = Simulacao(planta, cenario, Config(coordenacao=True))
        bloqueada = planta.saidas[0]
        sim.bloquear_agora(bloqueada)
        sim.passo()
        self.assertNotIn(bloqueada, set(sim.coordenador.recomendacoes.values()))

    def test_coordenador_reduz_espera_em_cenario_desequilibrado(self):
        # população concentrada no corredor: sem coordenação todos escolhem a saída mais próxima
        planta = obter_planta("escola")
        ganhos = 0
        for seed in range(1, 6):
            cenario = gerar_cenario(planta, 140, 2, seed)
            sem = executar_cenario(planta, cenario, Config(algoritmo="astar"))
            com = executar_cenario(planta, cenario, Config(algoritmo="astar", coordenacao=True))
            ganhos += com.tempo_medio < sem.tempo_medio
        self.assertGreaterEqual(ganhos, 4)


if __name__ == "__main__":
    unittest.main()
