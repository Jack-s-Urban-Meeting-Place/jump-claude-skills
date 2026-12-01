"""make_campus_data.py: makes campus-data.js, the 3D campus map behind the viewer's "Location" button.

The JUMP campus is the city block between 9th St, 11th St, Myrtle St and Front St in downtown Boise.
This script downloads that block from OpenStreetMap (free, open map data that anyone may reuse with
credit), turns every building, lawn, path, tree and artwork into simple shapes measured in feet, and
writes them into campus-data.js as plain JavaScript. The viewer reads that file, so the map works by
double-clicking index.html with no server.

Every JUMP Attractor sits on the same campus, so the skill ships a ready-made campus-data.js. Run this
only to refresh the map (for example after someone improves the block on openstreetmap.org), or to
correct a building height in HEIGHTS_FT below:

    python make_campus_data.py              (downloads the block, needs internet)
    python make_campus_data.py map.json     (uses an OpenStreetMap download you already have)
    python make_campus_data.py --lidar      (also measures real heights, roof shapes and trees from
                                             the USGS laser scan: see campus_lidar.py)
    python make_campus_data.py --lidar FOLDER   (lidar tiles already downloaded into FOLDER)

Without --lidar, the heights, roofs and trees already measured in campus-data.js are kept.

Why not Google Maps? Google's terms don't allow copying its 3D buildings, Street View or photos into
another map. OpenStreetMap allows it as long as the map says "(c) OpenStreetMap contributors".
"""
import datetime
import json
import math
import pathlib
import sys
import urllib.request

# ----- Settings you might want to change -----

# The middle of the map (the JUMP building). Every position in campus-data.js is in feet from here:
# x = feet east, y = feet north.
ORIGIN_LAT, ORIGIN_LON = 43.6143, -116.2080

# The area to download (a bit bigger than the block, so the streets around it are complete).
BBOX = (-116.2110, 43.6120, -116.2050, 43.6165)   # west, south, east, north

# The four streets around the block, in order around it.
BLOCK_STREETS = ["West Myrtle Street", "South 9th Street", "West Front Street", "South 11th Street"]

# How far past the block's street corners to keep things (feet). Takes in the streets and sidewalks.
MARGIN_FT = 60

# Building heights in feet. OpenStreetMap often has no height, so most are estimates:
# "levels" (floors) times FEET_PER_LEVEL. Put a measured height here, by OpenStreetMap id or name,
# and add "MEASURED" to its comment.
FEET_PER_LEVEL = 13
DEFAULT_LEVELS = 2
HEIGHTS_FT = {
    "JUMP": 75,             # approx: 5 tall floors. OpenStreetMap says 10 levels, which counts half-floors.
    "665384263": 115,       # approx: J.R. Simplot Company headquarters, 1099 W Front St, 8 floors + roof.
}
# Names for buildings OpenStreetMap leaves unnamed (by OpenStreetMap id).
NAMES = {
    "665384263": "J.R. Simplot Company headquarters",
}

# What to keep, and what kind of shape it becomes in the viewer.
AREA_KINDS = {               # OpenStreetMap tag value -> kind
    "grass": "grass", "flowerbed": "flowerbed", "playground": "playground", "pitch": "pitch",
    "parking": "parking", "park": "grass",
}
PATH_WIDTH_FT = {"footway": 8, "path": 6, "cycleway": 10, "pedestrian": 14, "service": 16, "steps": 8}
STREET_WIDTH_FT = {"primary": 62, "secondary": 50, "tertiary": 40, "residential": 32, "unclassified": 30}

SCRIPT_FOLDER = pathlib.Path(__file__).resolve().parent
OUTPUT = SCRIPT_FOLDER / "campus-data.js"


# ----- Reading OpenStreetMap -----

