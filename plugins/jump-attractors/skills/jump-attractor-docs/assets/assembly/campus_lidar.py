"""campus_lidar.py: measures the campus buildings' real heights and roof shapes, and finds the trees,
from a free USGS laser scan (lidar) of downtown Boise. make_campus_data.py uses this when you run
it with --lidar.

Lidar is a plane flying over with a laser, recording millions of points (about 2 per square foot
here) on roofs, trees and the ground. This scan was flown on 24 October 2023 for the USGS 3D
Elevation Program and is public domain. Two 1 km tiles cover the block; they are about 73 MB each,
so they are downloaded once into your Downloads folder and kept there.

Needs two Python add-ons: python -m pip install laspy lazrs
"""
import math
import pathlib
import urllib.request
import warnings

import numpy as np

# ----- Settings you might want to change -----

TILE_FOLDER = pathlib.Path.home() / "Downloads" / "usgs-lidar-jump-campus"
TILE_URL = ("https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/"
            "ID_SouthernGaps_D23/ID_SouthernGaps_2_D23/LAZ/USGS_LPC_ID_SouthernGaps_D23_{}.laz")
TILES = ["5630_8300", "5640_8300"]   # the two tiles the block sits on
SCAN_DATE = "2023-10-24"

ROOF_CELL_FT = 5        # roof shapes are measured in squares this size
ROOF_STEP_FT = 4        # roof heights are rounded to this, so small bumps don't make walls
SMOOTHING_PASSES = 2    # each pass sets every square to the middle height of its 3x3 neighbours
SPIKE_FT = 10           # a square this much taller than its neighbours is an antenna or a pole: ignored
TREE_CELL_FT = 4
TREE_MIN_FT = 15        # shorter than this isn't counted as a tree
FEET_PER_METRE = 3.28084

# Lidar point kinds (ASPRS classes) in this scan: 1 = not sorted, 2 = ground, 7 and 18 = noise.
GROUND, UNSORTED = 2, 1


def download_tiles():
    TILE_FOLDER.mkdir(parents=True, exist_ok=True)
    paths = []
    for tile in TILES:
        path = TILE_FOLDER / f"USGS_LPC_ID_SouthernGaps_D23_{tile}.laz"
        if not path.exists():
            print(f"Downloading lidar tile {tile} (about 73 MB, can take several minutes)...")
            part = path.with_suffix(".part")
            urllib.request.urlretrieve(TILE_URL.format(tile), part)
            part.rename(path)
        paths.append(path)
    return paths


def utm11(lat, lon):
    """Latitude/longitude -> UTM zone 11 metres (the grid the lidar tiles use)."""
    a, f, k0 = 6378137.0, 1 / 298.257222101, 0.9996
    e2 = f * (2 - f)
    phi, lam, lam0 = math.radians(lat), math.radians(lon), math.radians(-117)
    n = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    t, c = math.tan(phi) ** 2, e2 / (1 - e2) * math.cos(phi) ** 2
    big_a = math.cos(phi) * (lam - lam0)
    m = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64) * phi - (3 * e2 / 8 + 3 * e2 ** 2 / 32) * math.sin(2 * phi)
             + (15 * e2 ** 2 / 256) * math.sin(4 * phi))
    east = k0 * n * (big_a + (1 - t + c) * big_a ** 3 / 6) + 500000
    north = k0 * (m + n * math.tan(phi) * (big_a ** 2 / 2 + (5 - t + 9 * c) * big_a ** 4 / 24))
    return east, north


