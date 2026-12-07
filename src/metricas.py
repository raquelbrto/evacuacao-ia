"""Métricas: resultado por simulação, agregação por grupo e exportação em CSV."""
from __future__ import annotations

import csv
import statistics
from dataclasses import asdict, fields
from pathlib import Path
from typing import Iterable

from .modelos import Resultado

# métricas numéricas agregadas no benchmark (média e desvio padrão)
METRICAS_AGREGADAS = (
    "pct_evacuado",
    "tempo_total",
    "tempo_medio",
    "espera_media",
    "pico_fila",
    "nos_expandidos",
    "recalculos",
    "reatribuicoes",
    "tempo_busca_ms",
    "pico_fronteira",
    "pico_memoria_kb",
)


def construir_resultado(sim, pico_memoria_kb: float | None = None) -> Resultado:
    pessoas = sim.pessoas
    evacuadas = [p for p in pessoas if p.evacuada]
    n = len(pessoas)
    completo = len(evacuadas) == n
    tempo_total = sim.ultima_evacuacao if evacuadas else sim.tick
    if not completo:
        tempo_total = sim.tick  # quem ficou para trás conta até o fim da simulação
    return Resultado(
        planta=sim.planta.nome,
        seed=sim.cenario.seed,
        algoritmo=sim.config.algoritmo,
        coordenacao=sim.config.coordenacao,
        pessoas=n,
        bloqueios=len(sim.ambiente.bloqueadas),
        evacuados=len(evacuadas),
        pct_evacuado=round(100 * len(evacuadas) / n, 2),
        completo=completo,
        ticks=sim.tick,
        tempo_total=tempo_total,
        tempo_medio=round(statistics.fmean(p.evacuada_em for p in evacuadas), 2) if evacuadas else 0.0,
        espera_media=round(sum(p.espera_total for p in pessoas) / n, 2),
        pico_fila=sim.pico_fila,
        nos_expandidos=sum(p.nos_expandidos for p in pessoas),
        planejamentos=sum(p.planejamentos for p in pessoas),
        recalculos=sum(p.recalculos for p in pessoas),
        reatribuicoes=sim.coordenador.reatribuicoes if sim.coordenador else 0,
        tempo_busca_ms=round(1000 * sum(p.tempo_busca for p in pessoas), 2),
        pico_fronteira=max((p.pico_fronteira for p in pessoas), default=0),
        pico_memoria_kb=round(pico_memoria_kb, 1) if pico_memoria_kb is not None else None,
    )


def agregar(resultados: Iterable[Resultado]) -> list[dict]:
    """Agrupa por (planta, algoritmo, coordenação) e calcula média e desvio padrão."""
    grupos: dict[tuple, list[Resultado]] = {}
    for r in resultados:
        grupos.setdefault((r.planta, r.algoritmo, r.coordenacao), []).append(r)

    linhas = []
    for (planta, algoritmo, coordenacao), rs in grupos.items():
        linha: dict = {
            "planta": planta,
            "algoritmo": algoritmo,
            "coordenacao": coordenacao,
            "execucoes": len(rs),
            "completas": sum(1 for r in rs if r.completo),
        }
        for nome in METRICAS_AGREGADAS:
            valores = [getattr(r, nome) for r in rs if getattr(r, nome) is not None]
            if valores:
                linha[nome] = statistics.fmean(valores)
                linha[nome + "_dp"] = statistics.pstdev(valores)
            else:
                linha[nome] = None
                linha[nome + "_dp"] = None
        linhas.append(linha)
    return linhas


def salvar_csv(resultados: Iterable[Resultado], caminho: str | Path) -> Path:
    """Uma linha por execução (cenário + seed + estratégia)."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    resultados = list(resultados)
    with caminho.open("w", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=[campo.name for campo in fields(Resultado)])
        escritor.writeheader()
        for r in resultados:
            escritor.writerow(asdict(r))
    return caminho


def salvar_resumo_csv(linhas: list[dict], caminho: str | Path) -> Path:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if not linhas:
        caminho.write_text("", encoding="utf-8")
        return caminho
    with caminho.open("w", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=list(linhas[0]))
        escritor.writeheader()
        for linha in linhas:
            escritor.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in linha.items()})
    return caminho
