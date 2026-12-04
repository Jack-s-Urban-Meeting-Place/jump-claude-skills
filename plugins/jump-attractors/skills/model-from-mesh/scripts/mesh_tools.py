"""
mesh_tools.py
-----------------------------------------------------------------------------
Small shared tools for triangle meshes, used by make_low_poly.py,
fit_primitives.py and compare_to_scan.py:

  read_mesh / write_mesh   binary PLY meshes (what COLMAP and Blender write)
  read_stl                 binary STL (what Blender writes for CAD)
  keep_used                drop corners no triangle uses
  nearest_distance         distance from each query point to the nearest cloud point
  sample_surface           points scattered evenly over a mesh's surface
  triangle_normals         each triangle's facing direction and area

Needs:  python -m pip install numpy opencv-python
-----------------------------------------------------------------------------
"""

import struct
import sys

import cv2
import numpy as np

TYPES = {"float": "f4", "float32": "f4", "double": "f8", "float64": "f8", "uchar": "u1", "uint8": "u1",
         "char": "i1", "int8": "i1", "short": "i2", "ushort": "u2", "int": "i4", "int32": "i4",
         "uint": "u4", "uint32": "u4"}


def read_mesh(path):
    """Returns (xyz, rgb, triangles) from a binary PLY mesh. rgb is grey if the file has no colours."""
    with open(path, "rb") as f:
        fields, vertices, faces, part, list_types = [], 0, 0, None, None
        while True:
            words = f.readline().strip().decode("ascii").split()
            if words[:2] == ["element", "vertex"]:
                vertices, part = int(words[2]), "vertex"
            elif words[:2] == ["element", "face"]:
                faces, part = int(words[2]), "face"
            elif words[:2] == ["property", "list"]:
                list_types = (TYPES[words[2]], TYPES[words[3]])
            elif words[:1] == ["property"] and part == "vertex":
                fields.append((words[2], "<" + TYPES[words[1]]))
            elif words == ["end_header"]:
                break
        v = np.frombuffer(f.read(vertices * np.dtype(fields).itemsize), np.dtype(fields), vertices)
        face_type = np.dtype([("n", "<" + list_types[0]), ("i", "<" + list_types[1], 3)])
        tri = np.frombuffer(f.read(faces * face_type.itemsize), face_type, faces)
    if not (tri["n"] == 3).all():
        sys.exit(f"{path} has faces that aren't triangles.")
    xyz = np.stack([v["x"], v["y"], v["z"]], 1).astype(np.float64)
    names = v.dtype.names
    if "red" in names:
        rgb = np.stack([v["red"], v["green"], v["blue"]], 1).astype(np.uint8)
    else:
        rgb = np.full((len(xyz), 3), 160, np.uint8)
    return xyz, rgb, tri["i"].astype(np.int64)


def write_mesh(path, xyz, rgb, triangles):
    header = (f"ply\nformat binary_little_endian 1.0\nelement vertex {len(xyz)}\n"
              "property float x\nproperty float y\nproperty float z\n"
              "property uchar red\nproperty uchar green\nproperty uchar blue\n"
              f"element face {len(triangles)}\nproperty list uchar int vertex_indices\nend_header\n")
    v = np.empty(len(xyz), [("p", "<f4", 3), ("c", "u1", 3)])
    v["p"], v["c"] = xyz, rgb
    t = np.empty(len(triangles), [("n", "u1"), ("i", "<i4", 3)])
    t["n"], t["i"] = 3, triangles
    with open(path, "wb") as f:
        f.write(header.encode("ascii"))
        f.write(v.tobytes())
        f.write(t.tobytes())


def read_stl(path):
    """Triangles of a binary STL as (xyz, triangles), corners shared."""
    with open(path, "rb") as f:
        f.read(80)
        count = struct.unpack("<I", f.read(4))[0]
        record = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
        data = np.frombuffer(f.read(count * record.itemsize), dtype=record)
    corners = data["v"].reshape(-1, 3).astype(np.float64)
    _, first, index = np.unique(np.round(corners / 1e-5).astype(np.int64), axis=0,
                                return_index=True, return_inverse=True)
    return corners[first], index.reshape(-1, 3)


def keep_used(xyz, rgb, triangles):
    """Drops corners no triangle uses, renumbering the triangles."""
    used = np.unique(triangles)
    new_number = -np.ones(len(xyz), np.int64)
    new_number[used] = np.arange(len(used))
    return xyz[used], rgb[used], new_number[triangles]


def nearest_distance(cloud, query):
    """For each query point, the distance to the nearest point of cloud (OpenCV's fast search)."""
    index = cv2.flann_Index(np.ascontiguousarray(cloud, np.float32), dict(algorithm=1, trees=4))
    _, squared = index.knnSearch(np.ascontiguousarray(query, np.float32), 1, params=dict(checks=64))
    return np.sqrt(squared[:, 0])


def triangle_normals(xyz, triangles):
    """(unit facing direction, area, middle point) of every triangle."""
    a, b, c = xyz[triangles[:, 0]], xyz[triangles[:, 1]], xyz[triangles[:, 2]]
    cross = np.cross(b - a, c - a)
    length = np.linalg.norm(cross, axis=1)
    normals = cross / np.maximum(length, 1e-12)[:, None]
    return normals, 0.5 * length, (a + b + c) / 3


def sample_surface(xyz, triangles, spacing, seed=1):
    """Points scattered evenly over the surface, about one per spacing x spacing square.
    Returns (points, which triangle each came from)."""
    a, b, c = xyz[triangles[:, 0]], xyz[triangles[:, 1]], xyz[triangles[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    count = max(1000, int(area.sum() / spacing ** 2))
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(triangles), count, p=area / area.sum())
    r1, r2 = rng.random(count), rng.random(count)
    s = np.sqrt(r1)
    points = a[pick] * (1 - s)[:, None] + b[pick] * (s * (1 - r2))[:, None] + c[pick] * (s * r2)[:, None]
    return points, pick