def load_points(paths, origin_lat, origin_lon, to_feet):
    """Read the tiles and return the points near the block as map feet (x east, y north, z up)."""
    import laspy
    e0, n0 = utm11(origin_lat, origin_lon)
    # Measure which way north and east point on the UTM grid (it's turned about half a degree here),
    # and how many map feet one metre is, using the same converter as the rest of the map.
    step = 0.001
    en, nn = utm11(origin_lat + step, origin_lon)
    ee, ne = utm11(origin_lat, origin_lon + step)
    north = np.array([en - e0, nn - n0])
    east = np.array([ee - e0, ne - n0])
    feet_n = to_feet(origin_lat + step, origin_lon)[1] / np.linalg.norm(north)
    feet_e = to_feet(origin_lat, origin_lon + step)[0] / np.linalg.norm(east)
    north, east = north / np.linalg.norm(north), east / np.linalg.norm(east)

    xs, ys, zs, kinds = [], [], [], []
    for path in paths:
        las = laspy.read(path)
        d_e, d_n = np.asarray(las.x) - e0, np.asarray(las.y) - n0
        near = (np.abs(d_e) < 300) & (np.abs(d_n) < 300)    # 300 m around JUMP is plenty
        d_e, d_n = d_e[near], d_n[near]
        xs.append((d_e * east[0] + d_n * east[1]) * feet_e)
        ys.append((d_e * north[0] + d_n * north[1]) * feet_n)
        zs.append(np.asarray(las.z)[near] * FEET_PER_METRE)
        kinds.append(np.asarray(las.classification)[near])
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(zs), np.concatenate(kinds)


def inside_many(px, py, polygon):
    """For arrays of points: True where the point is inside the polygon."""
    result = np.zeros(px.shape, bool)
    for i in range(len(polygon)):
        x1, y1 = polygon[i]
        x2, y2 = polygon[i - 1]
        if y1 != y2:
            result ^= ((y1 > py) != (y2 > py)) & (px < x1 + (py - y1) * (x2 - x1) / (y2 - y1))
    return result


def neighbour_stack(grid):
    """The 3x3 neighbourhood of every cell, stacked (cells past the edge are NaN)."""
    padded = np.pad(grid, 1, constant_values=np.nan)
    rows, cols = grid.shape
    return np.stack([padded[1 + dr:1 + dr + rows, 1 + dc:1 + dc + cols]
                     for dr in (-1, 0, 1) for dc in (-1, 0, 1)])


def roof_grid(building, x, y, z, ground, angle):
    """Measure one building's roof as a grid of heights, lined up with the streets."""
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    pts = np.array(building["points"])
    u_poly = pts[:, 0] * cos_a + pts[:, 1] * sin_a        # turn everything so the grid follows the streets
    v_poly = -pts[:, 0] * sin_a + pts[:, 1] * cos_a
    u0, v0 = u_poly.min(), v_poly.min()
    cols = int(math.ceil((u_poly.max() - u0) / ROOF_CELL_FT))
    rows = int(math.ceil((v_poly.max() - v0) / ROOF_CELL_FT))

    u = x * cos_a + y * sin_a
    v = -x * sin_a + y * cos_a
    col = np.floor((u - u0) / ROOF_CELL_FT).astype(int)
    row = np.floor((v - v0) / ROOF_CELL_FT).astype(int)
    ok = (col >= 0) & (col < cols) & (row >= 0) & (row < rows)
    grid = np.full((rows, cols), np.nan)
    np.fmax.at(grid, (row[ok], col[ok]), z[ok] - ground)

    # Ignore antennas and poles: squares far above their neighbours take the neighbours' middle height.
    around = np.nanmedian(neighbour_stack(grid), axis=0)
    spikes = grid > around + SPIKE_FT
    grid[spikes] = around[spikes]

    # Keep only squares whose middle is inside the building outline; fill any gaps from neighbours.
    cu = u0 + (np.arange(cols) + 0.5) * ROOF_CELL_FT
    cv = v0 + (np.arange(rows) + 0.5) * ROOF_CELL_FT
    cu, cv = np.meshgrid(cu, cv)
    cx, cy = cu * cos_a - cv * sin_a, cu * sin_a + cv * cos_a
    inside = inside_many(cx, cy, building["points"])
    for _ in range(6):
        gaps = inside & np.isnan(grid)
        if not gaps.any():
            break
        grid[gaps] = np.nanmean(neighbour_stack(grid), axis=0)[gaps]
    # Smooth out rooftop equipment, railings and edge squares that are half roof, half ground.
    grid[~inside] = np.nan
    for _ in range(SMOOTHING_PASSES):
        grid = np.where(inside, np.nanmedian(neighbour_stack(grid), axis=0), np.nan)
    grid[~inside] = 0
    grid = np.nan_to_num(np.clip(grid, 0, None))
    grid = np.round(grid / ROOF_STEP_FT) * ROOF_STEP_FT
    return {"cell": ROOF_CELL_FT, "angle": round(math.degrees(angle), 2), "u0": round(u0, 1),
            "v0": round(v0, 1), "cols": cols, "rows": rows, "h": grid.astype(int).ravel().tolist()}, grid[inside]


