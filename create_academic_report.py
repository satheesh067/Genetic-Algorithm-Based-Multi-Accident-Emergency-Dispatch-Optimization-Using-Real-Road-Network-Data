"""
create_academic_report.py
-------------------------
Builds a formal academic PDF report using project outputs.

Usage:
    c:/Users/manne/Downloads/SCT_project/.venv/Scripts/python.exe create_academic_report.py
"""

from __future__ import annotations

import csv
import json
import pathlib
from datetime import date

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = pathlib.Path(__file__).parent
OUTPUT_DIR = ROOT / "output"

RESULTS_CSV = OUTPUT_DIR / "results.csv"
TIMING_JSON = OUTPUT_DIR / "timing.json"
STABILITY_JSON = OUTPUT_DIR / "stability.json"

IMG_CONV = OUTPUT_DIR / "convergence_plot.png"
IMG_COMP = OUTPUT_DIR / "comparison_chart.png"
IMG_SENS = OUTPUT_DIR / "sensitivity_plot.png"

PDF_OUT = OUTPUT_DIR / "academic_report_custom.pdf"


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "title",
            parent=base["Title"],
            alignment=TA_CENTER,
            fontSize=20,
            leading=26,
            textColor=colors.HexColor("#123A63"),
        ),
        "h1": ParagraphStyle(
            "h1",
            parent=base["Heading1"],
            fontSize=14,
            leading=18,
            textColor=colors.HexColor("#123A63"),
            spaceBefore=12,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#1D5C94"),
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["BodyText"],
            alignment=TA_JUSTIFY,
            fontSize=10,
            leading=15,
            spaceAfter=6,
        ),
        "caption": ParagraphStyle(
            "caption",
            parent=base["BodyText"],
            alignment=TA_CENTER,
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#555555"),
            spaceAfter=6,
        ),
    }


def load_data() -> dict:
    data = {
        "n_acc": 0,
        "n_hosp": 0,
        "ga_min": 0.0,
        "greedy_min": 0.0,
        "improvement_pct": 0.0,
        "ga_pop": 0,
        "ga_gen": 0,
        "cap_min": 0,
        "cap_max": 0,
        "ga_ms": 0.0,
        "greedy_ms": 0.0,
        "stability": {},
        "rows": [],
    }

    if TIMING_JSON.exists():
        timing = json.loads(TIMING_JSON.read_text(encoding="utf-8"))
        data["n_acc"] = int(timing.get("num_accidents", 0))
        data["n_hosp"] = int(timing.get("num_hospitals", 0))
        data["ga_min"] = float(timing.get("ga_time_min", 0.0))
        data["greedy_min"] = float(timing.get("greedy_cap_time_min", 0.0))
        data["ga_pop"] = int(timing.get("ga_population", 0))
        data["ga_gen"] = int(timing.get("ga_generations", 0))
        data["cap_min"] = int(timing.get("hospital_capacity_min", 0))
        data["cap_max"] = int(timing.get("hospital_capacity_max", 0))
        data["ga_ms"] = float(timing.get("ga_wall_ms", 0.0))
        data["greedy_ms"] = float(timing.get("greedy_wall_ms", 0.0))

    if data["greedy_min"] > 0:
        data["improvement_pct"] = (data["greedy_min"] - data["ga_min"]) / data["greedy_min"] * 100.0

    if STABILITY_JSON.exists():
        data["stability"] = json.loads(STABILITY_JSON.read_text(encoding="utf-8"))

    if RESULTS_CSV.exists():
        with RESULTS_CSV.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                data["rows"].append(row)

    return data


