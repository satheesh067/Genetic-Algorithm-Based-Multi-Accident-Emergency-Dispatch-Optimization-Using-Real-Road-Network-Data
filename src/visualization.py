"""
src/visualization.py
--------------------
All output visualisations for the GA Emergency Dispatch project.

Functions
---------
plot_network_map(accidents, hospitals, save_path)
    → Static overview: accident zones (red) + hospital locations (green).

plot_dispatch_map(accidents, hospitals, assignment, routes, save_path)
    → Interactive folium map with polylines showing optimised dispatch routes.

plot_convergence(fitness_history, save_path)
    → matplotlib: generation vs. best total response time (convergence curve).

plot_comparison(ga_time, greedy_time, save_path)
    → matplotlib: side-by-side bar chart comparing GA vs. greedy total times.
"""

from __future__ import annotations

import numpy as np
import matplotlib
matplotlib.use("Agg")   # non-interactive backend — safe in all environments
import matplotlib.pyplot as plt
import folium

from config import CENTER_COORDS, OUTPUT_DIR

# Colour palette for hospitals (up to 10)
_HOSPITAL_COLOURS = [
    "#e6194b", "#3cb44b", "#4363d8", "#f58231",
    "#911eb4", "#42d4f4", "#f032e6", "#bfef45",
    "#fabed4", "#469990",
]


# ── 1. Network overview map ───────────────────────────────────────────────────
def plot_network_map(
    accidents: list[dict],
    hospitals: list[dict],
    save_path=None,
) -> folium.Map:
    """
    Create a folium map showing all accident zones and hospital locations.
    No dispatch routes — pure overview.

    Markers
    -------
    Accident zones : red circle markers  (numbered A1, A2, …)
    Hospitals      : green markers with a medical cross icon (H1, H2, …)
    """
    if save_path is None:
        save_path = OUTPUT_DIR / "network_map.html"

    m = folium.Map(location=CENTER_COORDS, zoom_start=13, tiles="OpenStreetMap")

    for i, acc in enumerate(accidents, start=1):
        folium.CircleMarker(
            location=(acc["lat"], acc["lng"]),
            radius=8,
            color="red",
            fill=True,
            fill_color="red",
            fill_opacity=0.8,
            tooltip=f"A{i}: {acc['name']}",
            popup=folium.Popup(f"<b>Accident Zone A{i}</b><br>{acc['name']}", max_width=250),
        ).add_to(m)

    for j, hosp in enumerate(hospitals, start=1):
        folium.Marker(
            location=(hosp["lat"], hosp["lng"]),
            icon=folium.Icon(color="green", icon="plus-sign", prefix="glyphicon"),
            tooltip=f"H{j}: {hosp['name']}",
            popup=folium.Popup(f"<b>Hospital H{j}</b><br>{hosp['name']}", max_width=250),
        ).add_to(m)

    m.save(str(save_path))
    print(f"[visualization] Network map saved → {save_path}")
    return m


