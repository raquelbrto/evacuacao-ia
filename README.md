# Simulador de Evacuação Multiagente

Projeto da disciplina **IMD3001 – Introdução à Inteligência Artificial** (IMD-UFRN).

> **Pergunta de pesquisa:** como diferentes estratégias de busca e coordenação afetam a evacuação de um edifício em um ambiente dinâmico?

Várias pessoas (agentes) tentam sair de uma planta modelada como **grafo ponderado**. Corredores, portas e saídas têm capacidade limitada, então surgem **filas**. Durante a simulação, **bloqueios** aparecem e obrigam as pessoas a **replanejar a rota**. O projeto compara **BFS**, **DFS**, **UCS**, **Greedy** e **A\***, com e sem um **coordenador** que recomenda as saídas menos congestionadas, sempre nas mesmas condições (mesma planta, população, bloqueios e seeds).

A interface roda no terminal e usa a biblioteca [Rich](https://rich.readthedocs.io/en/latest/introduction.html).

**Documentação extra** (em `docs/`): [passo a passo de como o projeto foi construído](docs/PASSO_A_PASSO.md), [conexão com o conteúdo da disciplina](docs/CONEXAO_COM_A_DISCIPLINA.md) e [roteiro para a apresentação](docs/ROTEIRO_APRESENTACAO.md).

---

## 1. Como executar

### Requisitos

- **Python 3.10 ou mais novo** (`python --version`)
- Um terminal com suporte a Unicode e cores. No Windows, prefira o **Windows Terminal** (o `cmd.exe` antigo pode desenhar os blocos errado).
- Terminal com pelo menos **90 colunas** para a planta `escritorio` e **102** para a `escola`. Em terminais mais estreitos o programa muda sozinho para o modo compacto (ou use `--compacto`).

### Instalação

```bash
# 1. entre na pasta do projeto
cd evacuacao-ia

# 2. (recomendado) crie um ambiente virtual
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows (PowerShell/cmd)

# 3. instale a única dependência (rich)
pip install -r requirements.txt
```

### Primeira execução

```bash
python main.py
```

Abre o **menu interativo**: você escolhe planta, número de pessoas, bloqueios, algoritmo e se o coordenador fica ligado. Tecle `Enter` para aceitar o valor padrão de cada pergunta.

### Comandos diretos (sem menu)

```bash
# simulação ao vivo (A*, 80 pessoas, 2 bloqueios no escritório)
python main.py rodar

# escolhendo o algoritmo (bfs, dfs, ucs, greedy ou astar) e mostrando a tabela por pessoa no final
python main.py rodar --algoritmo dfs --detalhe 10

# mesma coisa, com o coordenador e o mapa de gargalos ligados
python main.py rodar --planta escola --pessoas 140 --bloqueios 3 --algoritmo astar --coordenador --calor

# passo a passo: você avança os ticks e bloqueia células com o teclado
python main.py passo --planta escritorio --pessoas 100

# compara BFS, DFS, UCS, Greedy e A* (com e sem coordenador) no MESMO cenário
python main.py comparar --planta escola --pessoas 120 --bloqueios 2 --seed 4

# benchmark com várias seeds, gera CSV em resultados/
python benchmark.py --pessoas 150 --bloqueios 3 --seeds 20

# roda os testes
python tests/run_tests.py
```

Todos os comandos aceitam `--help`. Dica para a apresentação: `Ctrl+C` interrompe a animação a qualquer momento.

---

## 2. Interface

### Modo ao vivo (`rodar`)

```
██ parede   ▒▒ porta   ▓▓ saída   XX bloqueio
●  pessoa (ciano = andando, laranja = na fila, magenta = acabou de replanejar)
◆  pessoa em foco     ··  rota que ela pretende seguir     ★  saída-alvo dela
```

- **Mapa** com pessoas, filas, bloqueios e a **rota da pessoa em foco** (por padrão, a que está mais longe de uma saída). Use `--foco ID` para acompanhar outra.
- **Painel de métricas** em tempo real: tick, evacuados, fila atual e pico, bloqueios ativos, nós expandidos e recálculos.
- **Painel da pessoa em foco**: estado, saída-alvo, custo do plano, nós expandidos e o **motivo do último replanejamento** (`bloqueio no caminho`, `fila longa`, `recomendação do coordenador`...).
- **Eventos**: bloqueios, marcos de evacuação (25%, 50%, 75%, 100%) e redistribuições do coordenador.
- Ao terminar, mostra o **resultado completo** e o **mapa de gargalos**: quanto mais vermelha a célula, mais ticks de espera ela acumulou.

### Modo passo a passo (`passo`)

| Comando | O que faz |
|---|---|
| `Enter` | avança 1 tick |
| `10` | avança 10 ticks |
| `b 6 20` | **bloqueia** a célula da linha 6, coluna 20 (as linhas e colunas valem para a planta mostrada) |
| `f 12` | põe a pessoa 12 em foco e mostra a rota dela |
| `c` | liga/desliga o mapa de gargalos |
| `t` | tabela de desempenho por pessoa (as 10 com mais espera) |
| `r` | roda até o fim |
| `?` / `q` | ajuda / sair |

Este modo é o melhor para demonstrar o replanejamento: bloqueie a saída que a pessoa em foco está usando e veja a rota ser recalculada no tick seguinte.

---

## 3. Modelagem

### Ambiente (`src/plantas.py`, `src/ambiente.py`)

A planta é um mapa de texto. Cada célula caminhável é um **nó** e células vizinhas (4 direções) são ligadas por **arestas**.

| Símbolo | Significado | Capacidade | Custo da aresta |
|---|---|---|---|
| `#` | parede | – | – |
| `.` | piso de sala | 2 pessoas | 1 |
| `,` | corredor | 2 pessoas | 1 |
| `D` | porta | **1 pessoa** | 1 |
| `E` | saída | 1 pessoa por tick (fluxo) | 1 |

A capacidade é o que gera as **filas**: portas e saídas são gargalos. Um bloqueio impede novas entradas na célula. Há duas plantas embutidas, `escritorio` (10 salas e corredor) e `escola` (6 salas e auditório com 2 portas). As duas têm 3 pontos de saída (as duas pontas do corredor e uma saída lateral), num total de 5 células `E`, mais a `plantas/auditorio.txt` como exemplo de planta própria:

```bash
python main.py rodar --planta plantas/auditorio.txt --pessoas 50
```

Para criar a sua, escreva um `.txt` com a legenda acima (precisa de pelo menos uma saída `E`).

### Agente pessoa (`src/agentes.py`)

**PEAS**

| | |
|---|---|
| **Desempenho** | alcançar uma saída com segurança e minimizar o tempo |
| **Ambiente** | planta com filas, capacidades e bloqueios |
| **Atuadores** | mover, esperar, selecionar saída e replanejar |
| **Sensores** | vizinhos acessíveis, ocupação e bloqueios dentro do raio de visão |

**Arquitetura:** agente baseado em objetivos com plano em cache. A cada tick ele percebe o entorno, e só executa a busca de novo quando algo invalida o plano:

1. não há plano ainda (primeiro tick);
2. um **bloqueio** descoberto cai no caminho;
3. ficou **tempo demais na fila** (só UCS e A\*, que enxergam a ocupação);
4. o **coordenador** recomendou outra saída;
5. não havia rota (tenta de novo a cada 5 ticks).

**Percepção local:** a pessoa só enxerga células a até `--raio` passos no grafo (padrão 4), não através de paredes. Ela conhece a planta, mas **só descobre um bloqueio quando chega perto dele**. Cada nova descoberta pode causar um recálculo.

**Movimento:** cada pessoa dá no máximo 1 passo por tick, em ordem aleatória (reproduzível pela seed). O ambiente aceita ou recusa o passo. Quem é recusado **espera**. Se duas pessoas ficam frente a frente (fluxo oposto), elas **trocam de lugar**, o que evita travamentos em corredores cheios. Se alguém espera por muito tempo (`limite_travado`), tenta um passo lateral.

**Custo de aresta e espera são modelados separadamente:** o custo de aresta é o deslocamento (e, na UCS e no A\*, uma penalidade pela ocupação percebida); a espera é o tempo real perdido na fila e aparece como métrica própria.

### Algoritmos de busca (`src/algoritmos.py`)

| Algoritmo | Tipo | Prioridade | Usa ocupação? | Garante o menor caminho? |
|---|---|---|---|---|
| **BFS** | não informado | FIFO | não | sim (em passos) |
| **DFS** | não informado | LIFO (pilha) | não | **não** (dá voltas longas) |
| **UCS** | não informado | g(n) | **sim** | sim, para o custo usado |
| **Greedy** | informado | h(n) | não | **não** |
| **A\*** | informado | g(n) + w·h(n) | **sim** | sim, com w = 1 |

- Todos recebem a mesma assinatura e buscam **qualquer saída aberta** (várias metas).
- Custo da aresta (UCS e A\*): `custo_base + peso_ocupacao × ocupação/capacidade`, sempre ≥ 1.
- Heurística h(n): distância de Manhattan até a saída mais próxima. É **admissível** nesta grade, porque cada passo custa pelo menos 1 (há teste automático para isso). O parâmetro `--peso-heuristica` (w) vira **A\* ponderado**: w > 1 expande menos nós, mas perde a garantia de caminho ótimo.
- A UCS é o A\* com h = 0. Elas encontram caminhos de mesmo custo, mas a UCS expande bem mais nós (ver benchmark): é o efeito da heurística.
- Nenhum caminho atravessa uma saída que não seja a meta (quem chega nela já saiu).
- Todos contam `nos_expandidos` e `pico_fronteira` (proxy de memória da busca).

### Coordenador de fluxo (`src/coordenador.py`)

Extensão equivalente ao semáforo inteligente do simulador de trânsito. Com `--coordenador`, as pessoas recebem:

1. a lista de **todos os bloqueios** do prédio, assim que acontecem (sem ele, só os que veem);
2. uma **saída recomendada**, que equilibra a carga: o tempo estimado até a saída `s` é `max(distância, carga(s) / fluxo)`.

Há uma margem (histerese) para que ninguém fique trocando de saída a cada rodada.

---

## 4. Cenários e métricas

**Cenário** (`src/cenarios.py`) = planta + posições iniciais + bloqueios (instante e célula). Ele depende só da **seed**, nunca do algoritmo, então a comparação é justa. Os bloqueios sorteados **nunca isolam alguém de todas as saídas**.

| Métrica | Significado |
|---|---|
| `pct_evacuado` | percentual que saiu antes do fim |
| `tempo_total` / `tempo_medio` | ticks até a última pessoa sair / média por pessoa |
| `espera_media` | ticks que cada pessoa passou na fila, em média |
| `pico_fila` | maior número de pessoas esperando ao mesmo tempo |
| `nos_expandidos` | nós expandidos em todas as buscas |
| `planejamentos` / `recalculos` | buscas iniciais / buscas disparadas depois (bloqueio, fila, coordenador) |
| `tempo_busca_ms` | tempo de relógio gasto nas buscas |
| `pico_fronteira` | maior fronteira de busca (proxy de memória) |
| `pico_memoria_kb` | pico real de memória (opção `--memoria`, usa `tracemalloc`) |

---

## 5. Benchmark e resultados de exemplo

```bash
python benchmark.py --pessoas 150 --bloqueios 3 --seeds 20
```

Gera `resultados/benchmark.csv` (uma linha por execução) e `resultados/benchmark_resumo.csv` (média e desvio padrão). Resultado de uma execução desse comando (média ± desvio padrão de 20 seeds; tempos em ticks, exceto a última coluna, que é tempo real e depende da máquina):

**escola**

| Estratégia | Tempo total | Tempo médio | Δ tempo médio vs BFS | Espera média | Nós expandidos | Recálculos | Tempo de busca (ms) |
|---|---|---|---|---|---|---|---|
| BFS | 75,0 ± 10,3 | 28,8 ± 4,2 | — | 13,7 ± 1,8 | 23730 ± 9417 | 37 ± 29 | 23,4 ± 10,7 |
| DFS | 146,7 ± 33,5 | 71,9 ± 13,1 | +149,9% | 12,3 ± 5,7 | 37745 ± 7952 | 116 ± 46 | 49,6 ± 12,9 |
| UCS | 68,7 ± 7,2 | 27,4 ± 3,0 | -4,7% | 11,4 ± 1,5 | 59234 ± 18813 | 389 ± 53 | 154,8 ± 51,7 |
| Greedy | 76,2 ± 9,3 | 29,0 ± 4,0 | +0,8% | 13,9 ± 1,7 | 3508 ± 745 | 35 ± 28 | 15,2 ± 14,7 |
| A\* | 68,3 ± 7,3 | 27,3 ± 3,1 | -5,0% | 11,3 ± 1,5 | 15039 ± 2444 | 386 ± 50 | 64,0 ± 17,1 |
| BFS + coordenador | 49,0 ± 6,3 | 23,0 ± 2,0 | -19,9% | 7,7 ± 1,2 | 30588 ± 5360 | 43 ± 21 | 31,2 ± 10,3 |
| DFS + coordenador | 107,6 ± 19,9 | 47,8 ± 4,4 | +66,3% | 5,7 ± 2,4 | 96790 ± 12866 | 122 ± 42 | 127,9 ± 38,7 |
| UCS + coordenador | 49,5 ± 6,2 | 23,5 ± 2,1 | -18,4% | 7,8 ± 1,3 | 59294 ± 11634 | 262 ± 55 | 157,6 ± 40,8 |
| Greedy + coordenador | 49,0 ± 6,0 | 23,0 ± 1,9 | -19,9% | 7,7 ± 1,2 | 3842 ± 508 | 44 ± 21 | 9,3 ± 2,2 |
| A\* + coordenador | 49,0 ± 5,1 | 23,4 ± 1,9 | -18,8% | 7,7 ± 1,1 | 12912 ± 1781 | 259 ± 52 | 46,0 ± 12,4 |

**escritorio**

| Estratégia | Tempo total | Tempo médio | Δ tempo médio vs BFS | Espera média | Nós expandidos | Recálculos | Tempo de busca (ms) |
|---|---|---|---|---|---|---|---|
| BFS | 53,5 ± 16,1 | 21,6 ± 3,2 | — | 9,4 ± 2,0 | 15885 ± 4248 | 38 ± 25 | 14,1 ± 3,7 |
| DFS | 126,9 ± 21,8 | 59,6 ± 9,1 | +176,1% | 21,0 ± 4,5 | 32390 ± 7722 | 145 ± 76 | 37,6 ± 10,2 |
| UCS | 54,0 ± 14,0 | 22,2 ± 2,7 | +2,6% | 9,4 ± 1,6 | 39773 ± 10918 | 308 ± 76 | 97,4 ± 26,9 |
| Greedy | 52,6 ± 13,4 | 21,4 ± 2,9 | -0,7% | 9,1 ± 1,8 | 3102 ± 763 | 35 ± 22 | 10,0 ± 3,6 |
| A\* | 53,3 ± 14,5 | 22,2 ± 2,9 | +2,8% | 9,5 ± 1,7 | 11513 ± 2483 | 307 ± 75 | 47,7 ± 14,2 |
| BFS + coordenador | 48,8 ± 9,4 | 21,0 ± 2,0 | -2,9% | 8,4 ± 1,4 | 18124 ± 3383 | 38 ± 18 | 15,9 ± 3,9 |
| DFS + coordenador | 67,0 ± 10,0 | 32,1 ± 2,9 | +48,6% | 8,1 ± 1,1 | 47142 ± 7256 | 70 ± 29 | 53,4 ± 10,3 |
| UCS + coordenador | 48,2 ± 9,1 | 21,1 ± 1,8 | -2,1% | 8,3 ± 1,1 | 38410 ± 7318 | 264 ± 48 | 96,7 ± 27,0 |
| Greedy + coordenador | 47,9 ± 9,7 | 20,9 ± 1,9 | -3,4% | 8,2 ± 1,3 | 3006 ± 630 | 38 ± 18 | 8,3 ± 2,6 |
| A\* + coordenador | 48,0 ± 9,0 | 21,2 ± 1,8 | -2,0% | 8,3 ± 1,1 | 10189 ± 1424 | 265 ± 49 | 36,5 ± 8,8 |

**O que esses números sugerem** (e o que não dá para afirmar):

- **O coordenador ajuda bastante na escola** (tempo médio de cerca de 29 para 23 ticks com BFS, e tempo total de 75 para 49) e **pouco no escritório** (diferença menor que o desvio padrão). Isso é coerente com a hipótese do pitch de que a coordenação reduz filas "dependendo do cenário": na escola, quem está no corredor tende a escolher a mesma saída, e o coordenador espalha a carga.
- **A\* e UCS (que enxergam a ocupação) só ganham na escola**, cerca de −5% no tempo médio frente ao BFS, e **não ganham no escritório** (+2,6% a +2,8%, dentro do ruído). A hipótese "busca informada reduz o tempo de evacuação" fica **apenas parcialmente apoiada**; com 20 seeds e desvios desse tamanho, não dá para concluir mais que isso.
- **DFS é de longe o pior**: o tempo médio sobe 150% (escola) e 176% (escritório), porque ele acha um caminho, mas não o curto. Isso ilustra, na prática, a falta de otimalidade da DFS.
- **Efeito da heurística:** UCS e A\* acham caminhos de mesmo custo, mas a UCS expande cerca de 4× mais nós (59 mil contra 15 mil na escola, 40 mil contra 12 mil no escritório).
- **Custo de buscar:** o A\* recalcula muito mais vezes que o BFS (replaneja nas filas), mas ainda assim expande menos nós no total (15 mil contra 24 mil na escola). Mesmo assim, gasta mais tempo real de busca, porque a fila de prioridade e a função de custo são mais caras por nó. O Greedy é o mais barato em nós e em tempo, mas não ganha em tempo de evacuação.
- **Memória:** com `--memoria` (5 seeds), o pico real ficou em torno de 0,6 MB sem coordenador e 0,77 MB com ele, para todos os algoritmos (o `tracemalloc` deixa o tempo de busca inflado). O `pico_fronteira` é a medida mais sensível: DFS chega a 97–140 nós na escola, contra 30–47 dos demais.
- Os resultados dependem dos parâmetros (`--raio`, `--paciencia`, `--peso-ocupacao`, `--peso-heuristica`), da lotação e dos bloqueios. Vale varrê-los na apresentação.

## 6. Estrutura do projeto

```
evacuacao-ia/
├── main.py                 # entrada: menu, rodar, passo, comparar, benchmark
├── benchmark.py            # benchmark multi-seed com CSV
├── requirements.txt        # rich
├── plantas/
│   └── auditorio.txt       # exemplo de planta própria
├── resultados/             # CSVs gerados pelo benchmark
├── docs/                   # passo a passo, conexão com a disciplina, roteiro da apresentação
├── src/
│   ├── modelos.py          # tipos: Config, Percepcao, Acao, Cenario, Resultado...
│   ├── plantas.py          # planta como grafo ponderado + plantas embutidas
│   ├── ambiente.py         # ocupação, capacidade, fluxo das saídas e bloqueios
│   ├── algoritmos.py       # BFS, DFS, UCS, Greedy e A* (ponderado)
│   ├── agentes.py          # agente pessoa (percepção, plano, replanejamento)
│   ├── coordenador.py      # recomenda saídas menos congestionadas
│   ├── cenarios.py         # população e bloqueios reproduzíveis por seed
│   ├── simulacao.py        # laço de ticks e resolução de movimentos
│   ├── metricas.py         # Resultado, agregação e CSV
│   ├── benchmark.py        # execução em lote com as mesmas seeds
│   ├── interface.py        # visualização com Rich (mapa, painéis, tabelas)
│   ├── menu.py             # menu interativo
│   └── cli.py              # parâmetros e ações compartilhadas
└── tests/                  # 64 testes (unittest)
```

Separação pedida na disciplina: **ambiente** (`plantas`, `ambiente`, `cenarios`), **agentes** (`agentes`, `coordenador`, `algoritmos`) e **demais componentes** (`simulacao`, `metricas`, `interface`, `menu`, `cli`). O núcleo não depende do Rich: só `interface.py`, `menu.py`, `cli.py` e os scripts de entrada o usam.

## 7. Testes

```bash
python tests/run_tests.py
# ou
python -m unittest discover -s tests -t .
```

Cobrem: leitura das plantas, os cinco algoritmos (completude com objetivo inalcançável, DFS em grafo com ciclos, otimalidade, UCS = A\* em custo, admissibilidade da heurística de Manhattan, A\* ponderado, bloqueios, custo dinâmico), capacidade e fluxo do ambiente, reprodutibilidade por seed, **invariantes da simulação a cada tick** (capacidade nunca violada, ninguém some nem aparece), troca de lugar em fluxo oposto, comportamento do coordenador, CSV e agregação do benchmark, e a interface (os testes de interface são pulados se o Rich não estiver instalado).

## 8. Limitações

- O mundo é **discreto**: 1 passo por tick, 4 direções, sem física de multidão (empurrões, pânico, velocidades diferentes). O artigo de Helbing et al. (2000) modela isso com forças sociais, o que fica fora do escopo.
- As pessoas **não se comunicam** entre si; só o coordenador distribui informação global.
- Bloqueios são **permanentes** e só impedem novas entradas (quem já está na célula consegue sair).
- A visão usa distância no grafo, sem linha de visada geométrica.
- Todos têm o mesmo comportamento (nada de pessoas mais lentas ou que não conhecem o prédio).
- Os números da seção 5 são de **um conjunto de parâmetros**; não são uma avaliação exaustiva.

## 9. Próximos passos (extensões do pitch)

- Outras plantas (ex.: dois andares com escada).
- Testes de memória com plantas maiores, e comparação com algoritmos de memória limitada (IDA\*).
- Busca online com aprendizado (LRTA\*), já que a pessoa só descobre bloqueios ao chegar perto.
- Multi-agent pathfinding (CBS) como alternativa ao coordenador guloso.
- Heterogeneidade das pessoas (velocidade, conhecimento do prédio, obediência ao coordenador).

## 10. Requisitos da disciplina

| Requisito | Onde está |
|---|---|
| Lógica do agente em Python | `src/agentes.py`, `src/algoritmos.py` |
| Separação agente / ambiente / demais | seção 6 |
| Interface com parâmetros e algoritmos alteráveis (BFS, DFS, Greedy, A\*) | menu, flags de `main.py` e modo `passo` |
| Interpretabilidade (caminho, gargalos) | rota em foco, mapa de gargalos, motivo do replanejamento, tabela por pessoa |
| Métricas (nós expandidos, custo, tempo) | seção 4 e CSVs do benchmark |
| PEAS e arquitetura do agente | seção 3 |
| Documentação e código comentado | este README e docstrings nos módulos |
| Demonstração ao vivo | `python main.py rodar` e `python main.py passo` |

## Referências

- Russell, S.; Norvig, P. *Artificial Intelligence: A Modern Approach*, 4ª ed. (2021). https://aima.cs.berkeley.edu/
- UC Berkeley. *CS188: Introduction to Artificial Intelligence*. https://inst.eecs.berkeley.edu/~cs188/
- Helbing, D.; Farkas, I.; Vicsek, T. *Simulating dynamical features of escape panic*. Nature 407, 487–490 (2000).
- Stern, R. et al. *Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks*. SoCS (2019).
- Rich (biblioteca de interface de terminal). https://rich.readthedocs.io/en/latest/introduction.html
- Repositório de referência da disciplina: IMD3001-Semaforo-Inteligente (simulador de trânsito multiagente).
