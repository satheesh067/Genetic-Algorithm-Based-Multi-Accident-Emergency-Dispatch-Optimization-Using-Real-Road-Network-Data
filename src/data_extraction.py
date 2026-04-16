"""
src/data_extraction.py
-----------------------
Road network data using OpenStreetMap (OSM) via the OSMnx library.

No API key, no billing, no account required.

How it works
------------
1. Download the driving road network for Kaatpadi from OSM (cached to GraphML).
2. Add travel-time weights to every edge (length / speed).
3. Snap each accident zone and hospital coordinate to its nearest graph node.
4. Compute Dijkstra shortest-path travel times for every accident–hospital pair.
5. For route visualisation, extract the node sequence and return (lat, lng) points.

Direction assumption
--------------------
Shortest-path travel times are computed in the accident → hospital direction.
Because OSM road graphs are directed (one-way streets respected), times in the
reverse direction may differ slightly — this is expected and acceptable for an
academic optimisation study.
"""

import json
import math
import re
import hashlib
import osmnx as ox
import networkx as nx
import numpy as np

from config import (
    PLACE_NAME,
    BBOX_NORTH, BBOX_SOUTH, BBOX_EAST, BBOX_WEST,
    ACCIDENT_ZONES,
    MAX_HOSPITALS,
    OSM_HOSPITAL_TAGS,
    OSM_HOSPITAL_SEARCH_SCALES,
    SPECIALTY_HOSPITAL_EXCLUDE_KEYWORDS,
    KAATPADI_COORDS,
    VELLORE_COORDS,
    CHENNAI_COORDS,
    KAATPADI_LOCAL_RADIUS_KM,
    VELLORE_LOCAL_RADIUS_KM,
    ROUTE_CORRIDOR_HALF_WIDTH_KM,
    CHENNAI_EXCLUSION_RADIUS_KM,
    ROUTE_BBOX_BUFFER_DEG,
    GRAPH_BBOX_BUFFER_DEG,
    CACHE_GRAPH,
    CACHE_GRAPH_META,
    CACHE_DISTANCE_MATRIX,
)

CACHE_HOSPITALS = CACHE_DISTANCE_MATRIX.parent / "hospitals.json"


