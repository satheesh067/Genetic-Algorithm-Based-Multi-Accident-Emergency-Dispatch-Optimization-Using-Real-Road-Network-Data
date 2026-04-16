import osmnx as ox
from config import BBOX_WEST, BBOX_SOUTH, BBOX_EAST, BBOX_NORTH

tags = {
    "amenity":    ["hospital"],
    "healthcare": ["hospital"],
}

gdf = ox.features_from_bbox(
    bbox=(BBOX_WEST, BBOX_SOUTH, BBOX_EAST, BBOX_NORTH),
    tags=tags,
)

rows = []
seen = set()
for idx, row in gdf.iterrows():
    name = row.get("name", None)
    if not name or str(name).strip() in ("nan", ""):
        continue
    name = str(name).strip()
    if name in seen:
        continue
    seen.add(name)
    geom = row.geometry
    if geom.geom_type == "Point":
        lat, lng = round(geom.y, 4), round(geom.x, 4)
    else:
        c = geom.centroid
        lat, lng = round(c.y, 4), round(c.x, 4)
    rows.append((name, lat, lng))

rows.sort(key=lambda x: x[0])
print(f"Found {len(rows)} named healthcare facilities in Katpadi bbox:\n")
for name, lat, lng in rows:
    print(f'    {{"name": "{name}", "lat": {lat}, "lng": {lng}}},')
