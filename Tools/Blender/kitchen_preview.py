"""Prévia rápida de cada .glb de SourceArt/Tripo/Kitchen (render 3/4, 512 px) -> SourceArt/Concept/Kitchen_previews."""
import bpy, os, math, sys
from mathutils import Vector

SRC = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Tripo\Kitchen"
OUT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Concept\Kitchen_previews"
os.makedirs(OUT, exist_ok=True)
only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for f in sorted(os.listdir(SRC)):
    if not f.lower().endswith(".glb") or (only and f not in only):
        continue
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, f))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    C = (mn + mx) / 2; size = max(mx - mn)
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.resolution_x = sc.render.resolution_y = 512; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.7, 0.7, 0.72, 1)
    L = bpy.data.objects.new("K", bpy.data.lights.new("K", "SUN")); L.data.energy = 3; sc.collection.objects.link(L); L.rotation_euler = (0.9, 0.2, -0.5)
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = size * 1.5
    cam.location = C + Vector((1.0, -1.6, 0.8)).normalized() * size * 3
    cam.rotation_euler = (C - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, os.path.splitext(f)[0].replace(" ", "_") + ".png")
    bpy.ops.render.render(write_still=True)
    tris = sum(len(o.data.polygons) for o in meshes)
    print("[PREV] %s | dims %.3f x %.3f x %.3f | faces %d | objs %d" % (f, *(mx - mn), tris, len(meshes)))
