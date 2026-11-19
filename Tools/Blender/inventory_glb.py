"""Inventário de GLBs: importa cada arquivo, mede e renderiza miniaturas (frente e 3/4) para identificar o conteúdo.

Uso (Blender via MCP): exec(open(<este arquivo>).read()); inventory(["<caminho>.glb", ...], out_dir)
"""
import os
import json
import bpy
from mathutils import Vector


def _engine(sc):
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e
            return
        except TypeError:
            pass


def _bounds(objs):
    mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
    return mn, mx


def _render(path, cam_dir, center, size, res):
    sc = bpy.context.scene
    cam = sc.camera
    d = Vector(cam_dir).normalized()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = size * 1.15
    cam.location = center + d * (size * 3.0 + 1.0)
    cam.rotation_euler = (-d).to_track_quat("-Z", "Z").to_euler()
    cam.data.clip_end = size * 10 + 100
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def inventory(paths, out_dir, res=420):
    os.makedirs(out_dir, exist_ok=True)
    report = []
    for p in paths:
        bpy.ops.wm.read_homefile(use_empty=True)
        sc = bpy.context.scene
        _engine(sc)
        sc.render.resolution_x = sc.render.resolution_y = res
        sc.render.film_transparent = False
        sc.view_settings.view_transform = "Standard"
        w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs[0].default_value = (0.32, 0.33, 0.36, 1); bg.inputs[1].default_value = 1.2
        bpy.ops.import_scene.gltf(filepath=p)
        objs = [o for o in sc.objects if o.type == "MESH"]
        mn, mx = _bounds(objs)
        center = (mn + mx) / 2
        dims = mx - mn
        size = max(dims)
        cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam
        ld = bpy.data.lights.new("Sun", "SUN"); ld.energy = 3.0
        lo = bpy.data.objects.new("Sun", ld); sc.collection.objects.link(lo); lo.rotation_euler = (0.8, 0.2, -0.6)
        base = os.path.splitext(os.path.basename(p))[0][:8]
        _render(os.path.join(out_dir, base + "_front.png"), (0, -1, 0.05), center, size, res)
        _render(os.path.join(out_dir, base + "_34.png"), (0.7, -0.7, 0.45), center, size, res)
        _render(os.path.join(out_dir, base + "_top.png"), (0, -0.05, 1), center, size, res)
        report.append({"file": base, "dims": [round(v, 3) for v in dims], "center": [round(v, 3) for v in center]})
    with open(os.path.join(out_dir, "inventory_%s.json" % report[0]["file"]), "w") as f:
        json.dump(report, f, indent=1)
    return report
