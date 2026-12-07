import csv
import tempfile
import unittest
from pathlib import Path

from src.benchmark import rodar_benchmark
from src.metricas import agregar, salvar_csv, salvar_resumo_csv
from src.modelos import ALGORITMOS_VALIDOS, Resultado


class TestBenchmarkEMetricas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resultados = rodar_benchmark(
            plantas=["escritorio"], algoritmos=list(ALGORITMOS_VALIDOS), coordenacoes=[False, True],
            pessoas=40, bloqueios=2, seeds=[1, 2, 3],
        )

    def test_quantidade_de_execucoes(self):
        self.assertEqual(len(self.resultados), 1 * 3 * len(ALGORITMOS_VALIDOS) * 2)
        self.assertTrue(all(isinstance(r, Resultado) for r in self.resultados))

    def test_mesmas_seeds_para_todas_as_estrategias(self):
        por_estrategia = {}
        for r in self.resultados:
            por_estrategia.setdefault((r.algoritmo, r.coordenacao), []).append((r.seed, r.pessoas))
            # bloqueios que aconteceram antes do fim nunca passam dos planejados
            self.assertLessEqual(r.bloqueios, 2)
        referencia = por_estrategia[("bfs", False)]
        for chave, lista in por_estrategia.items():
            self.assertEqual(lista, referencia, chave)

    def test_progresso_e_chamado(self):
        chamadas = []
        rodar_benchmark(["escritorio"], ["bfs"], [False], 20, 0, [1, 2], progresso=lambda f, t: chamadas.append((f, t)))
        self.assertEqual(chamadas, [(1, 2), (2, 2)])

    def test_agregacao(self):
        linhas = agregar(self.resultados)
        self.assertEqual(len(linhas), len(ALGORITMOS_VALIDOS) * 2)
        for linha in linhas:
            self.assertEqual(linha["execucoes"], 3)
            self.assertIn("tempo_medio_dp", linha)
            self.assertIsNone(linha["pico_memoria_kb"])  # memória não foi medida

    def test_csv(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = salvar_csv(self.resultados, Path(pasta) / "sub" / "r.csv")
            with caminho.open(encoding="utf-8") as f:
                linhas = list(csv.DictReader(f))
            self.assertEqual(len(linhas), len(self.resultados))
            self.assertIn("nos_expandidos", linhas[0])
            resumo = salvar_resumo_csv(agregar(self.resultados), Path(pasta) / "r_resumo.csv")
            with resumo.open(encoding="utf-8") as f:
                self.assertEqual(len(list(csv.DictReader(f))), len(ALGORITMOS_VALIDOS) * 2)


if __name__ == "__main__":
    unittest.main()
