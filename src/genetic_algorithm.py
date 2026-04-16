"""
src/genetic_algorithm.py
------------------------
Hand-written Genetic Algorithm (NumPy only) for the emergency dispatch
assignment problem.

Problem statement
-----------------
Given:
  A  = {A_1, …, A_n}   accident locations
  H  = {H_1, …, H_m}   hospital locations
  d(A_i, H_j)           travel time in seconds (from cached distance matrix)

Find the assignment  chromosome : [0..m-1]^n  that minimises:

    Total Response Time  =  Σ_{i=1}^{n}  d(A_i,  H_{chromosome[i]})

Fitness function (maximised)
----------------------------
    Fitness = − Σ_{i=1}^{n}  d(A_i,  H_{chromosome[i]})

Fitness is negated so that higher fitness corresponds to lower total time.
The GA maximises fitness; equivalently it minimises total response time.

Adaptive mutation
-----------------
If the best fitness does not improve for `stagnation_limit` consecutive
generations, the effective mutation rate is temporarily multiplied by
`adaptive_mutation_factor` to help escape local optima.
"""

import numpy as np
from typing import NamedTuple


# ── Types ─────────────────────────────────────────────────────────────────────
class GAResult(NamedTuple):
    best_chromosome: np.ndarray    # shape (num_accidents,)  gene = hospital index
    best_total_time: float         # seconds
    fitness_history: list[float]   # best total time per generation (for convergence plot)


# ── Fitness ───────────────────────────────────────────────────────────────────
def fitness(chromosome: np.ndarray, distance_matrix: np.ndarray) -> float:
    """
    Compute fitness for a single chromosome.

    Fitness = −total_response_time  (maximised by the GA)

    Parameters
    ----------
    chromosome      : 1-D integer array, length = num_accidents.
                      chromosome[i] = index of hospital assigned to accident i.
    distance_matrix : 2-D float array, shape (num_accidents, num_hospitals).
                      Values are travel times in seconds.

    Returns
    -------
    float  (≤ 0)
    """
    total_time = sum(
        distance_matrix[i, chromosome[i]] for i in range(len(chromosome))
    )
    return -total_time


def _evaluate_population(
    population: np.ndarray,
    distance_matrix: np.ndarray,
    hospital_capacity: int | np.ndarray | list[int] | None = None,
    penalty_per_excess: float = 3600.0,
) -> np.ndarray:
    """
    Return fitness array for the entire population (vectorised).

    If `hospital_capacity` is set, add a penalty for each accident excess
    over the cap at any hospital::

        penalty = penalty_per_excess * sum_j max(0, count_j − capacity)

    penalty_per_excess defaults to 3600 s (1 h), which dominates any real
    travel time (~18 min max) so infeasible chromosomes are always worse.
    """
    pop_size, num_accidents = population.shape
    num_hospitals = distance_matrix.shape[1]
    idx_acc   = np.arange(num_accidents)
    gathered  = distance_matrix[idx_acc, population]    # (pop_size, num_accidents)
    total_times = gathered.sum(axis=1)                   # (pop_size,)

    if hospital_capacity is not None:
        capacities = np.asarray(hospital_capacity, dtype=int)
        if capacities.ndim == 0:
            capacities = np.full(num_hospitals, int(capacities), dtype=int)
        elif capacities.shape[0] != num_hospitals:
            raise ValueError(f"capacity vector length {capacities.shape[0]} does not match hospitals {num_hospitals}")

        # count assignments per hospital for every chromosome
        # counts shape: (pop_size, num_hospitals)
        counts = np.stack(
            [(population == h).sum(axis=1) for h in range(num_hospitals)],
            axis=1,
        )
        excess   = np.maximum(0, counts - capacities)  # (pop_size, num_hospitals)
        penalties = excess.sum(axis=1) * penalty_per_excess    # (pop_size,)
        total_times = total_times + penalties

    return -total_times                                  # fitness = −total_time


