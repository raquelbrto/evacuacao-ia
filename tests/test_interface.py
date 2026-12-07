import io
import tempfile
import unittest
from pathlib import Path

try:
    from rich.console import Console
except ImportError:  # os testes da interface só rodam com o Rich instalado
    Console = None

from src.cenarios import gerar_cenario
from src.modelos import Config
from src.plantas import obter_planta
from src.simulacao import Simulacao


@unittest.skipIf(Console is None, "rich não instalado")
class TestInterface(unittest.TestCase):
    def setUp(self):
        from src import interface

        self.ui = interface
        self.planta = obter_planta("escritorio")
        self.sim = Simulacao(self.planta, gerar_cenario(self.planta, 60, 2, seed=2), Config())

    def _console(self, largura=140):
        return Console(file=io.StringIO(), width=largura, force_terminal=False, record=True)

    def test_mapa_tem_o_tamanho_da_planta(self):
        for _ in range(5):
            self.sim.passo()
        for compacto, fator in ((False, 2), (True, 1)):
            linhas = self.ui.renderizar_mapa(self.sim, compacto=compacto).plain.split("\n")
            self.assertEqual(len(linhas), self.planta.altura)
            self.assertTrue(all(len(l) == self.planta.largura * fator for l in linhas))

    def test_mapa_mostra_pessoas_bloqueios_e_rota(self):
        while self.sim.tick < 40 and not self.sim.terminada:
            self.sim.passo()
            if self.sim.ambiente.bloqueadas and self.sim.ativas:
                break
        foco = self.ui.escolher_foco(self.sim)
        texto = self.ui.renderizar_mapa(self.sim, foco, calor=True).plain
        self.assertIn("XX", texto)
        self.assertTrue("●" in texto or "◆" in texto)

    def test_quadro_completo_renderiza(self):
        for _ in range(8):
            self.sim.passo()
        console = self._console()
        console.print(self.ui.montar_quadro(self.sim, self.ui.escolher_foco(self.sim), calor=True))
        saida = console.export_text()
        for trecho in ("Métricas", "Pessoa em foco", "Eventos", "A*"):
            self.assertIn(trecho, saida)

    def test_executar_ao_vivo_ate_o_fim_e_resumo(self):
        console = self._console()
        self.ui.executar_ao_vivo(self.sim, console, fps=0)
        self.assertTrue(self.sim.terminada)
        self.ui.mostrar_resumo(console, self.sim)
        saida = console.export_text()
        self.assertIn("Resultado", saida)
        self.assertIn("Mapa de gargalos", saida)

    def test_interpretar_comando(self):
        f = self.ui.interpretar_comando
        self.assertEqual(f(""), ("avancar", (1,)))
        self.assertEqual(f("10"), ("avancar", (10,)))
        self.assertEqual(f("b 6 20"), ("bloquear", (6, 20)))
        self.assertEqual(f("f 3"), ("foco", (3,)))
        self.assertEqual(f("C"), ("calor", ()))
        self.assertEqual(f("r"), ("rodar", ()))
        self.assertEqual(f("q"), ("sair", ()))
        self.assertEqual(f("?"), ("ajuda", ()))
        self.assertEqual(f("b x y"), ("invalido", ()))
        self.assertEqual(f("abacaxi"), ("invalido", ()))

    def test_passo_a_passo_com_bloqueio_manual(self):
        comandos = iter(["3", "b 6 20", "f 4", "c", "?", "", "r"])
        console = self._console()
        self.ui.executar_passo_a_passo(self.sim, console, entrada=lambda _prompt: next(comandos))
        self.assertTrue(self.sim.terminada)
        self.assertIn((6, 20), self.sim.ambiente.bloqueadas)
        saida = console.export_text()
        self.assertIn("Fim:", saida)
        self.assertIn("Bloqueio manual", saida)
        self.assertIn("Comandos", saida)  # painel de ajuda

    def test_passo_a_passo_sair_e_fim_de_entrada(self):
        for comandos in (iter(["q"]), iter([])):
            def ler(_prompt, it=comandos):
                try:
                    return next(it)
                except StopIteration:
                    raise EOFError

            self.ui.executar_passo_a_passo(self.sim, self._console(), entrada=ler)
        self.assertFalse(self.sim.terminada)

    def test_tabela_por_pessoa_e_comando_t(self):
        self.assertEqual(self.ui.interpretar_comando("t"), ("tabela", ()))
        self.sim.executar()
        console = self._console(160)
        console.print(self.ui.tabela_pessoas(self.sim, 5))
        saida = console.export_text()
        self.assertIn("Desempenho individual", saida)
        self.assertIn("Último motivo", saida)

    def test_tabelas_de_resultado_e_benchmark(self):
        from src.benchmark import rodar_benchmark
        from src.metricas import agregar

        resultados = rodar_benchmark(["escritorio"], ["bfs", "astar", "greedy"], [False, True], 30, 1, [1, 2])
        console = self._console(200)
        console.print(self.ui.tabela_resultados(resultados[:6], "teste"))
        console.print(self.ui.tabela_benchmark(agregar(resultados), "benchmark"))
        saida = console.export_text()
        self.assertIn("A* + coordenador", saida)
        self.assertIn("Δ vs BFS", saida)


@unittest.skipIf(Console is None, "rich não instalado")
class TestLinhaDeComando(unittest.TestCase):
    def test_comparar_e_benchmark_pela_cli(self):
        import main

        with tempfile.TemporaryDirectory() as pasta:
            csv_saida = str(Path(pasta) / "b.csv")
            self.assertEqual(main.main(["benchmark", "--plantas", "escritorio", "--pessoas", "30", "--seeds", "2", "--saida", csv_saida]), 0)
            self.assertTrue(Path(csv_saida).exists())
            self.assertTrue((Path(pasta) / "b_resumo.csv").exists())
        self.assertEqual(main.main(["comparar", "--pessoas", "30", "--bloqueios", "1"]), 0)
        self.assertEqual(main.main(["rodar", "--pessoas", "30", "--fps", "0", "--coordenador"]), 0)
        self.assertEqual(main.main(["rodar", "--pessoas", "30", "--fps", "0", "--algoritmo", "dfs", "--detalhe", "3"]), 0)
        self.assertEqual(main.main(["rodar", "--pessoas", "30", "--fps", "0", "--peso-heuristica", "2"]), 0)

    def test_erro_amigavel_para_parametros_invalidos(self):
        import main

        self.assertEqual(main.main(["rodar", "--pessoas", "99999", "--fps", "0"]), 2)
        self.assertEqual(main.main(["rodar", "--planta", "nao-existe", "--fps", "0"]), 2)


if __name__ == "__main__":
    unittest.main()
