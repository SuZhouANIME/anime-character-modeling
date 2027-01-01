"""Sample world-space vertex motion while orbiting the active camera.

Run in a separate Blender background process. No scene is saved. Assumes
consistent evaluated vertex order. This is a diagnostic, not an approval rule.
"""
import argparse
import sys
import json
from pathlib import Path
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector


def points(obj, deps, *, allow_empty=False):
    ev = obj.evaluated_get(deps)
    data = ev.to_mesh()
    try:
        if data is None:
            raise ValueError("Could not obtain an evaluated mesh.")
        if not len(data.vertices):
            if not allow_empty:
                raise ValueError("An evaluated mesh has no vertices.")
            return np.empty((0, 3), dtype=float)
        v = np.empty(3*len(data.vertices), dtype=np.float32)
        data.vertices.foreach_get("co", v)
        mat = np.asarray(ev.matrix_world, dtype=float)
        xyz = v.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3]
        if not np.isfinite(xyz).all():
            raise ValueError("Non-finite evaluated positions.")
        return xyz
    finally:
        ev.to_mesh_clear()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--objects", required=True, nargs="+")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--angles", type=float, nargs="+", default=[-55, -25, 25, 55])
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    scene = bpy.context.scene
    cam = scene.camera
    if not bpy.app.background or not bpy.data.filepath or not cam:
        p.error("Use a saved scene with an active camera in background mode.")
    if a.out.exists() or not a.out.parent.is_dir():
        p.error("Use a new file in an existing directory.")
    if not all(math.isfinite(t) for t in a.angles):
        p.error("Angles must be finite.")
    objs = [bpy.context.view_layer.objects.get(n) for n in a.objects]
    if any(o is None or o.type != "MESH" or not o.visible_get() for o in objs):
        p.error("Expected visible mesh objects in the current view layer.")
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    base = [points(o, deps) for o in objs]
    lo = np.min([v.min(axis=0) for v in base], axis=0)
    hi = np.max([v.max(axis=0) for v in base], axis=0)
    scale = float(np.linalg.norm(hi-lo))
    if scale <= 0:
        p.error("The combined bounding box is empty.")
    pivot = Vector((hi+lo)*0.5)
    original = cam.matrix_world.copy()
    initial = cam.matrix_basis.copy()
    rows = []
    try:
        for angle in [0.0, *a.angles, 0.0]:
            move = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(angle), 4, "Z")
            target = move @ Matrix.Translation(-pivot) @ original
            cam.matrix_world = target
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            actual = cam.evaluated_get(deps).matrix_world
            step = float((actual.translation-original.translation).length)
            miss = float((actual.translation-target.translation).length)
            rot_err = math.degrees(actual.to_quaternion().rotation_difference(target.to_quaternion()).angle)
            row = dict(yaw_deg=angle, camera_travel=step, target_miss=miss,
                       orientation_error_deg=min(rot_err, abs(360.0-rot_err)), meshes=[])
            for ob, before in zip(objs, base):
                now = points(ob, deps, allow_empty=True)
                entry = dict(initial_count=len(before), count=len(now))
                if before.shape == now.shape:
                    delta = np.linalg.norm(now-before, axis=1)
                    entry.update(max_distance=float(delta.max()), p95_distance=float(np.percentile(delta,95)),
                                 fraction_of_span=float(delta.max()/scale), vertex_index=int(delta.argmax()))
                else:
                    entry["status"] = "changed_vertex_count"
                row["meshes"].append(entry)
            rows.append(row)
    finally:
        cam.matrix_basis = initial
        bpy.context.view_layer.update()
    report = dict(frame=scene.frame_current, span=scale, samples=rows)
    with a.out.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
    print("Probe completed. Check camera travel and return samples before interpreting motion.")


if __name__ == "__main__":
    main()