# ── Initialisation ─────────────────────────────────────────────────────────────
def initialize_population(
    pop_size: int,
    num_accidents: int,
    num_hospitals: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Return random integer population, shape (pop_size, num_accidents)."""
    return rng.integers(0, num_hospitals, size=(pop_size, num_accidents))


# ── Selection ─────────────────────────────────────────────────────────────────
def tournament_selection(
    population: np.ndarray,
    fitnesses: np.ndarray,
    tournament_size: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    k-way tournament selection.  Returns one parent chromosome.
    """
    pop_size    = population.shape[0]
    contestants = rng.choice(pop_size, size=tournament_size, replace=False)
    winner      = contestants[np.argmax(fitnesses[contestants])]
    return population[winner].copy()


# ── Crossover ─────────────────────────────────────────────────────────────────
def uniform_crossover(
    parent1: np.ndarray,
    parent2: np.ndarray,
    crossover_rate: float,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Uniform crossover: each gene is independently swapped between parents
    with probability 0.5 (when crossover occurs).

    Crossover only takes place with probability `crossover_rate`.
    """
    if rng.random() > crossover_rate:
        return parent1.copy(), parent2.copy()

    mask       = rng.integers(0, 2, size=parent1.shape).astype(bool)
    child1     = np.where(mask, parent1, parent2)
    child2     = np.where(mask, parent2, parent1)
    return child1, child2


# ── Mutation ──────────────────────────────────────────────────────────────────
def mutate(
    chromosome: np.ndarray,
    num_hospitals: int,
    mutation_rate: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Random-reset mutation: each gene is reassigned to a random hospital with
    probability `mutation_rate`.
    """
    mask                  = rng.random(size=chromosome.shape) < mutation_rate
    new_genes             = rng.integers(0, num_hospitals, size=chromosome.shape)
    chromosome            = chromosome.copy()
    chromosome[mask]      = new_genes[mask]
    return chromosome


# ── Main GA loop ──────────────────────────────────────────────────────────────
def run_ga(
    distance_matrix: np.ndarray,
    params: dict,
    seed: int | None = None,
    hospital_capacity: int | np.ndarray | list[int] | None = None,
) -> GAResult:
    """
    Run the Genetic Algorithm.

    Parameters
    ----------
    distance_matrix   : shape (num_accidents, num_hospitals), values in seconds.
    params            : dict with keys from config.GA_PARAMS.
    seed              : optional RNG seed for reproducibility.
    hospital_capacity : if set, penalise chromosomes that assign more than this
                        many accidents to a single hospital.

    Returns
    -------
    GAResult  namedtuple with best_chromosome, best_total_time, fitness_history.
    """
    rng = np.random.default_rng(seed)

    num_accidents, num_hospitals = distance_matrix.shape
    pop_size          = params["population_size"]
    generations       = params["generations"]
    base_mutation     = params["mutation_rate"]
    crossover_rate    = params["crossover_rate"]
    tournament_size   = params["tournament_size"]
    elitism_count     = params["elitism_count"]
    stagnation_limit  = params["stagnation_limit"]
    adaptive_factor   = params["adaptive_mutation_factor"]

    # ── Initialise ────────────────────────────────────────────────────────────
    population = initialize_population(pop_size, num_accidents, num_hospitals, rng)
    fitnesses  = _evaluate_population(population, distance_matrix, hospital_capacity)

    best_idx      = int(np.argmax(fitnesses))
    best_chrom    = population[best_idx].copy()
    best_fitness  = fitnesses[best_idx]
    stagnation    = 0

    fitness_history: list[float] = []   # best total response time per generation

    print(f"[GA] Starting: pop={pop_size}, gen={generations}, "
          f"mut={base_mutation}, xover={crossover_rate}")

    for gen in range(generations):
        # Adaptive mutation
        if stagnation >= stagnation_limit:
            current_mutation = min(base_mutation * adaptive_factor, 0.5)
        else:
            current_mutation = base_mutation

        # ── Elitism: carry forward the best individuals unchanged ─────────
        elite_indices  = np.argsort(fitnesses)[-elitism_count:]
        elite          = population[elite_indices].copy()

        # ── Build next generation ─────────────────────────────────────────
        new_population = np.empty_like(population)
        new_population[:elitism_count] = elite

        i = elitism_count
        while i < pop_size:
            p1 = tournament_selection(population, fitnesses, tournament_size, rng)
            p2 = tournament_selection(population, fitnesses, tournament_size, rng)
            c1, c2 = uniform_crossover(p1, p2, crossover_rate, rng)
            c1 = mutate(c1, num_hospitals, current_mutation, rng)
            c2 = mutate(c2, num_hospitals, current_mutation, rng)
            new_population[i] = c1
            if i + 1 < pop_size:
                new_population[i + 1] = c2
            i += 2

        population = new_population
        fitnesses  = _evaluate_population(population, distance_matrix, hospital_capacity)

        # ── Track best ────────────────────────────────────────────────────
        gen_best_idx     = int(np.argmax(fitnesses))
        gen_best_fitness = fitnesses[gen_best_idx]

        if gen_best_fitness > best_fitness:
            best_fitness = gen_best_fitness
            best_chrom   = population[gen_best_idx].copy()
            stagnation   = 0
        else:
            stagnation += 1

        best_total_time = -best_fitness          # convert back to positive seconds
        fitness_history.append(best_total_time)

        if (gen + 1) % 25 == 0 or gen == 0:
            mut_label = f"{current_mutation:.3f}{'*' if stagnation >= stagnation_limit else ''}"
            print(f"  Gen {gen+1:>4}/{generations}  |  "
                  f"Best time: {best_total_time/60:.2f} min  |  "
                  f"Mut rate: {mut_label}  |  "
                  f"Stagnation: {stagnation}")

    print(f"[GA] Done. Best total response time: {-best_fitness/60:.2f} min.")
    return GAResult(
        best_chromosome=best_chrom,
        best_total_time=-best_fitness,
        fitness_history=fitness_history,
    )