def _is_specialty_hospital_name(name: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()
    if not normalized:
        return True
    for kw in SPECIALTY_HOSPITAL_EXCLUDE_KEYWORDS:
        pattern = rf"\b{re.escape(kw.lower())}\b"
        if re.search(pattern, normalized):
            return True
    return False


def _bbox_for_scale(scale: float) -> tuple[float, float, float, float]:
    lat1, lng1 = KAATPADI_COORDS
    lat2, lng2 = CHENNAI_COORDS

    min_lat = min(lat1, lat2)
    max_lat = max(lat1, lat2)
    min_lng = min(lng1, lng2)
    max_lng = max(lng1, lng2)

    lat_pad = ROUTE_BBOX_BUFFER_DEG * scale
    lng_pad = ROUTE_BBOX_BUFFER_DEG * scale

    return (
        min_lng - lng_pad,
        min_lat - lat_pad,
        max_lng + lng_pad,
        max_lat + lat_pad,
    )


def _graph_bbox_from_points(
    accidents: list[dict] | None = None,
    hospitals: list[dict] | None = None,
) -> tuple[float, float, float, float]:
    points: list[tuple[float, float]] = []
    if accidents:
        points.extend((float(a["lat"]), float(a["lng"])) for a in accidents)
    if hospitals:
        points.extend((float(h["lat"]), float(h["lng"])) for h in hospitals)

    if not points:
        return (BBOX_WEST, BBOX_SOUTH, BBOX_EAST, BBOX_NORTH)

    min_lat = min(p[0] for p in points)
    max_lat = max(p[0] for p in points)
    min_lng = min(p[1] for p in points)
    max_lng = max(p[1] for p in points)

    return (
        min_lng - GRAPH_BBOX_BUFFER_DEG,
        min_lat - GRAPH_BBOX_BUFFER_DEG,
        max_lng + GRAPH_BBOX_BUFFER_DEG,
        max_lat + GRAPH_BBOX_BUFFER_DEG,
    )


def _load_cached_graph_bbox() -> tuple[float, float, float, float] | None:
    if not CACHE_GRAPH_META.exists():
        return None
    try:
        with open(CACHE_GRAPH_META, encoding="utf-8") as f:
            payload = json.load(f)
        bbox = payload.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            return None
        return tuple(float(v) for v in bbox)
    except Exception:
        return None


def _save_graph_bbox(bbox: tuple[float, float, float, float]) -> None:
    payload = {
        "bbox": [round(v, 8) for v in bbox],
        "bbox_format": "(west, south, east, north)",
    }
    with open(CACHE_GRAPH_META, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def _bbox_key(bbox: tuple[float, float, float, float] | None) -> tuple[float, float, float, float] | None:
    if bbox is None:
        return None
    return tuple(round(float(v), 8) for v in bbox)


def _to_xy_km(lat: float, lng: float, lat_ref_rad: float) -> tuple[float, float]:
    km_per_deg_lat = 110.574
    km_per_deg_lng = 111.320 * math.cos(lat_ref_rad)
    return lng * km_per_deg_lng, lat * km_per_deg_lat


def _distance_km(a_lat: float, a_lng: float, b_lat: float, b_lng: float) -> float:
    lat_ref_rad = math.radians((a_lat + b_lat) / 2.0)
    ax, ay = _to_xy_km(a_lat, a_lng, lat_ref_rad)
    bx, by = _to_xy_km(b_lat, b_lng, lat_ref_rad)
    return math.hypot(bx - ax, by - ay)


def _project_on_route(lat: float, lng: float) -> tuple[float, float]:
    """Return (t, perpendicular_distance_km) on Kaatpadi->Chennai segment."""
    lat1, lng1 = KAATPADI_COORDS
    lat2, lng2 = CHENNAI_COORDS
    lat_ref_rad = math.radians((lat1 + lat2) / 2.0)

    ax, ay = _to_xy_km(lat1, lng1, lat_ref_rad)
    bx, by = _to_xy_km(lat2, lng2, lat_ref_rad)
    px, py = _to_xy_km(lat, lng, lat_ref_rad)

    abx = bx - ax
    aby = by - ay
    apx = px - ax
    apy = py - ay
    ab_len2 = abx * abx + aby * aby
    if ab_len2 <= 0:
        return -1.0, float("inf")

    t = (apx * abx + apy * aby) / ab_len2
    closest_x = ax + t * abx
    closest_y = ay + t * aby
    dist_km = math.hypot(px - closest_x, py - closest_y)
    return t, dist_km


def _hospital_priority(lat: float, lng: float) -> tuple[int, float]:
    """
    Priority sort key:
      group 0: hospitals around Kaatpadi/Vellore (closest first)
      group 1: hospitals on Kaatpadi->Chennai route corridor (near-start first)
    """
    d_katpadi = _distance_km(lat, lng, KAATPADI_COORDS[0], KAATPADI_COORDS[1])
    d_vellore = _distance_km(lat, lng, VELLORE_COORDS[0], VELLORE_COORDS[1])
    if d_katpadi <= KAATPADI_LOCAL_RADIUS_KM or d_vellore <= VELLORE_LOCAL_RADIUS_KM:
        return (0, min(d_katpadi, d_vellore))

    t, _ = _project_on_route(lat, lng)
    return (1, max(t, 0.0))


def _hospital_beds(name: str, lat: float, lng: float) -> int:
    """Deterministically vary beds by hospital name and location."""
    normalized = re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()
    digest = hashlib.sha1(f"{normalized}|{lat:.6f}|{lng:.6f}".encode("utf-8")).digest()
    bucket = digest[0] % 5  # 0..4

    beds = 2 + bucket
    if any(token in normalized for token in ("government", "medical college", "cmc", "multispeciality", "super specialty", "teaching")):
        beds += 2
    elif any(token in normalized for token in ("general", "hospital")):
        beds += 1
    return max(1, min(beds, 8))


def _parse_hospital_rows(gdf) -> list[dict]:
    hospitals: list[dict] = []
    seen: set[tuple[str, float, float]] = set()
    for _, row in gdf.iterrows():
        name = row.get("name")
        if not name or str(name).strip().lower() in {"", "nan"}:
            continue
        name = str(name).strip()
        if _is_specialty_hospital_name(name):
            continue
        geom = row.geometry
        if geom is None:
            continue
        if geom.geom_type == "Point":
            lat, lng = float(geom.y), float(geom.x)
        else:
            centroid = geom.centroid
            lat, lng = float(centroid.y), float(centroid.x)

        # Exclude Chennai-city hospitals.
        d_chennai = _distance_km(lat, lng, CHENNAI_COORDS[0], CHENNAI_COORDS[1])
        if d_chennai <= CHENNAI_EXCLUSION_RADIUS_KM:
            continue

        # Keep hospitals that are either near Kaatpadi/Vellore or on route corridor.
        d_katpadi = _distance_km(lat, lng, KAATPADI_COORDS[0], KAATPADI_COORDS[1])
        d_vellore = _distance_km(lat, lng, VELLORE_COORDS[0], VELLORE_COORDS[1])
        t, route_dist_km = _project_on_route(lat, lng)
        on_route = (0.0 <= t <= 1.0) and (route_dist_km <= ROUTE_CORRIDOR_HALF_WIDTH_KM)
        in_local = (d_katpadi <= KAATPADI_LOCAL_RADIUS_KM) or (d_vellore <= VELLORE_LOCAL_RADIUS_KM)
        if not (in_local or on_route):
            continue

        key = (name.lower(), round(lat, 6), round(lng, 6))
        if key in seen:
            continue
        seen.add(key)
        hospitals.append({
            "name": name,
            "lat": round(lat, 6),
            "lng": round(lng, 6),
            "beds": _hospital_beds(name, lat, lng),
        })
    hospitals.sort(key=lambda h: (
        _hospital_priority(h["lat"], h["lng"]),
        h["name"].lower(),
        h["lat"],
        h["lng"],
    ))
    return hospitals


def _fetch_osm_hospitals(force_refresh: bool = False) -> list[dict]:
    if CACHE_HOSPITALS.exists() and not force_refresh:
        with open(CACHE_HOSPITALS, encoding="utf-8") as f:
            payload = json.load(f)
        hospitals = payload.get("hospitals", [])
        if len(hospitals) >= MAX_HOSPITALS:
            normalized = []
            for h in hospitals[:MAX_HOSPITALS]:
                beds = _hospital_beds(h["name"], float(h["lat"]), float(h["lng"]))
                normalized.append({**h, "beds": beds})
            if normalized != hospitals[:MAX_HOSPITALS]:
                payload["hospitals"] = normalized
                payload["beds_policy"] = "deterministic_synthetic_per_hospital_from_name_and_location"
                with open(CACHE_HOSPITALS, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2)
            print(f"[data_extraction] Loaded {len(normalized)} hospitals from cache.")
            return normalized

    scales = OSM_HOSPITAL_SEARCH_SCALES
    hospitals: list[dict] = []
    for scale in scales:
        bbox = _bbox_for_scale(scale)
        try:
            gdf = ox.features_from_bbox(bbox=bbox, tags=OSM_HOSPITAL_TAGS)
        except Exception as exc:
            print(f"[data_extraction] OSM hospital query failed at scale {scale:.1f}: {exc}")
            continue
        hospitals = _parse_hospital_rows(gdf)
        print(f"[data_extraction] OSM hospital query at scale {scale:.1f}: {len(hospitals)} hospitals")
        if len(hospitals) >= MAX_HOSPITALS:
            break

    if len(hospitals) < MAX_HOSPITALS:
        raise RuntimeError(
            f"Could not find {MAX_HOSPITALS} hospital features from OSM only. "
            f"Found {len(hospitals)} within expanded search bounds."
        )

    payload = {
        "source": "osm_hospitals_katpadi_vellore_then_katpadi_to_chennai_no_chennai_city",
        "target_count": MAX_HOSPITALS,
        "beds_policy": "generated_when_cache_missing_then_persisted",
        "route_start": {"name": "Kaatpadi", "lat": KAATPADI_COORDS[0], "lng": KAATPADI_COORDS[1]},
        "priority_locality_1": {"name": "Kaatpadi", "lat": KAATPADI_COORDS[0], "lng": KAATPADI_COORDS[1], "radius_km": KAATPADI_LOCAL_RADIUS_KM},
        "priority_locality_2": {"name": "Vellore", "lat": VELLORE_COORDS[0], "lng": VELLORE_COORDS[1], "radius_km": VELLORE_LOCAL_RADIUS_KM},
        "route_end": {"name": "Chennai", "lat": CHENNAI_COORDS[0], "lng": CHENNAI_COORDS[1]},
        "corridor_half_width_km": ROUTE_CORRIDOR_HALF_WIDTH_KM,
        "chennai_exclusion_radius_km": CHENNAI_EXCLUSION_RADIUS_KM,
        "hospitals": hospitals[:MAX_HOSPITALS],
    }
    with open(CACHE_HOSPITALS, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"[data_extraction] Cached {MAX_HOSPITALS} hospitals -> {CACHE_HOSPITALS}")
    return payload["hospitals"]

# ── 1. OSM road graph ─────────────────────────────────────────────────────────
def load_graph(
    force_refresh: bool = False,
    accidents: list[dict] | None = None,
    hospitals: list[dict] | None = None,
):
    """
    Download (or load from cache) the OSM driving network for Kaatpadi.

    Adds edge speeds and travel times via OSMnx built-in methods.
    Cached to data/road_network.graphml — subsequent calls are instant.
    """
    target_bbox = _graph_bbox_from_points(accidents=accidents, hospitals=hospitals)
    cached_bbox = _load_cached_graph_bbox()
    target_key = _bbox_key(target_bbox)
    cached_key = _bbox_key(cached_bbox)

    if CACHE_GRAPH.exists() and not force_refresh and cached_key == target_key:
        print("[data_extraction] Loading road network from cache ...")
        G = ox.load_graphml(str(CACHE_GRAPH))
        print(f"[data_extraction] Graph loaded: {len(G.nodes)} nodes, {len(G.edges)} edges.")
        return G

    if CACHE_GRAPH.exists() and not force_refresh and cached_key is not None and cached_key != target_key:
        print("[data_extraction] Graph cache bbox mismatch; rebuilding graph for current hospitals/accidents.")

    print(f"[data_extraction] Downloading OSM road network for '{PLACE_NAME}' …")
    print("  (This may take 30–60 s on first run — cached afterwards)")
    # OSMnx 2.x uses bbox=(left, bottom, right, top) = (west, south, east, north)
    G = ox.graph_from_bbox(
        bbox=target_bbox,
        network_type="drive",
    )
    G = ox.add_edge_speeds(G)           # mph/kph → m/s per edge
    G = ox.add_edge_travel_times(G)     # travel_time (seconds) per edge
    ox.save_graphml(G, str(CACHE_GRAPH))
    _save_graph_bbox(target_bbox)
    print(f"[data_extraction] Graph cached: {len(G.nodes)} nodes, {len(G.edges)} edges.")
    return G


# ── 2. Accident zones (from config) ──────────────────────────────────────────
def get_accident_zones() -> list[dict]:
    """Return accident zone list from config.py (no API call)."""
    print(f"[data_extraction] Loaded {len(ACCIDENT_ZONES)} accident zones from config.")
    return list(ACCIDENT_ZONES)


# ── 3. Hospitals (from config) ────────────────────────────────────────────────
def get_hospitals(force_refresh: bool = False) -> list[dict]:
    """Return hospital list from OSM hospital features only."""
    hospitals = _fetch_osm_hospitals(force_refresh=force_refresh)
    print(f"[data_extraction] Loaded {len(hospitals)} hospitals.")
    return hospitals


# ── 4. Distance matrix via Dijkstra ──────────────────────────────────────────
def build_distance_matrix(
    accidents: list[dict],
    hospitals: list[dict],
    force_refresh: bool = False,
) -> np.ndarray:
    """
    Return a NumPy matrix  shape=(num_accidents, num_hospitals)  of shortest-
    path travel times in **seconds**, computed on the OSM road network using
    Dijkstra's algorithm (NetworkX).

    Results are cached to data/distance_matrix.json.
    """
    if CACHE_DISTANCE_MATRIX.exists() and not force_refresh:
        with open(CACHE_DISTANCE_MATRIX) as f:
            payload = json.load(f)
        if payload.get("accident_names") == [a["name"] for a in accidents] and \
           payload.get("hospital_names") == [h["name"] for h in hospitals]:
            matrix = np.array(payload["matrix_seconds"])
            print(f"[data_extraction] Loaded distance matrix "
                  f"({matrix.shape[0]}×{matrix.shape[1]}) from cache.")
            return matrix
        print("[data_extraction] Distance matrix cache mismatch; rebuilding.")

    G = load_graph(force_refresh=force_refresh, accidents=accidents, hospitals=hospitals)

    n_acc  = len(accidents)
    n_hosp = len(hospitals)
    print(f"[data_extraction] Computing {n_acc}×{n_hosp} distance matrix "
          f"via Dijkstra on OSM graph …")

    # Snap all coordinates to nearest graph nodes
    acc_nodes  = ox.nearest_nodes(G, X=[a["lng"] for a in accidents],
                                     Y=[a["lat"] for a in accidents])
    hosp_nodes = ox.nearest_nodes(G, X=[h["lng"] for h in hospitals],
                                     Y=[h["lat"] for h in hospitals])

    matrix = np.full((n_acc, n_hosp), 9999.0)
    for i, src in enumerate(acc_nodes):
        for j, dst in enumerate(hosp_nodes):
            try:
                t = nx.shortest_path_length(G, src, dst, weight="travel_time")
                matrix[i, j] = t
            except nx.NetworkXNoPath:
                print(f"  [WARN] No path A{i+1}→H{j+1}. Using 9999s.")

    payload = {
        "accident_names": [a["name"] for a in accidents],
        "hospital_names": [h["name"] for h in hospitals],
        "matrix_seconds": matrix.tolist(),
    }
    with open(CACHE_DISTANCE_MATRIX, "w") as f:
        json.dump(payload, f, indent=2)

    print("[data_extraction] Distance matrix built and cached.")
    return matrix


# ── 5. Route polyline via OSM shortest path ───────────────────────────────────
def get_route_polyline(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> list[tuple[float, float]]:
    """
    Return a list of (lat, lng) tuples for the shortest driving route between
    two coordinates on the OSM road network.  Used for map visualisation only.
    """
    G = load_graph()  # always uses cache after first build
    src = ox.nearest_nodes(G, X=origin[1],      Y=origin[0])
    dst = ox.nearest_nodes(G, X=destination[1], Y=destination[0])
    try:
        node_ids = nx.shortest_path(G, src, dst, weight="travel_time")
        return [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in node_ids]
    except nx.NetworkXNoPath:
        return [origin, destination]
