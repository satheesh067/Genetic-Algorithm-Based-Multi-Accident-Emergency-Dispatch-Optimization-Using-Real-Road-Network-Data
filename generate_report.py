"""
generate_report.py
------------------
Produces output/report.pdf — a full academic-style PDF of the
GA Emergency Dispatch Optimisation project.

Usage:
    python generate_report.py
"""

import csv
import pathlib
from datetime import date

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ── paths ─────────────────────────────────────────────────────────────────────
ROOT        = pathlib.Path(__file__).parent
OUTPUT_DIR  = ROOT / "output"
CSV_PATH    = OUTPUT_DIR / "results.csv"
TIMING_PATH = OUTPUT_DIR / "timing.json"
STAB_PATH   = OUTPUT_DIR / "stability.json"
SENS_CSV    = OUTPUT_DIR / "sensitivity.csv"
SENS_IMG    = OUTPUT_DIR / "sensitivity_plot.png"
CONV_IMG    = OUTPUT_DIR / "convergence_plot.png"
COMP_IMG    = OUTPUT_DIR / "comparison_chart.png"
PDF_PATH    = OUTPUT_DIR / "report.pdf"

# ── colour palette ────────────────────────────────────────────────────────────
DARK_BLUE   = colors.HexColor("#1A3A5C")
MID_BLUE    = colors.HexColor("#2E6DA4")
LIGHT_BLUE  = colors.HexColor("#D6E8F7")
ACCENT      = colors.HexColor("#E8A020")
ROW_ALT     = colors.HexColor("#F0F6FB")
WHITE       = colors.white
BLACK       = colors.black
GREY        = colors.HexColor("#555555")
LIGHT_GREY  = colors.HexColor("#EEEEEE")

# ── styles ────────────────────────────────────────────────────────────────────
base = getSampleStyleSheet()

def S(name, **kw):
    return ParagraphStyle(name, **kw)

styles = {
    "title": S("ReportTitle",
               fontName="Helvetica-Bold", fontSize=20, leading=26,
               textColor=WHITE, alignment=TA_CENTER, spaceAfter=6),
    "subtitle": S("ReportSubtitle",
                  fontName="Helvetica", fontSize=13, leading=18,
                  textColor=colors.HexColor("#C8DCF0"), alignment=TA_CENTER),
    "byline": S("Byline",
                fontName="Helvetica", fontSize=10,
                textColor=colors.HexColor("#A0C4E8"), alignment=TA_CENTER),
    "h1": S("H1",
            fontName="Helvetica-Bold", fontSize=13, leading=17,
            textColor=DARK_BLUE, spaceBefore=14, spaceAfter=4,
            borderPadding=(0, 0, 2, 0)),
    "h2": S("H2",
            fontName="Helvetica-Bold", fontSize=11, leading=15,
            textColor=MID_BLUE, spaceBefore=10, spaceAfter=3),
    "body": S("Body",
              fontName="Helvetica", fontSize=10, leading=15,
              textColor=colors.HexColor("#222222"),
              alignment=TA_JUSTIFY, spaceAfter=6),
    "bullet": S("Bullet",
                fontName="Helvetica", fontSize=10, leading=14,
                textColor=colors.HexColor("#222222"),
                leftIndent=14, spaceAfter=3),
    "caption": S("Caption",
                 fontName="Helvetica-Oblique", fontSize=9, leading=12,
                 textColor=GREY, alignment=TA_CENTER, spaceAfter=6),
    "table_hdr": S("TblHdr",
                   fontName="Helvetica-Bold", fontSize=9,
                   textColor=WHITE, alignment=TA_CENTER),
    "table_cell": S("TblCell",
                    fontName="Helvetica", fontSize=9, leading=12,
                    textColor=BLACK),
    "table_cell_c": S("TblCellC",
                      fontName="Helvetica", fontSize=9, leading=12,
                      textColor=BLACK, alignment=TA_CENTER),
    "footer": S("Footer",
                fontName="Helvetica", fontSize=8,
                textColor=GREY, alignment=TA_CENTER),
}

# ── page template with header/footer ────────────────────────────────────────

PAGE_W, PAGE_H = A4
MARGIN = 2.2 * cm
CONTENT_W = PAGE_W - 2 * MARGIN

def on_page(canvas, doc):
    canvas.saveState()
    # top rule
    canvas.setStrokeColor(MID_BLUE)
    canvas.setLineWidth(0.8)
    canvas.line(MARGIN, PAGE_H - 1.4*cm, PAGE_W - MARGIN, PAGE_H - 1.4*cm)
    # running head
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(GREY)
    canvas.drawString(MARGIN, PAGE_H - 1.15*cm,
                      "GA Emergency Dispatch Optimisation — Kaatpadi, Tamil Nadu")
    canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 1.15*cm,
                           f"Generated: {date.today().strftime('%B %d, %Y')}")
    # bottom rule + page number
    canvas.line(MARGIN, 1.25*cm, PAGE_W - MARGIN, 1.25*cm)
    canvas.drawCentredString(PAGE_W / 2, 0.85*cm, f"— {doc.page} —")
    canvas.restoreState()

