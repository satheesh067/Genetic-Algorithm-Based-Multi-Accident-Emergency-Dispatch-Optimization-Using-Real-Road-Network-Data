"""
main.py
-------
Orchestrator for the GA Emergency Dispatch project (Kaatpadi, Tamil Nadu).

Pipeline
--------
A) Extract / load accident zones and hospitals (OSM / cache).
B) Build distance/time matrix (Dijkstra on OSM graph / cache).
C) Run greedy nearest-hospital baseline (capacity-constrained).
D) Run Genetic Algorithm optimisation (capacity-constrained).
E) Report improvement of GA over greedy.
F) Fetch route polylines for GA assignment (OSM shortest path).
G) Generate all visualisations.
H) Export results to CSV.

Usage
-----
    python main.py
    python main.py --refresh   # force re-download OSM graph + recompute matrix
    python main.py --seed 0 --runs 5
"""

import sys
import time
import json
import argparse
import numpy as np
import pandas as pd

from config import GA_PARAMS, OUTPUT_DIR, HOSPITAL_CAPACITY
from src.data_extraction  import get_accident_zones, get_hospitals, build_distance_matrix, get_route_polyline
from src.genetic_algorithm import run_ga
from src.greedy_baseline   import greedy_assign, greedy_assign_capacitated
from src.visualization     import (
    plot_network_map,
    plot_dispatch_map,
    plot_convergence,
    plot_comparison,
    plot_sensitivity,
)
from src.sensitivity import run_sensitivity, save_sensitivity_csv, run_stability


def parse_args():
    p = argparse.ArgumentParser(description="GA Emergency Dispatch – Kaatpadi")
    p.add_argument("--refresh", action="store_true",
                   help="Force re-fetch all OSM data and rebuild caches")
    p.add_argument("--seed", type=int, default=42,
                   help="Random seed for GA reproducibility (default: 42)")
    p.add_argument("--runs", type=int, default=1,
                   help="Number of independent GA runs (prints best across all runs)")
    return p.parse_args()


def print_section(title: str) -> None:
    width = 60
    print()
    print("=" * width)
    print(f"  {title}")
    print("=" * width)


