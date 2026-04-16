"""
src/sensitivity.py
------------------
Sensitivity Analysis for GA Emergency Dispatch.

Answers the question:
  "How does the GA improvement over Greedy change as we vary
    (a) the number of simultaneous accidents and
    (b) the active capacity setting?"

Usage (called from main.py after the distance matrix is built):
    from src.sensitivity import run_sensitivity, save_sensitivity_csv
    results = run_sensitivity(
        distance_matrix,
        [8, 10, 13],
        ga_params=GA_PARAMS,
        hospital_capacities=hospital_capacities,
    )
    save_sensitivity_csv(results, OUTPUT_DIR / "sensitivity.csv")

The results are consumed by visualization.plot_sensitivity() and
by generate_report.py for the academic report.
"""

from __future__ import annotations

import csv
from typing import NamedTuple

import numpy as np

from src.greedy_baseline import greedy_assign_capacitated
from src.genetic_algorithm import run_ga


# ── Result type ───────────────────────────────────────────────────────────────
class SensitivityResult(NamedTuple):
    n_accidents:     int
    capacity:        str
    greedy_time_min: float    # capacitated greedy total time (minutes)
    ga_time_min:     float    # best GA total time across seeds (minutes)
    improvement_pct: float    # (greedy - ga) / greedy * 100


# ── Main sweep ────────────────────────────────────────────────────────────────
def run_sensitivity(
    distance_matrix: np.ndarray,
    accident_counts: list[int],
    ga_params: dict,
    capacities: list[int] | None = None,
    hospital_capacities: np.ndarray | list[int] | None = None,
    base_seed: int = 42,
    ga_seeds_per_cell: int = 3,
) -> list[SensitivityResult]:
    """
        Per scenario, subset the first n_accidents rows, run capacitated greedy,
        run GA across multiple seeds, and record improvement %. If
        hospital_capacities is provided, run in per-hospital mode. Otherwise,
        capacities (fixed scalar caps) can be used for compatibility.

    Uses reduced GA parameters for speed (150 gen, pop 80).
    Returns results table sorted by scenario order.
    """
    # Lighter params so the sweep runs quickly
    fast_params = dict(ga_params)
    fast_params["generations"]    = 150
    fast_params["population_size"] = 80
    fast_params["stagnation_limit"] = 15

    max_accidents = distance_matrix.shape[0]
    results: list[SensitivityResult] = []

    if hospital_capacities is not None:
        cap_vec = np.asarray(hospital_capacities, dtype=int)
        n_hosp = distance_matrix.shape[1]
        if cap_vec.ndim == 0:
            cap_vec = np.full(n_hosp, int(cap_vec), dtype=int)
        if cap_vec.shape[0] != n_hosp:
            raise ValueError(
                f"hospital_capacities length {cap_vec.shape[0]} does not match hospitals {n_hosp}"
            )

        cap_label = f"{int(cap_vec.min())}-{int(cap_vec.max())} (synthetic per-hospital)"
        total_slots = int(cap_vec.sum())

        for n_acc in sorted(accident_counts):
            n = min(n_acc, max_accidents)
            dm = distance_matrix[:n, :]

            if total_slots < n:
                print(
                    f"  [Sensitivity] n_acc={n:>2}, cap={cap_label}  →  INFEASIBLE "
                    f"(need {n} slots, have {total_slots})"
                )
                results.append(SensitivityResult(n, cap_label, 0.0, 0.0, 0.0))
                continue

            g = greedy_assign_capacitated(dm, cap_vec)
            greedy_min = g.total_time / 60.0

            best_ga_time = float("inf")
            for seed_offset in range(ga_seeds_per_cell):
                r = run_ga(
                    dm,
                    fast_params,
                    seed=base_seed + seed_offset,
                    hospital_capacity=cap_vec,
                )
                if r.best_total_time < best_ga_time:
                    best_ga_time = r.best_total_time

            ga_min = best_ga_time / 60.0
            improvement = ((greedy_min - ga_min) / greedy_min * 100
                           if greedy_min > 0 else 0.0)

            results.append(SensitivityResult(n, cap_label, greedy_min, ga_min, improvement))
            print(
                f"  [Sensitivity] n_acc={n:>2}, cap={cap_label}  →  "
                f"Greedy={greedy_min:.2f} min, GA={ga_min:.2f} min, "
                f"Improvement={improvement:+.2f}%"
            )
        return results

    if not capacities:
        raise ValueError("Provide either hospital_capacities or capacities.")

    for cap in sorted(capacities):
        for n_acc in sorted(accident_counts):
            n = min(n_acc, max_accidents)
            dm = distance_matrix[:n, :]          # first n accident rows
            n_hosp = dm.shape[1]

            # Skip truly infeasible combos (can't assign everyone)
            if cap * n_hosp < n:
                print(f"  [Sensitivity] n_acc={n:>2}, cap={cap}  →  INFEASIBLE "
                      f"(need {n} slots, have {cap*n_hosp})")
                results.append(SensitivityResult(n, str(cap), 0.0, 0.0, 0.0))
                continue

            # ── Greedy ────────────────────────────────────────────────────────
            g = greedy_assign_capacitated(dm, cap)
            greedy_min = g.total_time / 60.0

            # ── GA (multiple seeds → best) ────────────────────────────────────
            best_ga_time = float("inf")
            for seed_offset in range(ga_seeds_per_cell):
                r = run_ga(
                    dm,
                    fast_params,
                    seed=base_seed + seed_offset,
                    hospital_capacity=cap,
                )
                if r.best_total_time < best_ga_time:
                    best_ga_time = r.best_total_time

            ga_min = best_ga_time / 60.0
            improvement = ((greedy_min - ga_min) / greedy_min * 100
                           if greedy_min > 0 else 0.0)

            results.append(SensitivityResult(n, str(cap), greedy_min, ga_min, improvement))
            print(
                f"  [Sensitivity] n_acc={n:>2}, cap={cap}  →  "
                f"Greedy={greedy_min:.2f} min, GA={ga_min:.2f} min, "
                f"Improvement={improvement:+.2f}%"
            )

    return results