# ── 2. Optimised dispatch map ──────────────────────────────────────────────────
def plot_dispatch_map(
    accidents: list[dict],
    hospitals: list[dict],
    assignment: np.ndarray,
    routes: list[list[tuple[float, float]]],
    title_label: str = "GA Optimised",
    save_path=None,
) -> folium.Map:
    """
    Interactive dispatch map: accident zones, hospitals, and coloured
    polylines showing which hospital is assigned to each accident.

    Parameters
    ----------
    accidents   : list of accident dicts (name, lat, lng).
    hospitals   : list of hospital dicts (name, lat, lng).
    assignment  : 1-D array of hospital indices, length = num_accidents.
    routes      : list of decoded polylines (one per accident), each a list
                  of (lat, lng) tuples.  Pass [] to skip route lines.
    title_label : label shown in a legend tile, e.g. "GA Optimised" or "Greedy".
    save_path   : output file path.
    """
    if save_path is None:
        save_path = OUTPUT_DIR / "dispatch_map.html"

    m = folium.Map(location=CENTER_COORDS, zoom_start=13, tiles="OpenStreetMap")

    # Draw routes
    for i, route in enumerate(routes):
        hosp_idx = int(assignment[i])
        colour   = _HOSPITAL_COLOURS[hosp_idx % len(_HOSPITAL_COLOURS)]
        if len(route) >= 2:
            folium.PolyLine(
                locations=route,
                color=colour,
                weight=3,
                opacity=0.75,
                tooltip=f"A{i+1} → H{hosp_idx+1}",
            ).add_to(m)

    # Accident markers
    for i, acc in enumerate(accidents, start=1):
        folium.CircleMarker(
            location=(acc["lat"], acc["lng"]),
            radius=9,
            color="red",
            fill=True,
            fill_color="red",
            fill_opacity=0.85,
            tooltip=f"A{i}: {acc['name']}",
            popup=folium.Popup(
                f"<b>Accident A{i}</b><br>{acc['name']}<br>"
                f"Assigned → H{int(assignment[i-1])+1}: {hospitals[int(assignment[i-1])]['name']}",
                max_width=300,
            ),
        ).add_to(m)

    # Hospital markers
    for j, hosp in enumerate(hospitals, start=1):
        colour = _HOSPITAL_COLOURS[(j - 1) % len(_HOSPITAL_COLOURS)]
        folium.Marker(
            location=(hosp["lat"], hosp["lng"]),
            icon=folium.Icon(color="green", icon="plus-sign", prefix="glyphicon"),
            tooltip=f"H{j}: {hosp['name']}",
            popup=folium.Popup(f"<b>Hospital H{j}</b><br>{hosp['name']}", max_width=250),
        ).add_to(m)

    # Simple legend via HTML tile
    legend_html = f"""
    <div style="position:fixed;bottom:30px;left:30px;z-index:999;
                background:white;padding:10px;border:1px solid grey;border-radius:5px;">
      <b>🚑 {title_label} Dispatch</b><br>
      <span style="color:red">●</span> Accident zone<br>
      <span style="color:green">+</span> Hospital
    </div>"""
    m.get_root().html.add_child(folium.Element(legend_html))

    m.save(str(save_path))
    print(f"[visualization] Dispatch map saved → {save_path}")
    return m


# ── 3. Convergence plot ────────────────────────────────────────────────────────
def plot_convergence(
    fitness_history: list[float],
    save_path=None,
) -> None:
    """
    Line chart: Generation (x) vs Best Total Response Time in minutes (y).
    Shows how the GA converges over iterations.
    """
    if save_path is None:
        save_path = OUTPUT_DIR / "convergence_plot.png"

    history_min = [t / 60 for t in fitness_history]   # seconds → minutes

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(range(1, len(history_min) + 1), history_min,
            linewidth=2, color="#4363d8", label="Best total response time")
    ax.set_xlabel("Generation", fontsize=12)
    ax.set_ylabel("Total Response Time (minutes)", fontsize=12)
    ax.set_title("GA Convergence – Kaatpadi Emergency Dispatch", fontsize=14, fontweight="bold")
    ax.legend(fontsize=11)
    ax.grid(True, linestyle="--", alpha=0.5)
    fig.tight_layout()
    fig.savefig(str(save_path), dpi=150)
    plt.close(fig)
    print(f"[visualization] Convergence plot saved → {save_path}")


# ── 4. GA vs Greedy comparison chart ─────────────────────────────────────────
def plot_comparison(
    ga_time: float,
    greedy_time: float,
    save_path=None,
) -> None:
    """
    Grouped bar chart comparing GA and Greedy total response times.

    Annotates the percentage improvement (or 0%) of GA over greedy.
    """
    if save_path is None:
        save_path = OUTPUT_DIR / "comparison_chart.png"

    ga_min     = ga_time     / 60
    greedy_min = greedy_time / 60

    if greedy_time > 0:
        improvement = (greedy_time - ga_time) / greedy_time * 100
    else:
        improvement = 0.0

    labels = ["Greedy (Nearest Hospital)", "Genetic Algorithm"]
    values = [greedy_min, ga_min]
    colours = ["#e6194b", "#3cb44b"]

    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(labels, values, color=colours, width=0.45, edgecolor="black", linewidth=0.8)

    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.05,
            f"{val:.2f} min",
            ha="center", va="bottom", fontsize=11, fontweight="bold",
        )

    sign   = "+" if improvement < 0 else ""
    note   = f"GA improvement: {improvement:.1f}%" if improvement >= 0 else f"Greedy was better by {-improvement:.1f}%"
    ax.set_title(
        f"GA vs Greedy — Total Emergency Response Time\n({note})",
        fontsize=13, fontweight="bold",
    )
    ax.set_ylabel("Total Response Time (minutes)", fontsize=12)
    ax.set_ylim(0, max(values) * 1.25)
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    fig.tight_layout()
    fig.savefig(str(save_path), dpi=150)
    plt.close(fig)
    print(f"[visualization] Comparison chart saved → {save_path}")