def main():
    args = parse_args()

    # ── A: Data extraction ────────────────────────────────────────────────────
    print_section("STEP A – Data Extraction")
    t0 = time.time()

    accidents = get_accident_zones()
    hospitals = get_hospitals()
    hospital_capacities = np.array([int(h.get("beds", HOSPITAL_CAPACITY)) for h in hospitals], dtype=int)
    cap_min = int(hospital_capacities.min()) if hospital_capacities.size else HOSPITAL_CAPACITY
    cap_max = int(hospital_capacities.max()) if hospital_capacities.size else HOSPITAL_CAPACITY

    print(f"\n  Accident zones : {len(accidents)}")
    for i, a in enumerate(accidents, 1):
        print(f"    A{i:>2}: {a['name']}  ({a['lat']:.5f}, {a['lng']:.5f})")

    print(f"\n  Hospitals : {len(hospitals)}")
    for j, h in enumerate(hospitals, 1):
        print(f"    H{j}: {h['name']}  ({h['lat']:.5f}, {h['lng']:.5f})")

    # ── B: Distance matrix ────────────────────────────────────────────────────
    print_section("STEP B – Distance Matrix (traffic-aware, seconds)")
    distance_matrix = build_distance_matrix(accidents, hospitals, force_refresh=args.refresh)

    print(f"\n  Matrix shape: {distance_matrix.shape}  "
          f"(min={distance_matrix.min():.0f}s, max={distance_matrix.max():.0f}s)")
    print("\n  Travel-time matrix (minutes):")
    header = "       " + "".join(f"  H{j+1:>4}" for j in range(len(hospitals)))
    print(header)
    for i in range(len(accidents)):
        row_str = "".join(f"   {distance_matrix[i,j]/60:5.1f}" for j in range(len(hospitals)))
        print(f"  A{i+1:>2}:  {row_str}")

    # ── C: Greedy baseline ────────────────────────────────────────────────────
    print_section("STEP C – Greedy Baseline")
    # unconstrained (illustrative — shows why constraint matters)
    t_greedy_start = time.perf_counter()
    greedy_uncap = greedy_assign(distance_matrix)
    hosp_loads_uncap = np.bincount(greedy_uncap.assignment, minlength=len(hospitals))
    print(f"\n  [Unconstrained] assignment: {[f'H{h+1}' for h in greedy_uncap.assignment]}")
    print(f"  [Unconstrained] total time: {greedy_uncap.total_time/60:.2f} min")
    print(f"  Hospital loads (unconstrained): { {f'H{j+1}':int(c) for j,c in enumerate(hosp_loads_uncap) if c>0} }")
    n_nearest = len(hospitals)
    overloaded = int((hosp_loads_uncap > hospital_capacities).sum())
    if overloaded:
        print(f"  \u26a0  {overloaded} hospital(s) exceed their bed capacity")

    # capacity-constrained greedy (the real baseline)
    greedy = greedy_assign_capacitated(distance_matrix, hospital_capacities)
    t_greedy_end = time.perf_counter()
    greedy_wall_ms = (t_greedy_end - t_greedy_start) * 1000
    hosp_loads = np.bincount(greedy.assignment, minlength=len(hospitals))
    print(f"\n  [Per-hospital beds] assignment: {[f'H{h+1}' for h in greedy.assignment]}")
    print(f"  [Per-hospital beds] total time: {greedy.total_time/60:.2f} min  ({greedy.total_time:.0f} s)")
    print(f"  Hospital loads: { {f'H{j+1}':int(c) for j,c in enumerate(hosp_loads) if c>0} }")
    print(f"  Wall-clock time: {greedy_wall_ms:.1f} ms")

    # ── D: GA optimisation ────────────────────────────────────────────────────
    print_section(f"STEP D – Genetic Algorithm ({args.runs} run(s), seed={args.seed})")
    best_result = None
    all_ga_times: list[float] = []
    t_ga_start = time.perf_counter()

    for run_idx in range(args.runs):
        seed = args.seed + run_idx
        print(f"\n  ── Run {run_idx + 1}/{args.runs}  (seed={seed}) ──")
        result = run_ga(distance_matrix, GA_PARAMS, seed=seed,
                hospital_capacity=hospital_capacities)
        all_ga_times.append(result.best_total_time)
        if best_result is None or result.best_total_time < best_result.best_total_time:
            best_result = result

    t_ga_end = time.perf_counter()
    ga_wall_ms = (t_ga_end - t_ga_start) * 1000

    ga_assignment    = best_result.best_chromosome
    ga_total_time    = best_result.best_total_time
    fitness_history  = best_result.fitness_history

    ga_loads = np.bincount(ga_assignment, minlength=len(hospitals))
    print(f"\n  GA assignment : {[f'H{h+1}' for h in ga_assignment]}")
    print(f"  GA total time : {ga_total_time/60:.2f} min  ({ga_total_time:.0f} s)")
    print(f"  Hospital loads: { {f'H{j+1}':int(c) for j,c in enumerate(ga_loads) if c>0} }")
    print(f"  Wall-clock time: {ga_wall_ms:.0f} ms ({ga_wall_ms/1000:.2f} s)")
    load_overflow = ga_loads > hospital_capacities
    if load_overflow.any():
        print(f"  ⚠ WARNING: GA violated capacity at {int(load_overflow.sum())} hospital(s).")
    else:
        print(f"  ✓ All hospital loads within per-hospital beds (feasible solution)")

    # ── E: Improvement ────────────────────────────────────────────────────────
    print_section("STEP E – Comparison: GA vs Greedy")
    if greedy.total_time > 0:
        improvement_pct = (greedy.total_time - ga_total_time) / greedy.total_time * 100
    else:
        improvement_pct = 0.0

    print(f"\n  Unconstrained greedy : {greedy_uncap.total_time/60:.2f} min  (no capacity limit)")
    print(f"  Capacitated greedy   : {greedy.total_time/60:.2f} min  (per-hospital beds)")  
    print(f"  GA (per-hospital beds)          : {ga_total_time/60:.2f} min")
    if improvement_pct >= 0:
        print(f"  Improvement  : {improvement_pct:.2f}% (GA ≤ capacitated greedy)")  
    else:
        print(f"  Note         : GA matched greedy ({-improvement_pct:.2f}% deviation) — "
              "expected for unconstrained assignment problems.")

    # ── F: Fetch dispatch routes ──────────────────────────────────────────────
    print_section("STEP F – Fetching Dispatch Routes (OSM shortest paths)")
    ga_routes: list[list[tuple[float, float]]] = []
    for i, acc in enumerate(accidents):
        hosp_idx = int(ga_assignment[i])
        hosp     = hospitals[hosp_idx]
        print(f"  Fetching route A{i+1} → H{hosp_idx+1}: {hosp['name']} …", end=" ")
        try:
            polyline = get_route_polyline(
                origin=(acc["lat"], acc["lng"]),
                destination=(hosp["lat"], hosp["lng"]),
            )
            ga_routes.append(polyline)
            print(f"OK ({len(polyline)} points)")
        except Exception as exc:
            print(f"FAILED ({exc}) — using straight line.")
            ga_routes.append([(acc["lat"], acc["lng"]), (hosp["lat"], hosp["lng"])])
        time.sleep(0.05)

    # Also fetch greedy routes for dispatch map comparison
    greedy_routes: list[list[tuple[float, float]]] = []
    for i, acc in enumerate(accidents):
        hosp_idx = int(greedy.assignment[i])
        hosp     = hospitals[hosp_idx]
        try:
            polyline = get_route_polyline(
                origin=(acc["lat"], acc["lng"]),
                destination=(hosp["lat"], hosp["lng"]),
            )
            greedy_routes.append(polyline)
        except Exception:
            greedy_routes.append([(acc["lat"], acc["lng"]), (hosp["lat"], hosp["lng"])])
        time.sleep(0.05)

    # ── G: Visualisations ────────────────────────────────────────────────────
    print_section("STEP G – Generating Visualisations")

    plot_network_map(accidents, hospitals)

    plot_dispatch_map(
        accidents, hospitals,
        assignment=ga_assignment,
        routes=ga_routes,
        title_label="GA Optimised",
        save_path=OUTPUT_DIR / "dispatch_map_ga.html",
    )

    plot_dispatch_map(
        accidents, hospitals,
        assignment=greedy.assignment,
        routes=greedy_routes,
        title_label="Greedy Baseline",
        save_path=OUTPUT_DIR / "dispatch_map_greedy.html",
    )

    plot_convergence(fitness_history)
    plot_comparison(ga_total_time, greedy.total_time)

    # ── H0: Save timing JSON ──────────────────────────────────────────────────
    timing = {
        "greedy_wall_ms":        round(greedy_wall_ms, 2),
        "ga_wall_ms":            round(ga_wall_ms, 2),
        "num_accidents":         len(accidents),
        "num_hospitals":         len(hospitals),
        "ga_population":         GA_PARAMS["population_size"],
        "ga_generations":        GA_PARAMS["generations"],
        "hospital_capacity_mode": "synthetic_per_hospital",
        "hospital_capacity_per_hospital": hospital_capacities.tolist(),
        "hospital_capacity_min": cap_min,
        "hospital_capacity_max": cap_max,
        "greedy_uncap_time_min": round(greedy_uncap.total_time / 60, 4),
        "greedy_cap_time_min":   round(greedy.total_time / 60, 4),
        "ga_time_min":           round(ga_total_time / 60, 4),
    }
    timing_path = OUTPUT_DIR / "timing.json"
    with open(timing_path, "w") as tf:
        json.dump(timing, tf, indent=2)
    print(f"  Timing saved → {timing_path}")

    # ── H0b: Save stability JSON ────────────────────────────────────────────────
    ga_times_min = [t / 60.0 for t in all_ga_times]
    stability = {
        "n_runs":          args.runs,
        "run_times_min":   [round(t, 4) for t in ga_times_min],
        "mean_min":        round(float(np.mean(ga_times_min)), 4),
        "std_min":         round(float(np.std(ga_times_min)),  4),
        "best_min":        round(float(np.min(ga_times_min)),  4),
        "worst_min":       round(float(np.max(ga_times_min)),  4),
        "cv_pct":          round(float(np.std(ga_times_min) / np.mean(ga_times_min) * 100)
                                  if np.mean(ga_times_min) > 0 else 0.0, 4),
    }
    stability_path = OUTPUT_DIR / "stability.json"
    with open(stability_path, "w") as sf:
        json.dump(stability, sf, indent=2)
    print(f"  Stability stats saved → {stability_path}")

    # ── H: Save results CSV ───────────────────────────────────────────────────
    print_section("STEP H – Saving Results CSV")
    rows = []
    for i, acc in enumerate(accidents):
        ga_h_idx     = int(ga_assignment[i])
        greedy_h_idx = int(greedy.assignment[i])
        rows.append({
            "Accident #":            i + 1,
            "Accident Name":         acc["name"],
            "GA Hospital":           f"H{ga_h_idx+1}: {hospitals[ga_h_idx]['name']}",
            "GA Travel Time (s)":    round(distance_matrix[i, ga_h_idx], 1),
            "GA Travel Time (min)":  round(distance_matrix[i, ga_h_idx] / 60, 2),
            "Greedy Hospital":       f"H{greedy_h_idx+1}: {hospitals[greedy_h_idx]['name']}",
            "Greedy Travel Time (s)":   round(distance_matrix[i, greedy_h_idx], 1),
            "Greedy Travel Time (min)": round(distance_matrix[i, greedy_h_idx] / 60, 2),
        })

    df = pd.DataFrame(rows)
    totals_row = {
        "Accident #":            "TOTAL",
        "Accident Name":         "",
        "GA Hospital":           "",
        "GA Travel Time (s)":    round(ga_total_time, 1),
        "GA Travel Time (min)":  round(ga_total_time / 60, 2),
        "Greedy Hospital":       "",
        "Greedy Travel Time (s)":   round(greedy.total_time, 1),
        "Greedy Travel Time (min)": round(greedy.total_time / 60, 2),
    }
    df = pd.concat([df, pd.DataFrame([totals_row])], ignore_index=True)

    csv_path = OUTPUT_DIR / "results.csv"
    df.to_csv(csv_path, index=False)
    print(f"\n  Results saved → {csv_path}")

    # ── I: Sensitivity Analysis ────────────────────────────────────────────────
    print_section("STEP I – Sensitivity Analysis")
    try:
        sens_results = run_sensitivity(
            distance_matrix,
            accident_counts=[8, 10, len(accidents)],
            ga_params=GA_PARAMS,
            hospital_capacities=hospital_capacities,
            base_seed=args.seed,
            ga_seeds_per_cell=3,
        )
        sens_csv_path = OUTPUT_DIR / "sensitivity.csv"
        save_sensitivity_csv(sens_results, sens_csv_path)
        plot_sensitivity(sens_csv_path)
        print("  Sensitivity analysis complete.")
    except Exception as exc:
        print(f"  [WARNING] Sensitivity analysis failed: {exc}")

    # ── Final summary ──────────────────────────────────────────────────────────
    elapsed = time.time() - t0
    print_section("SUMMARY")
    print(f"\n  Accidents   : {len(accidents)}")
    print(f"  Hospitals   : {len(hospitals)}")
    print(f"  Capacity    : {cap_min}-{cap_max} beds (synthetic per hospital)")
    print(f"  GA params   : pop={GA_PARAMS['population_size']}, gen={GA_PARAMS['generations']}")
    print(f"  Uncap greedy: {greedy_uncap.total_time/60:.2f} min (no constraint)")
    print(f"  Cap greedy  : {greedy.total_time/60:.2f} min (per-hospital synthetic beds)")
    print(f"  GA time     : {ga_total_time/60:.2f} min")
    print(f"  Improvement : {improvement_pct:.2f}% vs capacitated greedy")
    print(f"  Wall time   : {elapsed:.1f}s")
    print()
    print("  Output files:")
    for fname in [
        "network_map.html",
        "dispatch_map_ga.html",
        "dispatch_map_greedy.html",
        "convergence_plot.png",
        "comparison_chart.png",
        "sensitivity_plot.png",
        "results.csv",
        "timing.json",
        "stability.json",
        "sensitivity.csv",
    ]:
        print(f"    output/{fname}")
    print()


if __name__ == "__main__":
    main()
