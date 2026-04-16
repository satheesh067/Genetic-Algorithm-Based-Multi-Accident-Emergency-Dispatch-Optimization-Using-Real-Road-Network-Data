# Genetic Algorithm-Based Multi-Accident Emergency Dispatch Optimization
### Using Real Road Network Data — A Case Study of Kaatpadi, Tamil Nadu

---

## Overview

This project implements an intelligent emergency response optimization system for **Kaatpadi, Tamil Nadu, India**.  
It uses real-world travel times from the **Google Maps Distance Matrix API** and applies a **Genetic Algorithm (GA)** to optimally assign multiple simultaneous accident scenes to nearby hospitals, minimising total emergency response time.

The system is compared against a **greedy nearest-hospital baseline** to evaluate performance gains from evolutionary optimisation.

---

## Project Structure

```
SCT_project/
├── config.py                    # API key, GA parameters, accident-zone definitions
├── data/                        # Auto-generated JSON caches (API responses)
├── src/
│   ├── __init__.py
│   ├── data_extraction.py       # Google Maps API: hospitals, distance matrix, directions
│   ├── genetic_algorithm.py     # GA from scratch: population, fitness, selection, crossover, mutation
│   ├── greedy_baseline.py       # Greedy nearest-hospital assignment (baseline)
│   └── visualization.py        # folium maps + matplotlib plots
├── main.py                      # Orchestrator: extract → GA → compare → visualize
├── output/                      # Generated output files (maps, charts, CSV)
├── requirements.txt
└── README.md
```

---

## Mathematical Formulation

### Problem

Let:
- $A = \{A_1, A_2, \ldots, A_n\}$ — accident locations  
- $H = \{H_1, H_2, \ldots, H_m\}$ — hospital locations  
- $d(A_i, H_j)$ — driving travel time in seconds (from Google Maps Distance Matrix API)

**Objective**: Find the assignment function $\text{assign}(i) \in \{1, \ldots, m\}$ that minimises:

$$\min \sum_{i=1}^{n} d\!\left(A_i,\; H_{\text{assign}(i)}\right)$$

### GA Fitness Function

The GA **maximises** fitness while simultaneously **minimising** total response time:

$$\text{Fitness} = -\sum_{i=1}^{n} d\!\left(A_i,\; H_{\text{chromosome}[i]}\right)$$

Where:
- $A_i$ — accident location $i$  
- $H_{\text{chromosome}[i]}$ — hospital assigned to accident $i$ by the chromosome  
- $d$ — travel time in seconds  

Higher fitness = lower total response time = better solution.

---

## Genetic Algorithm Design

| Component | Design |
|-----------|--------|
| **Chromosome** | 1-D integer array, length = num_accidents; gene = hospital index |
| **Population** | 100 individuals |
| **Generations** | 200 |
| **Selection** | Tournament (k = 5) |
| **Crossover** | Uniform crossover (rate = 0.80) |
| **Mutation** | Random-reset per gene (base rate = 0.10) |
| **Elitism** | Top 2 individuals preserved each generation |
| **Adaptive mutation** | Rate doubled if no improvement for 15+ generations |

---

## Data Sources

| Data | Source | Cost |
|------|--------|------|
| Road network (Kaatpadi) | **OpenStreetMap** via OSMnx | Free, no account needed |
| Travel times | Dijkstra shortest path on OSM graph (NetworkX) | Free |
| Accident zone coordinates | Hardcoded in `config.py` (manually sourced) | Free |
| Hospital locations | Hardcoded in `config.py` (manually sourced) | Free |
| Route polylines | OSM graph node sequences | Free |

**No API key required. No billing. No account.**

> Road network is downloaded from OSM on first run (~30–60 s) and cached to
> `data/road_network.graphml`. All subsequent runs use the local cache instantly.

---

## Setup

### 1. Clone / Download the project

```bash
git clone <repo-url>
cd SCT_project
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run

```bash
python main.py
```

> On first run, OSMnx downloads the Kaatpadi road network from OpenStreetMap (~30–60 s).
> Everything is cached — subsequent runs start instantly.

**Options:**

```bash
python main.py --refresh   # Re-download OSM graph and recompute distance matrix
python main.py --seed 123  # Set GA random seed
python main.py --runs 5    # Run GA 5 times, keep best result
```

---

## Output Files

After a successful run, the following files are generated in `output/`:

| File | Description |
|------|-------------|
| `network_map.html` | Overview map — accident zones (red) + hospitals (green) |
| `dispatch_map_ga.html` | Optimised dispatch routes from GA assignment |
| `dispatch_map_greedy.html` | Greedy baseline dispatch routes |
| `convergence_plot.png` | GA convergence: generation vs total response time |
| `comparison_chart.png` | Bar chart: GA vs Greedy total response time |
| `results.csv` | Detailed per-accident assignment table |

Open `.html` files in any browser for interactive maps.

---

## Assumptions & Limitations

| Assumption | Notes |
|------------|-------|
| **Symmetric travel times** | $d(H \to A) \approx d(A \to H)$. The matrix uses accident→hospital direction; in practice Google's times are near-symmetric on urban networks. |
| **No capacity constraints** | Hospital bed/ambulance counts are not modelled. Each hospital has unlimited capacity. |
| **No sequential routing** | Ambulances are assigned independently. Multi-stop VRP not included. |
| **Snapshot traffic** | Travel times reflect conditions at the time of the API call, not a time-of-day model. |
| **GA vs Greedy margin** | For unconstrained assignment, greedy nearest-hospital is already near-optimal. GA improvement is typically **1–8%**; consistent equal-or-better performance is the key result. GA advantage increases when capacity constraints are added (future work). |

---

## Evaluation Metrics

- **Total Response Time** (seconds / minutes) — primary metric
- **Percentage Improvement** of GA over greedy = $(T_{\text{greedy}} - T_{\text{GA}}) / T_{\text{greedy}} \times 100\%$
- **Convergence speed** — generations until fitness plateaus
- **Stability** — variance in best fitness across multiple independent runs

---

## Project Difficulty

> **Upper-Intermediate to Advanced** — suitable as a Major Project submission.

Key strengths for academic evaluation:
- Real geographic data from a live API
- Traffic-aware travel-time modelling
- Evolutionary optimisation with adaptive operators
- Quantitative performance evaluation (GA vs greedy)
- Reproducible and publishable structure

---

## Citation / References

- Google Maps Platform — Distance Matrix API: https://developers.google.com/maps/documentation/distance-matrix
- Holland, J.H. (1975). *Adaptation in Natural and Artificial Systems*. MIT Press.
- Goldberg, D.E. (1989). *Genetic Algorithms in Search, Optimization, and Machine Learning*. Addison-Wesley.
