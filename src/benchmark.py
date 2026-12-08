"""Benchmark multi-seed: mesma planta, população e bloqueios para todas as estratégias."""
from __future__ import annotations

from dataclasses import replace
from typing import Callable, Sequence

from .cenarios import gerar_cenario
from .modelos import Config, Resultado
from .plantas import obter_planta
from .simulacao import executar_cenario


def rodar_benchmark(
    plantas: Sequence[str],
    algoritmos: Sequence[str],
    coordenacoes: Sequence[bool],
    pessoas: int,
    bloqueios: int,
    seeds: Sequence[int],
    config_base: Config | None = None,
    medir_memoria: bool = False,
    progresso: Callable[[int, int], None] | None = None,
) -> list[Resultado]:
    """Roda todas as combinações (planta x seed x algoritmo x coordenação).

    Para cada (planta, seed) o cenário é gerado uma única vez e reaproveitado
    por todas as estratégias, o que torna a comparação justa.
    """
    config_base = config_base or Config()
    total = len(plantas) * len(seeds) * len(algoritmos) * len(coordenacoes)
    resultados: list[Resultado] = []
    for nome in plantas:
        planta = obter_planta(nome)
        for seed in seeds:
            cenario = gerar_cenario(planta, pessoas, bloqueios, seed)
            for algoritmo in algoritmos:
                for coordenacao in coordenacoes:
                    config = replace(config_base, algoritmo=algoritmo, coordenacao=coordenacao)
                    resultados.append(executar_cenario(planta, cenario, config, medir_memoria))
                    if progresso:
                        progresso(len(resultados), total)
    return resultados