def p(text: str, style: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    return Paragraph(text, styles[style])


def add_img(story: list, path: pathlib.Path, caption: str, width_cm: float, styles: dict[str, ParagraphStyle]) -> None:
    if not path.exists():
        return
    img = Image(str(path))
    img.drawWidth = width_cm * cm
    img.drawHeight = img.drawWidth * 0.62
    story.append(img)
    story.append(p(caption, "caption", styles))


def build_report() -> pathlib.Path:
    styles = _styles()
    d = load_data()

    doc = SimpleDocTemplate(
        str(PDF_OUT),
        pagesize=A4,
        leftMargin=2.0 * cm,
        rightMargin=2.0 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
        title="Academic Report - Emergency Dispatch Optimization",
    )

    story = []

    # 1. Title Page
    story.append(Spacer(1, 2.2 * cm))
    story.append(
        p(
            "Genetic Algorithm-Based Multi-Accident Emergency Dispatch Optimization "
            "Using Real Road Network Data: A Case Study of Kaatpadi, Tamil Nadu",
            "title",
            styles,
        )
    )
    story.append(Spacer(1, 0.7 * cm))
    story.append(p("Academic Project Report", "h2", styles))
    story.append(p(f"Date: {date.today().strftime('%B %d, %Y')}", "body", styles))
    story.append(p("Institution details may be inserted here.", "body", styles))
    story.append(PageBreak())

    # 2. Abstract
    story.append(p("2. Abstract", "h1", styles))
    story.append(
        p(
            "This report presents a capacity-constrained emergency dispatch optimization framework "
            "for the Kaatpadi region. The problem is modeled as a multi-accident assignment task "
            "where each accident location must be allocated to one hospital while minimizing aggregate "
            "response time on a real road network. A greedy nearest-feasible baseline is compared against "
            "a Genetic Algorithm (GA) that performs global search over feasible assignments. The system "
            "uses OpenStreetMap-based shortest-path travel-time estimation and generates reproducible "
            "analytical outputs including assignment tables, convergence plots, and route visualizations.",
            "body",
            styles,
        )
    )
    story.append(p("2.1 Problem Context", "h2", styles))
    story.append(
        p(
            "Multi-incident dispatch requires rapid and globally consistent decisions. Simple nearest-hospital "
            "allocation may become suboptimal or infeasible when capacity limits are active.",
            "body",
            styles,
        )
    )
    story.append(p("2.2 Proposed Approach", "h2", styles))
    story.append(
        p(
            "The implemented pipeline computes a travel-time matrix from the road graph, then solves the dispatch "
            "problem using both greedy assignment and a GA with tournament selection, crossover, mutation, elitism, "
            "and stagnation-aware adaptation.",
            "body",
            styles,
        )
    )
    story.append(p("2.3 Key Results", "h2", styles))
    story.append(
        p(
            f"For {d['n_acc']} accidents and {d['n_hosp']} hospitals, capacitated greedy total time is "
            f"{d['greedy_min']:.2f} minutes, while GA total time is {d['ga_min']:.2f} minutes. "
            f"Measured relative change is {d['improvement_pct']:.2f}% (positive means GA is better).",
            "body",
            styles,
        )
    )
    story.append(p("2.4 Contributions", "h2", styles))
    story.append(
        p(
            "Key contributions include a reproducible network-aware dispatch model, explicit capacity handling, "
            "baseline-vs-GA comparative analysis, and publication-ready visual reporting.",
            "body",
            styles,
        )
    )

    # 3. Introduction
    story.append(p("3. Introduction", "h1", styles))
    story.append(p("3.1 Background and Motivation", "h2", styles))
    story.append(
        p(
            "Emergency transport quality strongly affects trauma outcomes. In concurrent incidents, local dispatch "
            "decisions can produce network-wide inefficiencies if hospitals are not balanced by capacity and route cost.",
            "body",
            styles,
        )
    )
    story.append(p("3.2 Emergency Dispatch Optimization Context", "h2", styles))
    story.append(
        p(
            "The study formulates dispatch as a constrained assignment problem over realistic travel-time costs. "
            "Road-network shortest paths are used in place of geometric distance for operational realism.",
            "body",
            styles,
        )
    )
    story.append(p("3.3 Research Gap", "h2", styles))
    story.append(
        p(
            "Many implementations either ignore capacity or use simplified distance assumptions. This work combines "
            "network-based costs, capacity constraints, and evolutionary optimization in a single reproducible framework.",
            "body",
            styles,
        )
    )
    story.append(p("3.4 Scope of the Work", "h2", styles))
    story.append(
        p(
            "The scope includes data extraction, travel-time matrix construction, optimization, performance comparison, "
            "and visualization. Dynamic ambulance routing and real-time live traffic updates are outside current scope.",
            "body",
            styles,
        )
    )

    # 4. Problem Statement and Objectives
    story.append(p("4. Problem Statement and Objectives", "h1", styles))
    story.append(p("4.1 Problem Definition", "h2", styles))
    story.append(
        p(
            "Assign each accident to exactly one hospital such that total response time is minimized and no hospital "
            "is allocated beyond its admission capacity.",
            "body",
            styles,
        )
    )
    story.append(p("4.2 Mathematical Formulation", "h2", styles))
    story.append(
        p(
            "Let A be accidents, H be hospitals, T(i,j) be travel time, Cj be capacity, and x(i,j) in {0,1}. "
            "Minimize sum(T(i,j)*x(i,j)) subject to one-hospital-per-accident and per-hospital capacity limits.",
            "body",
            styles,
        )
    )
    story.append(p("4.3 Objective Function", "h2", styles))
    story.append(
        p(
            "Primary objective: minimize total dispatch travel time. In GA evaluation, lower total time corresponds "
            "to higher solution quality.",
            "body",
            styles,
        )
    )
    story.append(p("4.4 Constraints and Assumptions", "h2", styles))
    story.append(
        p(
            f"Model assumptions include static snapshot optimization and fixed hospital capacities within {d['cap_min']} to "
            f"{d['cap_max']} beds per hospital. Ambulance queueing and in-hospital delays are not modeled.",
            "body",
            styles,
        )
    )
    story.append(p("4.5 Project Objectives", "h2", styles))
    story.append(
        p(
            "Objectives are to build a reproducible dispatch pipeline, compare GA and greedy strategies, and generate "
            "quantitative and visual evidence for decision support.",
            "body",
            styles,
        )
    )

    story.append(PageBreak())

    # 5-7 short sections to preserve requested structure
    story.append(p("5. Study Area and Data Description", "h1", styles))
    story.append(
        p(
            "The study uses Kaatpadi, Tamil Nadu as the target region. Accident-prone locations and hospitals are mapped "
            "to the OSM road graph, and travel-time costs are computed by shortest-path evaluation.",
            "body",
            styles,
        )
    )

    story.append(p("6. Methodology", "h1", styles))
    story.append(
        p(
            f"GA configuration used in this run: population size {d['ga_pop']}, generations {d['ga_gen']}. "
            "Greedy nearest-feasible assignment is used as the baseline comparator.",
            "body",
            styles,
        )
    )

    story.append(p("7. Experimental Setup", "h1", styles))
    story.append(
        p(
            f"Observed wall-clock computation times: greedy {d['greedy_ms']:.2f} ms and GA {d['ga_ms']:.2f} ms.",
            "body",
            styles,
        )
    )

    # 8. Results and Visual Analysis with images
    story.append(p("8. Results and Visual Analysis", "h1", styles))

    table_rows = [["Metric", "Value"]]
    table_rows.append(["Accidents", str(d["n_acc"])])
    table_rows.append(["Hospitals", str(d["n_hosp"])])
    table_rows.append(["Greedy Total Time (min)", f"{d['greedy_min']:.2f}"])
    table_rows.append(["GA Total Time (min)", f"{d['ga_min']:.2f}"])
    table_rows.append(["Relative Change (%)", f"{d['improvement_pct']:.2f}"])

    t = Table(table_rows, colWidths=[7.8 * cm, 6.2 * cm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#123A63")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#A8B9C9")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#EEF4FA"), colors.white]),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.4 * cm))

    add_img(
        story,
        IMG_CONV,
        "Figure 1. Convergence behavior of Genetic Algorithm across generations.",
        width_cm=15.5,
        styles=styles,
    )
    add_img(
        story,
        IMG_COMP,
        "Figure 2. Total travel-time comparison between GA and greedy baseline.",
        width_cm=15.5,
        styles=styles,
    )
    add_img(
        story,
        IMG_SENS,
        "Figure 3. Sensitivity analysis over selected GA parameter settings.",
        width_cm=15.5,
        styles=styles,
    )

    story.append(
        p(
            "Interactive route maps are available in output/dispatch_map_ga.html and "
            "output/dispatch_map_greedy.html for detailed spatial inspection.",
            "body",
            styles,
        )
    )

    # 9-13 wrap-up sections
    story.append(p("9. Discussion", "h1", styles))
    story.append(
        p(
            "Results should be interpreted with emphasis on feasibility and stability under capacity constraints. "
            "When relative change is negative, GA in this run underperformed capacitated greedy, indicating that "
            "further parameter tuning or multi-run best-of-N selection may be beneficial.",
            "body",
            styles,
        )
    )

    story.append(p("10. Limitations and Future Work", "h1", styles))
    story.append(
        p(
            "Current limitations include static demand snapshots, lack of ambulance fleet constraints, and absence of "
            "real-time traffic adaptation. Future work may extend the model to dynamic and multi-objective dispatch.",
            "body",
            styles,
        )
    )

    story.append(p("11. Conclusion", "h1", styles))
    story.append(
        p(
            "The project demonstrates a complete emergency-dispatch optimization workflow using real road-network "
            "travel-time modeling, baseline benchmarking, and evolutionary optimization with reproducible reporting.",
            "body",
            styles,
        )
    )

    story.append(p("12. References", "h1", styles))
    story.append(p("OpenStreetMap, OSMnx, NetworkX, NumPy, Pandas, ReportLab.", "body", styles))

    story.append(p("13. Appendices", "h1", styles))
    story.append(
        p(
            "Appendix material includes detailed assignment tables from output/results.csv, runtime summaries from "
            "output/timing.json, and run statistics from output/stability.json.",
            "body",
            styles,
        )
    )

    doc.build(story)
    return PDF_OUT


if __name__ == "__main__":
    out = build_report()
    print(f"Report generated: {out}")
