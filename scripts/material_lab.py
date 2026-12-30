"""Create a new self-contained EEVEE study. Never load an existing project."""
import argparse
from pathlib import Path
import sys
import bpy
from mathutils import Vector


def palette(name, painted):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()

    def node(kind, x, y, description):
        obj = tree.nodes.new("ShaderNode" + kind)
        obj.location = (x, y)
        obj.label = description
        return obj

    connect = tree.links.new
    diffuse = node("BsdfDiffuse", -1060, 230, "White probe")
    diffuse.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1)
    rgb = node("ShaderToRGB", -845, 230, "EEVEE lighting")
    value = node("RGBToBW", -640, 230, "Light value")
    connect(diffuse.outputs[0], rgb.inputs[0])
    connect(rgb.outputs[0], value.inputs[0])
    signal = value.outputs[0]
    if painted:
        tex = node("TexCoord", -1280, -100, "Surface coordinates")
        mapping = node("VectorMath", -1060, -100, "Stretch marks")
        mapping.operation = "MULTIPLY"
        mapping.inputs[1].default_value = (4.5, 3.0, 17.0)
        connect(tex.outputs["Generated"], mapping.inputs[0])
        noise = node("TexNoise", -845, -100, "Broad strokes")
        noise.inputs["Scale"].default_value = 1.7
        noise.inputs["Detail"].default_value = 1.0
        connect(mapping.outputs[0], noise.inputs["Vector"])
        offset = node("Math", -610, -100, "Neutral at 0.5")
        offset.operation = "SUBTRACT"
        offset.inputs[1].default_value = 0.5
        connect(noise.outputs["Fac"], offset.inputs[0])
        gain = node("Math", -410, -100, "Paint amount / 0 = off")
        gain.operation = "MULTIPLY"
        gain.inputs[1].default_value = 0.54
        connect(offset.outputs[0], gain.inputs[0])
        add = node("Math", -185, 230, "Painted threshold")
        add.operation = "ADD"
        connect(signal, add.inputs[0])
        connect(gain.outputs[0], add.inputs[1])
        signal = add.outputs[0]
    ramp = node("ValToRGB", 30, 230, "Linear RGB palette")
    stops = [(0.29, (0.145, 0.058, 0.110)), (0.32, (0.90, 0.43, 0.245))]
    if painted:
        stops = [(0.08, (0.079, 0.043, 0.093)), (0.21, (0.179, 0.074, 0.134)),
                 (0.25, (0.410, 0.129, 0.128)), (0.38, (0.570, 0.203, 0.147)),
                 (0.43, (0.850, 0.407, 0.216)), (0.75, (1.00, 0.726, 0.470))]
    ramp.color_ramp.interpolation = "EASE"
    elems = ramp.color_ramp.elements
    elems.remove(elems[1])
    for index, (position, color) in enumerate(stops):
        stop = elems.new(position) if index else elems[0]
        stop.position = position
        stop.color = (*color, 1.0)
    connect(signal, ramp.inputs["Fac"])
    emit = node("Emission", 360, 230, "Display once")
    out = node("OutputMaterial", 580, 230, "Surface")
    connect(ramp.outputs["Color"], emit.inputs["Color"])
    connect(emit.outputs[0], out.inputs["Surface"])
    return mat


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--render", action="store_true", help="Render left, right and back lighting.")
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if not bpy.app.background or bpy.data.filepath:
        p.error("Use a fresh background process without an input blend.")
    folder = args.out.resolve()
    if folder.exists():
        p.error("Choose a new output directory.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 960, 480
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_stamp = False
    scene.world = bpy.data.worlds.new("Dark studio")
    scene.world.color = (0.036, 0.041, 0.058)
    for x, name, paint in [(-1.12, "Two tone", False), (1.12, "Painterly", True)]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=80, ring_count=48, location=(x, 0, 0))
        obj = bpy.context.object
        obj.name = name
        for poly in obj.data.polygons:
            poly.use_smooth = True
        obj.data.materials.append(palette(name, paint))
    bpy.ops.object.camera_add(location=(0, -9, 0))
    cam = scene.camera = bpy.context.object
    cam.rotation_euler = Vector((0, 1, 0)).to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 4.85
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 4))
    lamp = bpy.context.object
    lamp.data.energy = 2.45
    angles = [("left", (-1, -1, 1)), ("right", (1, -1, 1)), ("back", (0.5, 1, 0.8))]
    for frame, (_, direction) in enumerate(angles, 1):
        lamp.rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()
        lamp.keyframe_insert(data_path="rotation_euler", frame=frame)
    scene.frame_end = 3
    scene.frame_set(1)
    scene.render.filepath = "//study_"
    folder.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"materials.blend"))
    if args.render:
        for i, (name, _) in enumerate(angles, 1):
            scene.frame_set(i)
            scene.render.filepath = str(folder/(name + ".png"))
            bpy.ops.render.render(write_still=True)
    print("Material study complete.")


if __name__ == "__main__":
    main()
