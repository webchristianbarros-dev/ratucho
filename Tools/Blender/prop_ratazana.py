"""RATAZANA — prepara objetos únicos (uma peça por GLB: gorgonzola, armas) para a Unreal.

prep_single(glb, name, size_m, tris, axis="x"): importa, reduz, escala (maior medida no eixo 'axis' = size_m),
origem no centro da base, exporta FBX em SourceArt/Export/FBX/Ratazana e texturas 2K em SourceArt/Textures/Ratazana.
"""
import bpy, os
from mathutils import Vector, Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
IMP = os.path.join(ROOT, "Import", "Ratazana")
FBX = os.path.join(ROOT, "Export", "FBX", "Ratazana")
TEX = os.path.join(ROOT, "Textures", "Ratazana")


def _apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = new
    if old.users == 0:
        bpy.data.meshes.remove(old)


def _ctx():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    return dict(window=win, area=area, region=next(r for r in area.regions if r.type == "WINDOW"), screen=win.screen)


def prep_single(glb, name, size_m, tris=12000, axis="x", tex_max=2048):
    bpy.ops.wm.read_homefile(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.import_scene.gltf(filepath=glb)
    ob = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    ob.data.transform(ob.matrix_world)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    for o in list(bpy.context.scene.objects):
        if o is not ob:
            bpy.data.objects.remove(o, do_unlink=True)
    vs = ob.data.vertices
    mn = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
    mx = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
    dims = mx - mn
    k = size_m / {"x": dims.x, "y": dims.y, "z": dims.z}[axis]
    base = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    ob.data.transform(Matrix.Scale(k, 4) @ Matrix.Translation(-base))
    n0 = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if n0 > tris:
        d = ob.modifiers.new("Dec", "DECIMATE"); d.ratio = tris / n0; d.use_collapse_triangulate = True
        _apply_modifiers(ob)
    ob.name = ob.data.name = "SM_" + name
    os.makedirs(TEX, exist_ok=True)
    mat = ob.data.materials[0]
    texs = {}
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            nm = n.image.name.lower()
            suf = "N" if "normal" in nm else ("RM" if "_rm" in nm or "rough" in nm or "metal" in nm else "D")
            cp = n.image.copy(); cp.name = "T_%s_%s" % (name, suf)
            if max(cp.size) > tex_max:
                cp.scale(tex_max, tex_max)
            p = os.path.join(TEX, "T_%s_%s.png" % (name, suf))
            cp.filepath_raw = p; cp.file_format = "PNG"; cp.save()
            n.image = cp; texs[suf] = p
    mat.name = "M_" + name
    os.makedirs(FBX, exist_ok=True)
    out = os.path.join(FBX, "SM_%s.fbx" % name)
    with bpy.context.temp_override(**_ctx()):
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE", axis_forward="-Z", axis_up="Y",
                                 path_mode="AUTO", embed_textures=False)
    d = ob.dimensions
    return {"name": name, "tris": sum(len(p.vertices) - 2 for p in ob.data.polygons), "dims_m": [round(d.x, 3), round(d.y, 3), round(d.z, 3)], "tex": list(texs)}