def find_trees(x, y, z, ground, block, buildings):
    """Tree tops: high points outside the buildings, taller than everything within 8 feet."""
    xs, ys = [p[0] for p in block], [p[1] for p in block]
    x0, y0 = min(xs), min(ys)
    cols = int((max(xs) - x0) / TREE_CELL_FT) + 1
    rows = int((max(ys) - y0) / TREE_CELL_FT) + 1
    col = ((x - x0) / TREE_CELL_FT).astype(int)
    row = ((y - y0) / TREE_CELL_FT).astype(int)
    ok = (col >= 0) & (col < cols) & (row >= 0) & (row < rows)
    canopy = np.zeros((rows, cols))
    np.maximum.at(canopy, (row[ok], col[ok]), z[ok] - ground)

    cx, cy = np.meshgrid(x0 + (np.arange(cols) + 0.5) * TREE_CELL_FT, y0 + (np.arange(rows) + 0.5) * TREE_CELL_FT)
    keep = inside_many(cx, cy, block)
    for b in buildings:
        keep &= ~inside_many(cx, cy, b["points"])
    # Stay 2 squares (8 ft) away from walls, so building edges don't count as trees.
    for _ in range(2):
        keep &= np.nan_to_num(np.nanmin(neighbour_stack(np.where(keep, 1.0, 0.0)), axis=0), nan=0) > 0
    canopy[~keep] = 0
    canopy[canopy > 90] = 0                            # taller than any tree here: a building edge or noise

    tallest_near = np.nanmax(np.stack([np.roll(np.roll(canopy, dr, 0), dc, 1)
                                       for dr in range(-2, 3) for dc in range(-2, 3)]), axis=0)
    leafy_near = sum((np.roll(np.roll(canopy, dr, 0), dc, 1) > 8).astype(int)
                     for dr in range(-2, 3) for dc in range(-2, 3))
    tops = (canopy >= TREE_MIN_FT) & (canopy >= tallest_near) & (leafy_near >= 8)   # 8+: not a lamp post
    trees = []
    for r, c in zip(*np.nonzero(tops)):
        height = float(canopy[r, c])
        trees.append({"point": [round(float(cx[r, c]), 1), round(float(cy[r, c]), 1)],
                      "height": round(height), "radius": round(min(22, max(7, height * 0.3)))})
    return trees


def measure(data, to_feet):
    """Add measured heights, roof shapes and trees to the campus data (changes `data`)."""
    paths = download_tiles()
    x, y, z, kind = load_points(paths, data["origin"]["lat"], data["origin"]["lon"], to_feet)
    in_block = inside_many(x, y, data["block"])
    ground = float(np.median(z[in_block & (kind == GROUND)]))
    above = kind == UNSORTED          # this scan doesn't sort roofs from trees: everything above ground is 1

    # The grid follows the block's longest side, so roof squares line up with most walls.
    corners = data["block"]
    longest = max(range(4), key=lambda i: math.dist(corners[i], corners[i - 1]))
    (ax, ay), (bx, by) = corners[longest - 1], corners[longest]
    angle = math.atan2(by - ay, bx - ax)

    for building in data["buildings"]:
        with warnings.catch_warnings():   # empty corners of the grid are expected; no need to warn
            warnings.simplefilter("ignore", RuntimeWarning)
            roof, heights = roof_grid(building, x[above], y[above], z[above], ground, angle)
        if heights.size and heights.max() > 0:
            building["roof"] = roof
            building["height"] = int(np.percentile(heights, 99))
            building["estimated"] = False
            building["source"] = "USGS lidar " + SCAN_DATE
    data["trees"] = find_trees(x[above], y[above], z[above], ground, data["block"], data["buildings"])
    data["lidar"] = {"date": SCAN_DATE, "ground_ft": round(ground, 1),
                     "credit": "Heights: USGS 3D Elevation Program lidar, flown " + SCAN_DATE + " (public domain)"}
    print(f"Lidar: ground {ground:.0f} ft above sea level; "
          + ", ".join(f"{b['name'] or b['id']} {b['height']} ft" for b in data["buildings"])
          + f"; {len(data['trees'])} trees")
