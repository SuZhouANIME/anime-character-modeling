"""Render an orthographic clay contact sheet from explicit meshes, in background only.

Blender + bundled NumPy. No add-ons, network requests or saves of the input file.
The snapshots use evaluated viewport geometry at the current saved frame.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

# Image order: top to bottom, left to right. Camera azimuth runs from -Y toward +X.
VIEWS = [(-45, 0), (0, 0), (45, 0),
         (-90, 0), (0, 20), (90, 0),
         (-65, 0), (0, -20), (65, 0)]


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--objects", nargs="+", required=True, help="Exact mesh names in the active view layer")
    p.add_argument("--out", type=Path, required=True, help="New directory only")
    frame = p.add_mutually_exclusive_group()
    frame.add_argument("--match", type=Path, help="Reuse the framing in an earlier report.json")
    frame.add_argument("--padding", type=float, default=1.0,
                       help="Multiply the automatic framing width and height by this factor (default: 1)")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a saved .blend in a separate background process.")
    if args.out.exists():
        p.error("Output already exists. Pick a new directory.")
    if len(set(args.objects)) != len(args.objects):
        p.error("Duplicate mesh name.")
    if not math.isfinite(args.padding) or args.padding < 1:
        p.error("--padding must be a finite number greater than or equal to 1.")
    return args


def counts(mesh):
    """Count edges by incident face count on the editable base mesh."""
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        result = dict(vertices=len(bm.verts), faces=len(bm.faces), loose_edges=0,
                      boundary_edges=0, edges_over_two_faces=0, winding_conflicts=0)
        for edge in bm.edges:
            if edge.is_wire:
                result["loose_edges"] += 1
            elif edge.is_boundary:
                result["boundary_edges"] += 1
            elif not edge.is_manifold:
                result["edges_over_two_faces"] += 1
            elif not edge.is_contiguous:
                result["winding_conflicts"] += 1
        return result
    finally:
        bm.free()


def link(scene, data, name):
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    return ob


def snapshot(scene, names):
    deps = bpy.context.evaluated_depsgraph_get()
    stats, coords = [], []
    clay = bpy.data.materials.new("Clay")
    if clay.node_tree is None:
        clay.use_nodes = True
    shader = next(n for n in clay.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (0.57, 0.57, 0.57, 1)
    shader.inputs["Roughness"].default_value = 0.92
    for name in names:
        src = bpy.context.view_layer.objects.get(name)
        if src is None or src.type != "MESH" or not src.visible_get():
            raise ValueError("Expected a visible mesh in the active view layer: " + name)
        ev = src.evaluated_get(deps)
        mesh = bpy.data.meshes.new_from_object(ev, depsgraph=deps)
        if not mesh.polygons:
            raise ValueError("Mesh has no evaluated faces: " + name)
        stats.append(dict(base=counts(src.data), evaluated_faces=len(mesh.polygons)))
        mesh.transform(ev.matrix_world)
        mesh.materials.clear()
        mesh.materials.append(clay)
        mesh.polygons.foreach_set("material_index", np.zeros(len(mesh.polygons), dtype=np.int32))
        xyz = np.empty(3 * len(mesh.vertices), dtype=np.float32)
        mesh.vertices.foreach_get("co", xyz)
        coords.append(xyz.reshape(-1, 3))
        link(scene, mesh, "Snapshot")
    points = np.concatenate(coords, axis=0)
    if not np.isfinite(points).all():
        raise ValueError("Non-finite coordinates.")
    return stats, points


def framing(points, previous, padding=1.0):
    if previous:
        obj = json.loads(previous.read_text(encoding="utf-8"))
        if obj.get("format") != "head-review-1":
            raise ValueError("Expected a report from this tool.")
        center, size = np.array(obj["center"], dtype=float), float(obj["ortho_scale"])
    else:
        center = (points.min(axis=0) + points.max(axis=0)) * 0.5
        size = float(np.linalg.norm(points - center, axis=1).max()) * 2.22 * padding
    if center.shape != (3,) or not np.isfinite(center).all() or not math.isfinite(size) or size <= 0:
        raise ValueError("Invalid framing. Check the input mesh or report.")
    return center, size


def studio(scene, side):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.cycles.max_bounces = 1
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x = scene.render.resolution_y = side
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.world = bpy.data.worlds.new("Studio")
    if scene.world.node_tree is None:
        scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.054, 0.054, 0.054, 1)
    for pos, power in [((-0.55, -1, 1.2), 2.25), ((1, -0.4, 0.5), 0.94), ((0, 1, 0.6), 1.12)]:
        light = link(scene, bpy.data.lights.new("Light", "SUN"), "Light")
        light.data.energy = power
        light.data.angle = 0.25
        light.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = link(scene, bpy.data.cameras.new("Review"), "Review")
    scene.camera.data.type = "ORTHO"
    return scene.camera


def main():
    args = arguments()
    frame = bpy.context.scene.frame_current
    scene = bpy.data.scenes.new("Head review")
    stats, points = snapshot(scene, args.objects)
    center, size = framing(points, args.match, args.padding)
    # Normalize only the temporary snapshots. The same baseline frame can be reused.
    for ob in scene.objects:
        ob.location = Vector(-center / size)
        ob.scale = (1.0 / size,) * 3
    points = (points - center) / size
    side = 384
    cam = studio(scene, side)
    cam.data.ortho_scale = 1.0
    sheet = np.zeros((3 * side, 3 * side, 4), dtype=np.float32)
    tiles = []
    args.out.mkdir(parents=True, exist_ok=False)
    for i, (yaw, pitch) in enumerate(VIEWS):
        a, b = math.radians(yaw), math.radians(pitch)
        axis = Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b)))
        cam.location = axis * 4
        rot = (-axis).to_track_quat("-Z", "Y")
        cam.rotation_euler = rot.to_euler()
        local = points @ np.array(rot.to_matrix(), dtype=np.float32)
        cropped = bool(np.abs(local[:, :2]).max() >= 0.5 or
                       local[:, 2].max() >= 4 - cam.data.clip_start or
                       local[:, 2].min() <= 4 - cam.data.clip_end)
        name = f"{i+1:02d}.png"
        path = (args.out / name).resolve()
        scene.render.filepath = str(path)
        bpy.ops.render.render(scene=scene.name, write_still=True)
        image = bpy.data.images.load(str(path), check_existing=False)
        rgba = np.empty(side * side * 4, dtype=np.float32)
        image.pixels.foreach_get(rgba)
        bpy.data.images.remove(image)
        y, x = (2 - i // 3) * side, (i % 3) * side
        sheet[y:y+side, x:x+side] = rgba.reshape(side, side, 4)
        tiles.append(dict(file=name, yaw=yaw, pitch=pitch, check_crop=cropped))
    # Tiles are display-encoded PNGs. Save their bytes without a second view transform.
    output = bpy.data.images.new("Sheet", width=3*side, height=3*side, float_buffer=False)
    output.pixels.foreach_set(sheet.ravel())
    output.filepath_raw = str((args.out / "sheet.png").resolve())
    output.file_format = "PNG"
    output.save()
    report = dict(format="head-review-1", blender=bpy.app.version_string, frame=frame,
                  center=center.tolist(), ortho_scale=size, meshes_in_argument_order=stats, views=tiles)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Head review complete. Inspect sheet.png and check_crop flags in report.json.")


if __name__ == "__main__":
    main()
