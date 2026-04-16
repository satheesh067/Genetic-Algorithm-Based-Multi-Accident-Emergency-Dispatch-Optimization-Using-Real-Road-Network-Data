"""
config.py
---------
Central configuration for the GA Emergency Dispatch project.

No API key required.
Road network data is downloaded from OpenStreetMap via the OSMnx library.
"""

import pathlib

# -- Study area ---------------------------------------------------------------
PLACE_NAME    = "Kaatpadi, Tamil Nadu, India"   # for display only
CENTER_LAT    = 12.9734
CENTER_LNG    = 79.1369
CENTER_COORDS = (CENTER_LAT, CENTER_LNG)

# Route and locality filters for hospital extraction.
# Selection policy:
# 1) Prefer hospitals around Kaatpadi and Vellore.
# 2) Then include hospitals along the Kaatpadi -> Chennai route corridor.
# 3) Exclude hospitals inside Chennai city catchment.
KAATPADI_COORDS = (12.9734, 79.1369)
VELLORE_COORDS = (12.9165, 79.1325)
CHENNAI_COORDS = (13.0827, 80.2707)

KAATPADI_LOCAL_RADIUS_KM = 20.0
VELLORE_LOCAL_RADIUS_KM = 20.0
ROUTE_CORRIDOR_HALF_WIDTH_KM = 16.0
CHENNAI_EXCLUSION_RADIUS_KM = 28.0

# Extra bbox padding around the Kaatpadi-Chennai segment during OSM fetch.
ROUTE_BBOX_BUFFER_DEG = 0.08
GRAPH_BBOX_BUFFER_DEG = 0.03

# Bounding box for OSM road network download (covers all accident zones + hospitals with buffer)
BBOX_NORTH = 12.999   # covers Arcot Road / Katpadi North (12.9920)
BBOX_SOUTH = 12.855   # covers Sri Narayani Hospital (12.8705) with buffer
BBOX_EAST  = 79.185   # ~1.7 km buffer E
BBOX_WEST  = 79.075   # covers Sri Narayani (79.0900) with buffer

# Maximum hospitals / accident zones to use
MAX_HOSPITALS = 100
MAX_ACCIDENTS = 20

# Fallback beds per hospital.
# Real runs use per-hospital synthetic beds generated in data extraction and
# persisted in hospitals.json. This value is used only when a hospital record
# is missing its beds field.
FIXED_HOSPITAL_BEDS = 2

# Fallback capacity value used when hospital beds are unavailable.
HOSPITAL_CAPACITY = FIXED_HOSPITAL_BEDS

# OSM query tags: keep only hospitals, not clinics or doctors.
OSM_HOSPITAL_TAGS = {
    "amenity": ["hospital"],
    "healthcare": ["hospital"],
}

# Exclude specialized-only hospitals by name keywords.
# This keeps general hospitals and filters out eye/ENT-like specialty centers.
SPECIALTY_HOSPITAL_EXCLUDE_KEYWORDS = [
    "eye",
    "ent",
    "dental",
    "ortho",
    "ivf",
    "fertility",
    "maternity",
    "women",
    "children",
    "pediatric",
    "paediatric",
    "skin",
    "derma",
    "neuro",
    "cardio",
    "urology",
    "oncology",
]

# Progressive bbox expansion factors used to collect enough OSM hospitals.
# Search starts at the project bbox and expands outward until MAX_HOSPITALS is met.
OSM_HOSPITAL_SEARCH_SCALES = [1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.5, 8.0, 10.0]

# -- Accident-prone zones -- pre-geocoded, no Geocoding API needed ------------
# Coordinates manually sourced from OpenStreetMap.
ACCIDENT_ZONES = [
    {"name": "Katpadi Junction (Railway Station)",     "lat": 12.9700, "lng": 79.1325},
    {"name": "VIT University Main Gate",               "lat": 12.9692, "lng": 79.1559},
    {"name": "Katpadi-Vellore Main Road (NH48)",       "lat": 12.9577, "lng": 79.1372},
    {"name": "Sathuvachari Junction",                  "lat": 12.9458, "lng": 79.1498},
    {"name": "Katpadi-Chittoor Road Junction",         "lat": 12.9826, "lng": 79.1357},
    {"name": "Palar Bridge / Katpadi Main Road",       "lat": 12.9425, "lng": 79.1377},
    {"name": "Tollgate Junction",                      "lat": 12.9350, "lng": 79.1250},
    {"name": "Bagayam Junction",                       "lat": 12.9310, "lng": 79.1340},
    {"name": "Saidapet Junction",                      "lat": 12.9650, "lng": 79.1280},
    {"name": "Katpadi Bypass Road",                    "lat": 12.9800, "lng": 79.1500},
    {"name": "Brindavan Nagar Junction",               "lat": 12.9530, "lng": 79.1420},
    {"name": "Katpadi Old Town Road",                  "lat": 12.9740, "lng": 79.1295},
    {"name": "Askews Road / Inner Ring Road Junction", "lat": 12.9389, "lng": 79.1461},
    {"name": "Gandhi Road / Vellore Town",             "lat": 12.9195, "lng": 79.1320},
    {"name": "Kasthuri Nagar Junction",                "lat": 12.9610, "lng": 79.1440},
    {"name": "Sainathapuram Junction",                 "lat": 12.9480, "lng": 79.1290},
    {"name": "VIT Back Gate / Tiruvalam Road",         "lat": 12.9670, "lng": 79.1610},
    {"name": "Konavattam Cross Road",                  "lat": 12.9760, "lng": 79.1210},
    {"name": "Melvisharam Road Junction",              "lat": 12.9870, "lng": 79.1420},
    {"name": "Arcot Road / Katpadi North",             "lat": 12.9920, "lng": 79.1350},
]

# -- Genetic Algorithm parameters ---------------------------------------------
GA_PARAMS = {
    "population_size":   150,
    "generations":       300,
    "mutation_rate":     0.10,
    "crossover_rate":    0.80,
    "tournament_size":   5,
    "elitism_count":     2,
    "stagnation_limit":  20,
    "adaptive_mutation_factor": 2.0,
}

# -- Cache paths --------------------------------------------------------------
DATA_DIR   = pathlib.Path(__file__).parent / "data"
OUTPUT_DIR = pathlib.Path(__file__).parent / "output"

CACHE_GRAPH           = DATA_DIR / "road_network.graphml"
CACHE_GRAPH_META      = DATA_DIR / "road_network_meta.json"
CACHE_DISTANCE_MATRIX = DATA_DIR / "distance_matrix.json"

# Ensure directories exist at import time
DATA_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