# ── Stability study ───────────────────────────────────────────────────────────
class StabilityResult(NamedTuple):
    run_times_min: list[float]    # per-run best total time (minutes)
    mean_min:      float
    std_min:       float
    best_min:      float
    worst_min:     float


def run_stability(
    distance_matrix: np.ndarray,
    ga_params: dict,
    hospital_capacity: int | np.ndarray | list[int],
    n_runs: int = 10,
    base_seed: int = 0,
) -> StabilityResult:
    """
    Run GA n_runs times (different seeds) on the full distance matrix.
    Returns mean, std, best, and worst total response times.
    """
    times: list[float] = []
    for run_idx in range(n_runs):
        r = run_ga(
            distance_matrix,
            ga_params,
            seed=base_seed + run_idx,
            hospital_capacity=hospital_capacity,
        )
        times.append(r.best_total_time / 60.0)
        print(
            f"  [Stability] Run {run_idx+1:>2}/{n_runs}  →  "
            f"{r.best_total_time/60:.4f} min"
        )

    arr = np.array(times)
    return StabilityResult(
        run_times_min=times,
        mean_min=float(arr.mean()),
        std_min=float(arr.std()),
        best_min=float(arr.min()),
        worst_min=float(arr.max()),
    )


# ── CSV export ────────────────────────────────────────────────────────────────
def save_sensitivity_csv(results: list[SensitivityResult], path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["N Accidents", "Capacity", "Greedy (min)",
                    "GA (min)", "Improvement (%)"])
        for r in results:
            w.writerow([
                r.n_accidents,
                r.capacity,
                round(r.greedy_time_min, 4),
                round(r.ga_time_min, 4),
                round(r.improvement_pct, 4),
            ])
    print(f"[sensitivity] CSV saved → {path}")