def download():
    url = "https://api.openstreetmap.org/api/0.6/map.json?bbox=" + ",".join(str(v) for v in BBOX)
    request = urllib.request.Request(url, headers={"User-Agent": "jump-campus-map-maker"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def to_feet(lat, lon):
    """Latitude/longitude -> feet east and north of the origin. Fine over one city block."""
    feet_per_degree = 364000
    x = (lon - ORIGIN_LON) * math.cos(math.radians(ORIGIN_LAT)) * feet_per_degree
    y = (lat - ORIGIN_LAT) * feet_per_degree
    return [round(x, 1), round(y, 1)]


def inside(point, polygon):
    """True if the point is inside the polygon (ray casting)."""
    x, y = point
    result = False
    for i in range(len(polygon)):
        x1, y1 = polygon[i]
        x2, y2 = polygon[i - 1]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            result = not result
    return result


def grow(polygon, feet):
    """Push each corner of the block away from its middle, to keep the streets around it too."""
    cx = sum(p[0] for p in polygon) / len(polygon)
    cy = sum(p[1] for p in polygon) / len(polygon)
    grown = []
    for x, y in polygon:
        d = math.hypot(x - cx, y - cy)
        grown.append([x + (x - cx) / d * feet * 1.4, y + (y - cy) / d * feet * 1.4])
    return grown


def previous_measurements():
    """The lidar results in the current campus-data.js, so a run without --lidar keeps them."""
    if not OUTPUT.exists():
        return None
    text = OUTPUT.read_text(encoding="utf-8")
    return json.loads(text[text.index("{"):text.rindex(";")])


def main():
    args = sys.argv[1:]
    use_lidar = "--lidar" in args
    if use_lidar:
        at = args.index("--lidar")
        if at + 1 < len(args) and not args[at + 1].endswith(".json"):
            import campus_lidar
            campus_lidar.TILE_FOLDER = pathlib.Path(args.pop(at + 1))
        args.remove("--lidar")
    if args:
        osm = json.loads(pathlib.Path(args[0]).read_text(encoding="utf-8"))
    else:
        print("Downloading the block from OpenStreetMap...")
        osm = download()
    elements = osm["elements"]
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    ways = [e for e in elements if e["type"] == "way"]

    def points(way):
        return [to_feet(nodes[n]["lat"], nodes[n]["lon"]) for n in way["nodes"] if n in nodes]

    # The block's corners are where each pair of neighbouring streets share a point.
    street_nodes = {name: set() for name in BLOCK_STREETS}
    for way in ways:
        name = way.get("tags", {}).get("name")
        if name in street_nodes and "highway" in way["tags"]:
            street_nodes[name].update(way["nodes"])
    block = []
    for i, name in enumerate(BLOCK_STREETS):
        shared = street_nodes[name] & street_nodes[BLOCK_STREETS[(i + 1) % 4]]
        if not shared:
            sys.exit(f"Can't find where {name} meets {BLOCK_STREETS[(i + 1) % 4]}.")
        node = nodes[sorted(shared)[0]]
        block.append(to_feet(node["lat"], node["lon"]))
    keep_area = grow(block, MARGIN_FT)

    def middle(pts):
        return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]

    buildings, areas, paths, streets, trees, artworks = [], [], [], [], [], []
    for way in ways:
        tags = way.get("tags", {})
        pts = points(way)
        if len(pts) < 2:
            continue
        way_id = str(way["id"])
        if "building" in tags:
            if not inside(middle(pts), block):
                continue
            name = NAMES.get(way_id) or tags.get("name") or ""
            levels = float(tags.get("building:levels", DEFAULT_LEVELS))
            height = HEIGHTS_FT.get(way_id) or HEIGHTS_FT.get(name)
            measured = False
            if height is None and "height" in tags:
                height, measured = float(tags["height"]) * 3.28, True   # OpenStreetMap heights are metres
            if height is None:
                height = levels * FEET_PER_LEVEL
            address = " ".join(v for v in (tags.get("addr:housenumber"), tags.get("addr:street")) if v)
            buildings.append({"id": way_id, "name": name, "address": address, "height": round(height),
                              "estimated": not measured, "points": pts[:-1]})
        elif tags.get("highway") in PATH_WIDTH_FT and inside(middle(pts), block):
            paths.append({"kind": tags["highway"], "width": PATH_WIDTH_FT[tags["highway"]], "points": pts})
        elif tags.get("highway") in STREET_WIDTH_FT:
            kept = [p for p in pts if inside(p, keep_area)]
            if len(kept) >= 2:
                streets.append({"name": tags.get("name", ""), "width": STREET_WIDTH_FT[tags["highway"]],
                                "oneway": tags.get("oneway") == "yes", "points": kept})
        else:
            kind = AREA_KINDS.get(tags.get("landuse")) or AREA_KINDS.get(tags.get("leisure")) \
                or AREA_KINDS.get(tags.get("amenity"))
            if kind and inside(middle(pts), block):
                areas.append({"kind": kind, "name": tags.get("name", ""), "points": pts[:-1]})

    for node in nodes.values():
        tags = node.get("tags", {})
        spot = to_feet(node["lat"], node["lon"])
        if not inside(spot, block):
            continue
        if tags.get("natural") == "tree":
            trees.append({"point": spot, "height": 30, "radius": 10})
        elif tags.get("tourism") == "artwork":
            artworks.append({"name": tags.get("name", "Artwork"), "artist": tags.get("artist_name", ""),
                             "point": spot})

    data = {
        "credit": "Map data (c) OpenStreetMap contributors, openstreetmap.org/copyright (ODbL)",
        "made": datetime.date.today().isoformat(),
        "origin": {"lat": ORIGIN_LAT, "lon": ORIGIN_LON},
        "units": "feet: x = east, y = north, from the middle of the JUMP building",
        # block[i] is where block_streets[i] meets block_streets[i + 1]; the edge into block[i] is block_streets[i].
        "block": block, "block_streets": BLOCK_STREETS, "buildings": buildings, "areas": areas, "paths": paths,
        "streets": streets, "trees": trees, "artworks": artworks,
    }
    if use_lidar:
        import campus_lidar
        campus_lidar.measure(data, to_feet)
    else:
        old = previous_measurements()
        if old and "lidar" in old:
            measured = {b["id"]: b for b in old["buildings"] if "roof" in b}
            for building in buildings:
                if building["id"] in measured:
                    for key in ("roof", "height", "estimated", "source"):
                        building[key] = measured[building["id"]][key]
            data["trees"], data["lidar"] = old["trees"], old["lidar"]
            print("Kept the lidar heights, roofs and trees from the last --lidar run.")
    header = ("// campus-data.js: the JUMP campus block for the 3D Location map (campus.js).\n"
              "// Made by make_campus_data.py from OpenStreetMap. Don't edit by hand: change the\n"
              "// settings in make_campus_data.py and run it again.\n"
              "// Map data (c) OpenStreetMap contributors, available under the Open Database License:\n"
              "// https://www.openstreetmap.org/copyright\n"
              "// Heights, roof shapes and trees (when measured): USGS 3D Elevation Program lidar, public domain.\n")
    OUTPUT.write_text(header + "const CAMPUS_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n",
                      encoding="utf-8")
    print(f"Wrote {OUTPUT.name}: {len(buildings)} buildings, {len(areas)} areas, {len(paths)} paths, "
          f"{len(streets)} streets, {len(data['trees'])} trees, {len(artworks)} artworks")


if __name__ == "__main__":
    main()