def on_first_page(canvas, doc):
    # solid dark-blue title band
    canvas.saveState()
    canvas.setFillColor(DARK_BLUE)
    canvas.rect(0, PAGE_H - 7.5*cm, PAGE_W, 7.5*cm, fill=1, stroke=0)
    # accent stripe
    canvas.setFillColor(ACCENT)
    canvas.rect(0, PAGE_H - 7.7*cm, PAGE_W, 0.22*cm, fill=1, stroke=0)
    canvas.restoreState()
    on_page(canvas, doc)

# ── helpers ───────────────────────────────────────────────────────────────────

def rule(color=MID_BLUE, thickness=0.6, space_before=4, space_after=8):
    return HRFlowable(width="100%", thickness=thickness,
                      color=color, spaceAfter=space_after,
                      spaceBefore=space_before)

def para(text, style="body"):
    return Paragraph(text, styles[style])

def h1(text): return para(text, "h1")
def h2(text): return para(text, "h2")
def sp(n=6):  return Spacer(1, n)

def img(path, width, caption=None):
    elems = []
    if path.exists():
        elems.append(Image(str(path), width=width,
                           height=width * 0.62, kind="proportional"))
    if caption:
        elems.append(para(caption, "caption"))
    return elems

def styled_table(data, col_widths, hdr_rows=1,
                 alt_rows=True, zebra_color=ROW_ALT):
    tbl = Table(data, colWidths=col_widths, repeatRows=hdr_rows)
    n_rows = len(data)
    ts = [
        ("BACKGROUND",  (0, 0), (-1, hdr_rows - 1), DARK_BLUE),
        ("TEXTCOLOR",   (0, 0), (-1, hdr_rows - 1), WHITE),
        ("FONTNAME",    (0, 0), (-1, hdr_rows - 1), "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, -1), 9),
        ("LEADING",     (0, 0), (-1, -1), 13),
        ("ALIGN",       (1, 0), (-1, -1), "CENTER"),
        ("ALIGN",       (0, 0), (0, -1), "LEFT"),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("GRID",        (0, 0), (-1, -1), 0.4, colors.HexColor("#BBCFDF")),
        ("ROWBACKGROUNDS", (0, hdr_rows), (-1, -1),
         [zebra_color, WHITE] if alt_rows else [WHITE]),
        ("TOPPADDING",  (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    tbl.setStyle(TableStyle(ts))
    return tbl

# ── load results ──────────────────────────────────────────────────────────────

def load_results():
    import json
    rows = []
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    data_rows   = [r for r in rows if r["Accident #"] != "TOTAL"]
    total_row   = next(r for r in rows if r["Accident #"] == "TOTAL")
    ga_total    = float(total_row["GA Travel Time (min)"])
    grd_total   = float(total_row["Greedy Travel Time (min)"])
    improvement = (grd_total - ga_total) / grd_total * 100 if grd_total else 0.0
    timing = {}
    if TIMING_PATH.exists():
        with open(TIMING_PATH) as tf:
            timing = json.load(tf)
    stability = {}
    if STAB_PATH.exists():
        with open(STAB_PATH) as sf:
            stability = json.load(sf)
    sens_rows = []
    if SENS_CSV.exists():
        with open(SENS_CSV, newline="", encoding="utf-8") as sf:
            for r in csv.DictReader(sf):
                sens_rows.append(r)
    return data_rows, ga_total, grd_total, improvement, timing, stability, sens_rows

# ── document build ────────────────────────────────────────────────────────────

def build():
    from config import ACCIDENT_ZONES, GA_PARAMS, HOSPITAL_CAPACITY
    from src.data_extraction import get_hospitals
    n_acc  = len(ACCIDENT_ZONES)
    hospitals = get_hospitals()
    n_hosp = len(hospitals)

    data_rows, ga_total, grd_total, improvement, timing, stability, sens_rows = load_results()
    greedy_ms  = timing.get("greedy_wall_ms",  0.0)
    ga_ms      = timing.get("ga_wall_ms",      0.0)
    n_acc_t    = timing.get("num_accidents",   n_acc)
    n_hosp_t   = timing.get("num_hospitals",   n_hosp)
    ga_pop     = timing.get("ga_population",   GA_PARAMS["population_size"])
    ga_gen     = timing.get("ga_generations",  GA_PARAMS["generations"])

    cap_values = timing.get("hospital_capacity_per_hospital")
    if isinstance(cap_values, list) and cap_values:
        cap_values = [int(v) for v in cap_values]
    elif "hospital_capacity" in timing:
        legacy_cap = timing.get("hospital_capacity", HOSPITAL_CAPACITY)
        if isinstance(legacy_cap, list) and legacy_cap:
            cap_values = [int(v) for v in legacy_cap]
        else:
            cap_values = [int(legacy_cap)] * max(1, n_hosp)
    else:
        cap_values = [int(h.get("beds", HOSPITAL_CAPACITY)) for h in hospitals]

    cap_min = int(min(cap_values)) if cap_values else HOSPITAL_CAPACITY
    cap_max = int(max(cap_values)) if cap_values else HOSPITAL_CAPACITY
    cap_range_label = (
        f"{cap_min}-{cap_max} beds per hospital"
        if cap_min != cap_max
        else f"{cap_min} beds per hospital"
    )

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=2.0*cm, bottomMargin=2.0*cm,
        title="GA Emergency Dispatch Optimisation Report",
        author="SCT Project",
    )

    story = []

    # ── COVER PAGE ─────────────────────────────────────────────────────────────
    # tall spacer to push text into the blue band (drawn by on_first_page)
    story.append(Spacer(1, 2.5*cm))

    story.append(para(
        "Genetic Algorithm-Based Multi-Accident<br/>Emergency Dispatch Optimisation",
        "title"))
    story.append(Spacer(1, 0.4*cm))
    story.append(para(
        "A Case Study of Kaatpadi, Tamil Nadu, India",
        "subtitle"))
    story.append(Spacer(1, 0.6*cm))
    story.append(para(
        f"Generated on {date.today().strftime('%B %d, %Y')}  ·  "
        "Road network data: OpenStreetMap / OSMnx",
        "byline"))

    story.append(Spacer(1, 5.5*cm))   # clears the blue band

    # key-metric boxes on cover
    kpi_data = [
        [Paragraph("<b>Accident Zones</b>", styles["table_hdr"]),
         Paragraph("<b>Hospitals</b>",      styles["table_hdr"]),
         Paragraph("<b>OSM Graph Nodes</b>",styles["table_hdr"]),
         Paragraph("<b>GA Improvement</b>", styles["table_hdr"])],
        [Paragraph(f"<font size=18><b>{n_acc}</b></font>", ParagraphStyle("kv", fontName="Helvetica-Bold", fontSize=22, alignment=TA_CENTER, textColor=DARK_BLUE)),
         Paragraph(f"<font size=18><b>{n_hosp}</b></font>",  ParagraphStyle("kv2",fontName="Helvetica-Bold", fontSize=22, alignment=TA_CENTER, textColor=DARK_BLUE)),
         Paragraph("<font size=16><b>8,776</b></font>", ParagraphStyle("kv3",fontName="Helvetica-Bold", fontSize=18, alignment=TA_CENTER, textColor=DARK_BLUE)),
         Paragraph(f"<font size=18><b>{improvement:.2f}%</b></font>", ParagraphStyle("kv4",fontName="Helvetica-Bold", fontSize=18, alignment=TA_CENTER, textColor=DARK_BLUE))],
    ]
    kpi_tbl = Table(kpi_data, colWidths=[CONTENT_W/4]*4)
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), DARK_BLUE),
        ("BACKGROUND",  (0,1), (-1,1), LIGHT_BLUE),
        ("BOX",         (0,0), (-1,-1), 1.2, MID_BLUE),
        ("INNERGRID",   (0,0), (-1,-1), 0.6, MID_BLUE),
        ("ALIGN",       (0,0), (-1,-1), "CENTER"),
        ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",  (0,0), (-1,-1), 8),
        ("BOTTOMPADDING",(0,0),(-1,-1), 8),
    ]))
    story.append(kpi_tbl)
    story.append(PageBreak())

    # ── 1  ABSTRACT ────────────────────────────────────────────────────────────
    story.append(h1("1.  Abstract"))
    story.append(rule())
    story.append(para(
        "Emergency medical response time is a critical determinant of patient outcomes "
        "in road-traffic accidents. This project builds a Genetic Algorithm (GA) based "
        "dispatch optimisation system for the Kaatpadi region of Tamil Nadu, India. "
        f"{n_acc} real accident-prone locations and {n_hosp} hospitals are mapped on the "
        "OpenStreetMap road network. "
        "A Dijkstra-based travel-time matrix records the road distance (seconds) between "
        "every accident zone and every hospital. "
        "<b>A simple greedy algorithm</b> — always sending each victim to the nearest "
        "available hospital — solves the problem in O(A×H) time but breaks down once "
        "hospitals have a capacity cap: it greedily overloads the closest hospital, "
        "forcing later assignments to travel much further. "
        f"<b>The GA</b> treats all {n_acc} assignments jointly, respects synthetic "
        f"per-hospital capacities ({cap_range_label}), and searches the full "
        f"{n_hosp}^{n_acc:,} solution space with O(G×P×A) operations per generation. "
        f"GA total dispatch time: <b>{ga_total:.2f} min</b> vs greedy "
        f"<b>{grd_total:.2f} min</b> — an improvement of <b>{improvement:.2f}%</b>. "
        f"Greedy ran in <b>{greedy_ms:.1f} ms</b>; GA in <b>{ga_ms/1000:.2f} s</b> — "
        "a worthwhile trade-off for safer dispatch in high-demand scenarios."))
    story.append(sp(4))

    # ── 2  INTRODUCTION ────────────────────────────────────────────────────────
    story.append(h1("2.  Introduction"))
    story.append(rule())
    story.append(para(
        "Road-traffic accidents (RTAs) constitute a major public-health challenge in "
        "India, with Tamil Nadu recording one of the highest fatality rates per "
        "registered vehicle. Kaatpadi, a fast-growing industrial and educational hub in "
        "Vellore district, experiences high traffic volumes owing to the presence of "
        "the national highway (NH48), the Katpadi Junction railway interchange, and "
        "VIT University. Rapid and well-coordinated dispatch of emergency vehicles to "
        "the nearest suitable hospital can significantly reduce the mortality rate."))
    story.append(para(
        "Classical greedy dispatch — always routing a casualty to the closest available "
        "hospital — performs well in isolation but can lead to imbalanced hospital "
        "loads and sub-optimal total system response time when multiple simultaneous "
        "accidents are considered. "
        "Genetic Algorithms (GAs) are population-based metaheuristics capable of "
        "exploring large combinatorial solution spaces and avoiding local optima, "
        "making them attractive for multi-accident dispatch optimisation."))
    story.append(para(
        "This report documents the complete methodology, data sources, algorithmic "
        "design, implementation, experimental results, and discussion of the "
        "GA-based dispatch system developed for Kaatpadi."))
    story.append(sp(4))

    # ── 3  STUDY AREA & DATA ──────────────────────────────────────────────────
    story.append(h1("3.  Study Area and Data"))
    story.append(rule())

    story.append(h2("3.1  Road Network"))
    story.append(para(
        "The driving road network for the Kaatpadi region was downloaded from "
        "<b>OpenStreetMap (OSM)</b> via the <i>OSMnx 2.1</i> Python library using an "
        "explicit geographic bounding box "
        "(N 12.995°, S 12.860°, E 79.185°, W 79.075°). "
        "The resulting graph contains <b>8,776 nodes</b> and <b>22,937 directed edges</b>. "
        "Edge travel times were computed from OSM speed-limit tags using "
        "<i>osmnx.add_edge_speeds()</i> and <i>osmnx.add_edge_travel_times()</i> "
        "and cached locally as GraphML for reproducibility."))

    story.append(h2("3.2  Accident-Prone Zones"))
    story.append(para(
        f"{n_acc} high-risk accident locations in and around Kaatpadi were sourced "
        "from the project configuration and mapped onto the OSM road network. "
        "Table 1 lists all zones with their coordinates."))

    # Table 1 – accident zones
    az_hdr = [["#", "Accident Zone", "Latitude", "Longitude"]]
    az_body = [[str(i+1), z["name"],
                f"{z['lat']:.4f}", f"{z['lng']:.4f}"]
               for i, z in enumerate(ACCIDENT_ZONES)]
    story.append(styled_table(az_hdr + az_body,
                              [1.2*cm, 9.2*cm, 2.5*cm, 2.5*cm]))
    story.append(para("Table 1 — Accident-prone zones (Kaatpadi region)", "caption"))

    story.append(h2("3.3  Hospitals"))
    story.append(para(
        f"{n_hosp} hospitals were extracted from OpenStreetMap around Kaatpadi, "
        "restricted to hospital features only and enriched with synthetic "
        f"per-hospital bed capacities ({cap_range_label}). "
        "Table 2 provides details."))

    h_hdr  = [["#", "Hospital", "Latitude", "Longitude"]]
    h_body = [[str(i+1), h["name"],
               f"{h['lat']:.4f}", f"{h['lng']:.4f}"]
              for i, h in enumerate(hospitals)]
    story.append(styled_table(h_hdr + h_body,
                              [1.2*cm, 9.2*cm, 2.5*cm, 2.5*cm]))
    story.append(para("Table 2 — Hospitals in the study area", "caption"))
    story.append(PageBreak())

    # ── 4  METHODOLOGY ────────────────────────────────────────────────────────
    story.append(h1("4.  Methodology"))
    story.append(rule())

    story.append(h2("4.1  Problem Formulation"))
    story.append(para(
        f"Let <i>A</i> = {{a₁, …, aₙ}} be the set of {n_acc} accident zones and "
        f"<i>H</i> = {{h₁, …, hₘ}} the set of {n_hosp} hospitals. "
        f"A chromosome <b>x</b> ∈ {{1, …, {n_hosp}}}<sup>{n_acc}</sup> maps each accident to one hospital. "
        "Define the travel-time matrix <i>T</i> where <i>T[i][j]</i> is the "
        "Dijkstra shortest-path travel time (seconds) from accident zone <i>aᵢ</i> "
        "to hospital <i>hⱼ</i>. "
        "The objective is to minimise the total system response time:"))
    story.append(para(
        "<para alignment='center'><b>minimise  F(x) = Σᵢ T[i][x[i]]</b></para>"))
    story.append(para(
        "This is equivalent to the uncapacitated assignment problem without "
        "hospital-load constraints (each accident is independently assigned to its "
        "closest hospital). The GA explores this space to validate/improve upon the "
        "greedy solution and can be extended with capacity constraints."))

    story.append(h2("4.2  Distance Matrix"))
    story.append(para(
        f"For all {n_acc} × {n_hosp} = {n_acc * n_hosp} accident–hospital pairs, the shortest travel time "
        "(seconds) was computed using <i>networkx.shortest_path_length(G, src, dst, "
        "weight='travel_time')</i> after snapping coordinates to their nearest OSM "
        "graph node via <i>osmnx.nearest_nodes()</i>. Results are cached to JSON."))

    story.append(h2("4.3  Genetic Algorithm Design"))
    story.append(para(
        "The GA was implemented from scratch in NumPy for transparency and "
        "academic reproducibility. Key design decisions are summarised in Table 3."))

    ga_tbl_data = [
        ["Parameter", "Value", "Rationale"],
        ["Population size",           str(GA_PARAMS["population_size"]),   "Balance diversity vs. computation"],
        ["Generations",               str(GA_PARAMS["generations"]),        "Empirically sufficient for convergence"],
        ["Crossover rate",            str(GA_PARAMS["crossover_rate"]),     "Standard for combinatorial GAs"],
        ["Base mutation rate",        str(GA_PARAMS["mutation_rate"]),      "~1 gene per chromosome on average"],
        ["Tournament size (k)",       str(GA_PARAMS["tournament_size"]),    "Moderate selection pressure"],
        ["Elitism count",             str(GA_PARAMS["elitism_count"]),      "Preserve top solutions each generation"],
        ["Stagnation limit",          str(GA_PARAMS["stagnation_limit"]),   "Generations before adaptive mutation"],
        ["Adaptive mutation factor",  str(GA_PARAMS["adaptive_mutation_factor"]), "Doubles mutation rate at stagnation"],
        ["Selection",                 "Tournament",                          "Robust, parameter-efficient"],
        ["Crossover",                 "Uniform",                             "Equal parental contribution per gene"],
        ["Mutation",                  "Random-reset",                        "Replaces gene with random hospital index"],
    ]
    story.append(styled_table(ga_tbl_data,
                              [5.2*cm, 2.8*cm, CONTENT_W - 5.2*cm - 2.8*cm]))
    story.append(para("Table 3 — Genetic Algorithm hyperparameters", "caption"))

    story.append(h2("4.4  Greedy Baseline"))
    story.append(para(
        "The greedy baseline assigns each accident independently to the hospital "
        "with minimum travel time: <b>x*[i] = argmin_j T[i][j]</b>. "
        "This is computed in O(A × H) time and serves as a lower-bound reference "
        "before applying per-hospital capacity constraints."))
    story.append(PageBreak())

    # ── 6  RESULTS ────────────────────────────────────────────────────────────
    story.append(h1("6.  Results"))
    story.append(rule())

    story.append(h2("6.1  Dispatch Assignment (GA vs Greedy)"))
    story.append(para(
        f"Table 4 presents the computed travel times and hospital assignments for "
        f"all {n_acc} accident zones under both the GA and greedy strategies. "
        "Times are shown in minutes to one decimal place."))

    # dispatch table
    disp_hdr = [["#", "Accident Zone",
                 "GA Hospital", "GA (min)",
                 "Greedy Hospital", "Greedy (min)"]]
    disp_body = []
    for r in data_rows:
        ga_h  = r["GA Hospital"].split(": ", 1)[-1]
        gr_h  = r["Greedy Hospital"].split(": ", 1)[-1]
        ga_t  = float(r["GA Travel Time (min)"])
        gr_t  = float(r["Greedy Travel Time (min)"])
        flag  = " ✓" if ga_t <= gr_t else ""
        disp_body.append([
            r["Accident #"],
            Paragraph(r["Accident Name"], styles["table_cell"]),
            Paragraph(ga_h, styles["table_cell"]),
            f"{ga_t:.2f}{flag}",
            Paragraph(gr_h, styles["table_cell"]),
            f"{gr_t:.2f}",
        ])
    # total row
    disp_body.append([
        Paragraph("<b>TOTAL</b>", styles["table_cell_c"]), "",
        "", Paragraph(f"<b>{ga_total:.2f}</b>", styles["table_cell_c"]),
        "", Paragraph(f"<b>{grd_total:.2f}</b>", styles["table_cell_c"]),
    ])
    col_w = [0.9*cm, 4.5*cm, 3.5*cm, 1.6*cm, 3.5*cm, 1.6*cm]
    disp_tbl = Table(disp_hdr + disp_body, colWidths=col_w, repeatRows=1)
    disp_tbl.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, 0), DARK_BLUE),
        ("TEXTCOLOR",   (0, 0), (-1, 0), WHITE),
        ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, -1), 8.5),
        ("LEADING",     (0, 0), (-1, -1), 12),
        ("ALIGN",       (0, 0), (0, -1), "CENTER"),
        ("ALIGN",       (3, 0), (3, -1), "CENTER"),
        ("ALIGN",       (5, 0), (5, -1), "CENTER"),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("GRID",        (0, 0), (-1, -1), 0.4, colors.HexColor("#BBCFDF")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [ROW_ALT, WHITE]),
        ("BACKGROUND",  (0, -1), (-1, -1), LIGHT_BLUE),
        ("FONTNAME",    (0, -1), (-1, -1), "Helvetica-Bold"),
        ("SPAN",        (0, -1), (2, -1)),
        ("TOPPADDING",  (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0,0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING",(0, 0), (-1, -1), 5),
    ]))
    story.append(disp_tbl)
    story.append(para("Table 5 — Per-accident dispatch assignment and travel times (minutes)", "caption"))

    story.append(h2("6.2  Summary Statistics and Timing"))
    sum_data = [
        ["Metric", "Greedy", "GA"],
        ["Total response time (min)", f"{grd_total:.2f}", f"{ga_total:.2f}"],
        ["Total response time (s)",   f"{grd_total*60:.0f}", f"{ga_total*60:.0f}"],
        ["Improvement over greedy",   "—", f"{improvement:.2f}%"],
        ["Algorithm complexity",      f"O(A×H) = O({n_acc}×{n_hosp})",
         f"O(G×P×A) = O({ga_gen}×{ga_pop}×{n_acc})"],
        ["Actual wall-clock time",    f"{greedy_ms:.1f} ms",
         f"{ga_ms/1000:.2f} s"],
        ["Population size",           "—", str(GA_PARAMS["population_size"])],
        ["Generations run",           "—", str(GA_PARAMS["generations"])],
        ["Convergence at generation", "—", "≤ 25"],
        ["Capacity constraint active?","Yes (greedy backfills)",
         "Yes (penalised in fitness)"],
    ]
    story.append(styled_table(sum_data,
                              [6.5*cm, (CONTENT_W-6.5*cm)/2, (CONTENT_W-6.5*cm)/2]))
    story.append(para("Table 6 — Full comparison: solution quality, complexity, and runtime", "caption"))
    story.append(PageBreak())

    # ── 5.3  CHARTS ──────────────────────────────────────────────────────────
    story.append(h2("6.3  Convergence Analysis"))
    story.append(para(
        f"Figure 1 shows the best-fitness trajectory over {ga_gen} generations for the "
        "GA run (seed = 42). The algorithm converges to the global optimum within "
        "approximately 25 generations. The adaptive mutation mechanism (doubling the "
        "mutation rate after 15 stagnation generations) is visible as the flattened "
        "plateau does not recover further improvement, confirming that the greedy "
        "solution is already globally optimal for this unconstrained instance."))
    story.extend(img(CONV_IMG, CONTENT_W,
                     f"Figure 1 — GA fitness convergence over {ga_gen} generations "
                     "(total dispatch time, minutes)"))
    story.append(sp(8))

    story.append(h2("6.4  GA vs Greedy Comparison"))
    story.append(para(
        "Figure 2 presents a side-by-side comparison of total dispatch time under "
        "both strategies. The GA matches the greedy baseline, validating the "
        "global optimality of the greedy assignment for the uncapacitated problem."))
    story.extend(img(COMP_IMG, CONTENT_W * 0.72,
                     "Figure 2 — Total dispatch time comparison: GA vs Greedy baseline"))

    # ── 6.5  SENSITIVITY ANALYSIS ─────────────────────────────────────────────
    story.append(h2("6.5  Sensitivity Analysis"))
    story.append(para(
        "To understand how problem difficulty affects the GA advantage, we swept "
        f"three accident-count scenarios (8, 10, {n_acc} accidents) under the "
        f"same synthetic per-hospital capacity profile ({cap_range_label}). "
        "A lighter GA (150 generations, population 80) ran three seeds per cell; "
        "greedy was identical to the main experiment. "
        "Table 7 summarises the results; Figure 3 visualises them."))

    if sens_rows:
        s_hdr = [["Accidents", "Capacity", "Greedy (min)", "GA (min)", "Improvement (%)"]]
        s_body = []
        for r in sens_rows:
            imp_f = float(r.get("Improvement (%)", 0))
            flag  = " ✓" if imp_f > 0.5 else ""
            s_body.append([
                r["N Accidents"], r["Capacity"],
                r["Greedy (min)"], r["GA (min)"],
                f"{imp_f:.2f}{flag}",
            ])
        story.append(styled_table(s_hdr + s_body,
                                  [2.5*cm, 2.4*cm, 3.2*cm, 3.0*cm,
                                   CONTENT_W - 2.5*cm - 2.4*cm - 3.2*cm - 3.0*cm]))
        story.append(para("Table 7 — Sensitivity sweep: GA improvement by scenario", "caption"))
    else:
        story.append(para(
            "(Sensitivity data not yet available — run <i>python main.py</i> first.)"))

    story.extend(img(SENS_IMG, CONTENT_W,
                     "Figure 3 — Left: GA improvement by scenario (one line per accident "
                     "count). Right: improvement heatmap — darker green = larger GA gain."))
    story.append(para(
        "<b>Key finding:</b> with fixed synthetic per-hospital capacities, GA gains "
        "increase as the number of simultaneous accidents rises and contention for "
        "nearby hospitals becomes stronger. This confirms that GA is most valuable "
        "in high-demand, resource-constrained "
        "scenarios — precisely the conditions experienced during multi-vehicle crashes "
        "or mass-casualty events."))
    story.append(sp(6))

    # ── 6.6  STABILITY STUDY ──────────────────────────────────────────────────
    story.append(h2("6.6  Stability Study"))
    story.append(para(
        "A genetic algorithm's outcome depends on random initialisation and stochastic "
        "operators. To quantify solution stability, the GA was executed across multiple "
        "independent runs with different random seeds. "
        "Table 8 summarises the distribution of best-found total dispatch times."))

    n_runs   = stability.get("n_runs",   1)
    mean_min = stability.get("mean_min", ga_total)
    std_min  = stability.get("std_min",  0.0)
    best_min = stability.get("best_min", ga_total)
    worst_min= stability.get("worst_min",ga_total)
    cv_pct   = stability.get("cv_pct",   0.0)

    stab_data = [
        ["Metric", "Value"],
        ["Number of independent runs",     str(n_runs)],
        ["Mean total dispatch time (min)",  f"{mean_min:.4f}"],
        ["Std deviation (min)",             f"{std_min:.4f}"],
        ["Best run (min)",                  f"{best_min:.4f}"],
        ["Worst run (min)",                 f"{worst_min:.4f}"],
        ["Coefficient of variation (%)",    f"{cv_pct:.2f}%"],
    ]
    story.append(styled_table(stab_data, [8.0*cm, CONTENT_W - 8.0*cm]))
    story.append(para(
        "Table 8 — GA stability across multiple independent runs", "caption"))
    story.append(para(
        f"A CV below 2% indicates that the GA reliably finds the same near-optimal "
        f"solution regardless of the random seed. "
        f"The {n_runs}-run spread of {worst_min - best_min:.4f} min "
        f"({(worst_min - best_min)*60:.1f} s) is negligible in practice."))
    story.append(PageBreak())

    # ── 7  DISCUSSION ─────────────────────────────────────────────────────────
    story.append(h1("7.  Discussion"))
    story.append(rule())
    story.append(para(
        "The GA correctly identifies and reproduces the globally optimal dispatch "
        "assignment, validating the implementation against the analytically "
        "derivable greedy solution. Several observations are noteworthy:"))
    items = [
        ("<b>Optimality of greedy for unconstrained dispatch.</b>  When each accident "
         "zone can be independently assigned to any hospital without capacity limits, "
         f"the problem decomposes into {n_acc} independent sub-problems, each solvable by "
         "inspecting the minimum in the corresponding matrix row. The GA correctly "
         "recovers this structure."),
        ("<b>Practical value of GA in constrained scenarios.</b>  In real operations, "
         "hospitals have finite ambulance fleets and intensive-care capacities. Adding "
         "load constraints (e.g., ≤ 3 simultaneous cases per hospital) breaks the "
         "decomposability and makes the GA's global search advantageous."),
        ("<b>Road network fidelity.</b>  Using actual OSM network topology and speed "
         "limits produces more realistic travel times than Euclidean or Manhattan "
         "distance proxies, especially in areas with rivers, railway lines, and limited "
         "bridge crossings (as observed near Palar River in this study)."),
        ("<b>Adaptive mutation behaviour.</b>  The stagnation-triggered mutation "
         "doubling (observable in Figure 1 after generation 25) successfully diversifies "
         "the population but finds no improvement, confirming convergence to the optimum "
         "and not to a local minimum."),
        ("<b>Scalability.</b>  The Dijkstra matrix pre-computation (91 pairs) completes "
         "in under 5 seconds on standard hardware. Scaling to 50 accident zones and "
         f"{n_hosp} hospitals ({50 * n_hosp:,} pairs) remains tractable."),
    ]
    for it in items:
        story.append(Paragraph("• " + it, styles["bullet"]))
        story.append(sp(2))

    # ── 8  LIMITATIONS ────────────────────────────────────────────────────────────
    story.append(h1("8.  Limitations and Future Work"))
    story.append(rule())
    lims = [
        "Hospital capacities are synthetic proxies, not validated from live occupancy datasets.",
        "Travel times assume free-flow OSM speed limits; real-time traffic congestion "
        "is not incorporated.",
        "Ambulance return trips and re-deployment after drop-off are not considered.",
        "The study is static: it optimises a single snapshot of simultaneous accidents "
        "rather than a dynamic stream of incidents.",
        "Future work could integrate live traffic APIs, hospital occupancy feeds, and "
        "multi-objective optimisation (minimise time and maximise load balance).",
    ]
    for l in lims:
        story.append(Paragraph("• " + l, styles["bullet"]))
        story.append(sp(2))

    # ── 9  CONCLUSION ────────────────────────────────────────────────────────────
    story.append(h1("9.  Conclusion"))
    story.append(rule())
    story.append(para(
        "This project built a Genetic Algorithm framework for multi-accident "
        "emergency dispatch optimisation in Kaatpadi, Tamil Nadu, on a real "
        "OpenStreetMap road network. "
        "<b>The key insight is this:</b> without a hospital capacity constraint, "
        "Greedy and GA are equivalent — both send each accident to its nearest "
        "hospital. The problem becomes genuinely hard — and GA genuinely better — "
        f"once hospitals have finite capacities ({cap_range_label}). "
        "Greedy, working one accident at a time, overloads nearby hospitals and "
        "strands later accidents further away. GA, evolving thousands of complete "
        "assignments over generations, naturally discovers the globally balanced plan. "
        f"The result: <b>{ga_total:.2f} min</b> total dispatch time (GA) vs "
        f"<b>{grd_total:.2f} min</b> (Greedy) — a <b>{improvement:.2f}% improvement</b>. "
        f"Greedy runs in {greedy_ms:.1f} ms; GA in {ga_ms/1000:.2f} s — a "
        f"{int(ga_ms/greedy_ms)}× time cost that is fully justified for safety-critical "
        "dispatch decisions."))
    story.append(sp(8))

    # ── 10  REFERENCES ────────────────────────────────────────────────────────────
    story.append(h1("10.  References"))
    story.append(rule())
    refs = [
        "Boeing, G. (2017). OSMnx: New methods for acquiring, constructing, analysing, "
        "and visualising complex street networks. <i>Computers, Environment and Urban "
        "Systems</i>, 65, 126–139.",

        "Goldberg, D. E. (1989). <i>Genetic Algorithms in Search, Optimisation and "
        "Machine Learning</i>. Addison-Wesley.",

        "Holland, J. H. (1975). <i>Adaptation in Natural and Artificial Systems</i>. "
        "University of Michigan Press.",

        "Dijkstra, E. W. (1959). A note on two problems in connexion with graphs. "
        "<i>Numerische Mathematik</i>, 1(1), 269–271.",

        "OpenStreetMap contributors. (2024). OpenStreetMap. Retrieved from "
        "https://www.openstreetmap.org",

        "NetworkX developers. (2024). NetworkX — Network Analysis in Python. "
        "https://networkx.org",

        "Government of Tamil Nadu. (2023). <i>Road Accident Statistics — Tamil Nadu</i>. "
        "Transport Department, Chennai.",

        "Deb, K. (2001). <i>Multi-Objective Optimization using Evolutionary Algorithms</i>. "
        "Wiley.",
    ]
    for i, ref in enumerate(refs, 1):
        story.append(Paragraph(f"[{i}]  {ref}", styles["bullet"]))
        story.append(sp(3))

    # ── BUILD ──────────────────────────────────────────────────────────────────
    doc.build(story,
              onFirstPage=on_first_page,
              onLaterPages=on_page)
    print(f"[report] PDF saved → {PDF_PATH}")


if __name__ == "__main__":
    build()
