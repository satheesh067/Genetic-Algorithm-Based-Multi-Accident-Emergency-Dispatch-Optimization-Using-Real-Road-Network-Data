"""
app.py
------
Flask web server for the interactive GA Emergency Dispatch map.

Click on the map to place accident zones; the server runs both the Greedy
baseline and the GA in real time and returns colour-coded routes and stats
back to the browser.

Usage
-----
    python app.py
Then open http://127.0.0.1:5000 in your browser.
"""

from __future__ import annotations

import json
import threading
import numpy as np
import networkx as nx
import osmnx as ox
from flask import Flask, jsonify, render_template, request

from config import (
    GA_PARAMS,
    HOSPITAL_CAPACITY,
)
from src.data_extraction import get_hospitals, get_accident_zones, load_graph
from src.greedy_baseline import greedy_assign_capacitated
from src.genetic_algorithm import run_ga

app = Flask(__name__)

# ── Graph loaded once at startup ───────────────────────────────────────────────
_G: nx.MultiDiGraph | None = None
_hosp_nodes: list[int] = []
_hospitals: list[dict] = []
_load_lock = threading.Lock()


def _ensure_graph():
    global _G, _hosp_nodes, _hospitals
    with _load_lock:
        if _G is not None:
            return
        _hospitals = get_hospitals()
        accidents = get_accident_zones()
        _G = load_graph(force_refresh=False, accidents=accidents, hospitals=_hospitals)
        print(f"[app] Graph ready: {len(_G.nodes)} nodes, {len(_G.edges)} edges.")
        # Pre-snap all hospital locations to nearest nodes
        _hosp_nodes = ox.nearest_nodes(
            _G,
            X=[h["lng"] for h in _hospitals],
            Y=[h["lat"] for h in _hospitals],
        )
        print(f"[app] {len(_hospitals)} hospital nodes snapped.")


# ── Compute travel-time matrix on-the-fly for clicked accidents ───────────────
def _build_live_matrix(acc_nodes: list[int]) -> np.ndarray:
    n_acc  = len(acc_nodes)
    n_hosp = len(_hosp_nodes)
    matrix = np.full((n_acc, n_hosp), 9_999.0)
    for i, src in enumerate(acc_nodes):
        for j, dst in enumerate(_hosp_nodes):
            try:
                t = nx.shortest_path_length(_G, src, dst, weight="travel_time")
                matrix[i, j] = t
            except nx.NetworkXNoPath:
                pass
    return matrix


# ── Shortest-path polyline between two nodes ──────────────────────────────────
def _route_polyline(src_node: int, dst_node: int) -> list[list[float]]:
    try:
        nodes = nx.shortest_path(_G, src_node, dst_node, weight="travel_time")
        return [[_G.nodes[n]["y"], _G.nodes[n]["x"]] for n in nodes]
    except nx.NetworkXNoPath:
        return []


# ── Routes ─────────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/hospitals")
def hospitals():
    _ensure_graph()
    return jsonify(_hospitals)


@app.route("/dispatch", methods=["POST"])
def dispatch():
    _ensure_graph()

    body     = request.get_json(force=True)
    clicked  = body.get("accidents", [])   # list of {lat, lng}
    capacities = np.array([int(h.get("beds", HOSPITAL_CAPACITY)) for h in _hospitals], dtype=int)

    if len(clicked) == 0:
        return jsonify({"error": "No accidents provided."}), 400

    # Snap clicked points to nearest graph nodes
    lngs = [p["lng"] for p in clicked]
    lats = [p["lat"] for p in clicked]
    acc_nodes = ox.nearest_nodes(_G, X=lngs, Y=lats)

    # Travel-time matrix
    matrix = _build_live_matrix(list(acc_nodes))

    # ── Greedy ─────────────────────────────────────────────────────────────────
    greedy = greedy_assign_capacitated(matrix, capacities)

    # ── GA (fast params for interactive use) ──────────────────────────────────
    fast_params = dict(GA_PARAMS)
    fast_params["population_size"] = 100
    fast_params["generations"]     = 200
    fast_params["stagnation_limit"] = 15
    ga_result = run_ga(matrix, fast_params, seed=42, hospital_capacity=capacities)

    ga_assignment     = ga_result.best_chromosome
    ga_total_time     = ga_result.best_total_time
    greedy_total_time = greedy.total_time
    improvement_pct   = ((greedy_total_time - ga_total_time) / greedy_total_time * 100
                         if greedy_total_time > 0 else 0.0)

    # ── Build route polylines ─────────────────────────────────────────────────
    ga_routes     = []
    greedy_routes = []
    for i, acc_node in enumerate(acc_nodes):
        ga_h     = int(ga_assignment[i])
        greedy_h = int(greedy.assignment[i])
        ga_routes.append(_route_polyline(acc_node, _hosp_nodes[ga_h]))
        greedy_routes.append(_route_polyline(acc_node, _hosp_nodes[greedy_h]))

    # ── Per-accident detail ───────────────────────────────────────────────────
    details = []
    for i in range(len(clicked)):
        ga_h     = int(ga_assignment[i])
        greedy_h = int(greedy.assignment[i])
        details.append({
            "accident_idx":   i + 1,
            "lat":            clicked[i]["lat"],
            "lng":            clicked[i]["lng"],
            "ga_hospital":    _hospitals[ga_h]["name"],
            "ga_time_min":    round(matrix[i, ga_h] / 60, 2),
            "greedy_hospital":_hospitals[greedy_h]["name"],
            "greedy_time_min":round(matrix[i, greedy_h] / 60, 2),
        })

    # ── Hospital loads ────────────────────────────────────────────────────────
    ga_loads     = np.bincount(ga_assignment,     minlength=len(_hospitals)).tolist()
    greedy_loads = np.bincount(greedy.assignment, minlength=len(_hospitals)).tolist()

    if capacities.size > 0 and int(capacities.min()) == int(capacities.max()):
        capacity_label = str(int(capacities[0]))
    else:
        capacity_label = f"{int(capacities.min())}-{int(capacities.max())} (per hospital)"

    return jsonify({
        "ga": {
            "routes":     ga_routes,
            "assignment": ga_assignment.tolist(),
            "total_min":  round(ga_total_time / 60, 2),
            "loads":      ga_loads,
        },
        "greedy": {
            "routes":     greedy_routes,
            "assignment": greedy.assignment.tolist(),
            "total_min":  round(greedy_total_time / 60, 2),
            "loads":      greedy_loads,
        },
        "improvement_pct": round(improvement_pct, 2),
        "capacity":        capacity_label,
        "details":         details,
        "hospitals":       [h["name"] for h in _hospitals],
        "beds":            capacities.tolist(),
    })


# ── Start ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    _ensure_graph()          # load graph before first request
    app.run(debug=False, port=5000)