# ── 5. Sensitivity analysis plot ─────────────────────────────────────────────
def plot_sensitivity(sensitivity_csv_path, save_path=None) -> None:
    """
        Two-panel figure from the sensitivity analysis CSV:
            Left  — Line chart: x=Capacity setting, y=Improvement%, one line per n_accidents.
            Right — Heatmap:    rows=n_accidents, cols=Capacity setting, cell=Improvement%.

    Parameters
    ----------
    sensitivity_csv_path : path to sensitivity.csv produced by src/sensitivity.py
    save_path            : output PNG path (default: OUTPUT_DIR/sensitivity_plot.png)
    """
    import csv as _csv
    import numpy as _np

    if save_path is None:
        save_path = OUTPUT_DIR / "sensitivity_plot.png"

    # ── Load CSV ──────────────────────────────────────────────────────────────
    rows: list[dict] = []
    with open(sensitivity_csv_path, newline="", encoding="utf-8") as f:
        for row in _csv.DictReader(f):
            cap_raw = row["Capacity"].strip()
            try:
                cap_value: int | str = int(cap_raw)
            except ValueError:
                cap_value = cap_raw
            rows.append({
                "n_acc":   int(row["N Accidents"]),
                "cap":     cap_value,
                "imp":     float(row["Improvement (%)"]),
            })

    if not rows:
        print("[visualization] sensitivity CSV is empty — skipping plot.")
        return

    n_accs = sorted({r["n_acc"] for r in rows})
    if all(isinstance(r["cap"], int) for r in rows):
        caps = sorted({int(r["cap"]) for r in rows})
        numeric_caps = True
    else:
        caps = list(dict.fromkeys(r["cap"] for r in rows))
        numeric_caps = False
    colours = ["#e6194b", "#3cb44b", "#4363d8", "#f58231",
               "#911eb4", "#42d4f4"]

    # Build lookup
    lookup: dict[tuple[int,int], float] = {(r["n_acc"], r["cap"]): r["imp"] for r in rows}

    # ── Figure ────────────────────────────────────────────────────────────────
    fig, (ax_line, ax_heat) = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle(
        "Sensitivity Analysis — GA Improvement over Greedy\n"
        "(Kaatpadi Emergency Dispatch, Vellore)",
        fontsize=13, fontweight="bold",
    )

    # Left: line chart
    x_values = caps if numeric_caps else list(range(len(caps)))
    for idx, n in enumerate(n_accs):
        ys = [lookup.get((n, c), _np.nan) for c in caps]
        ax_line.plot(
            x_values, ys,
            marker="o", linewidth=2,
            color=colours[idx % len(colours)],
            label=f"{n} accidents",
        )
    ax_line.axhline(0, color="gray", linestyle="--", linewidth=0.8)
    ax_line.set_xlabel("Capacity Setting", fontsize=11)
    ax_line.set_ylabel("GA Improvement over Greedy (%)",         fontsize=11)
    ax_line.set_title("Improvement vs. Capacity Setting",        fontsize=11)
    if numeric_caps:
        ax_line.set_xticks(caps)
    else:
        ax_line.set_xticks(x_values)
        ax_line.set_xticklabels([str(c) for c in caps], rotation=12, ha="right")
    ax_line.legend(title="Scenario", fontsize=9)
    ax_line.grid(axis="y", linestyle="--", alpha=0.4)

    # Right: heatmap
    heat_data = _np.array([[lookup.get((n, c), 0.0) for c in caps] for n in n_accs])
    im = ax_heat.imshow(heat_data, aspect="auto", cmap="RdYlGn", vmin=-5, vmax=15)
    ax_heat.set_xticks(range(len(caps)));     ax_heat.set_xticklabels([str(c) for c in caps])
    ax_heat.set_yticks(range(len(n_accs)));   ax_heat.set_yticklabels(n_accs)
    ax_heat.set_xlabel("Capacity Setting",       fontsize=11)
    ax_heat.set_ylabel("Number of Accidents",    fontsize=11)
    ax_heat.set_title("Improvement Heatmap (%)", fontsize=11)
    for ri, n in enumerate(n_accs):
        for ci, c in enumerate(caps):
            val = lookup.get((n, c), 0.0)
            ax_heat.text(ci, ri, f"{val:.1f}", ha="center", va="center",
                         fontsize=9, color="black")
    fig.colorbar(im, ax=ax_heat, label="Improvement (%)")

    fig.tight_layout()
    fig.savefig(str(save_path), dpi=150)
    plt.close(fig)
    print(f"[visualization] Sensitivity plot saved → {save_path}")
