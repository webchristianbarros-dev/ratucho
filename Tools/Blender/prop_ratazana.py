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


def split_sheet_x(glb, names, sizes_m, tris=3000, tex_max=1024, yaws_deg=None):
    """Folha com peças lado a lado no eixo X (ex.: projéteis): separa por faixas vazias, exporta cada uma.
    names/sizes_m: da esquerda para a direita; size = maior medida da peça."""
    import bmesh
    bpy.ops.wm.read_homefile(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.import_scene.gltf(filepath=glb)
    src = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    src.data.transform(src.matrix_world); src.parent = None; src.matrix_world = Matrix.Identity(4)
    for o in list(bpy.context.scene.objects):
        if o is not src:
            bpy.data.objects.remove(o, do_unlink=True)
    xs = sorted(v.co.x for v in src.data.vertices)
    lo, hi = xs[0], xs[-1]
    bins = 600; h = [0] * bins
    for x in xs:
        h[min(bins - 1, int((x - lo) / (hi - lo) * (bins - 1)))] += 1
    cuts, run, start = [], 0, 0
    for i, c in enumerate(h):
        if c == 0:
            start = i if run == 0 else start; run += 1
        else:
            if run >= 3 and start > 0:
                cuts.append(lo + (start + run / 2) / (bins - 1) * (hi - lo))
            run = 0
    edges = [lo - 1] + cuts + [hi + 1]
    mat = src.data.materials[0]
    # texturas compartilhadas da folha (uma vez)
    os.makedirs(TEX, exist_ok=True)
    sheet = os.path.splitext(os.path.basename(glb))[0]
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            nm = n.image.name.lower()
            suf = "N" if "normal" in nm else ("RM" if "_rm" in nm or "rough" in nm or "metal" in nm else "D")
            cp = n.image.copy(); cp.name = "T_%s_%s" % (sheet, suf)
            if max(cp.size) > tex_max:
                cp.scale(tex_max, tex_max)
            cp.filepath_raw = os.path.join(TEX, "T_%s_%s.png" % (sheet, suf)); cp.file_format = "PNG"; cp.save()
            n.image = cp
    res = []
    for i, (name, size) in enumerate(zip(names, sizes_m)):
        if i + 1 >= len(edges):
            break
        bm = bmesh.new(); bm.from_mesh(src.data)
        kill = [f for f in bm.faces if not (edges[i] <= f.calc_center_median().x <= edges[i + 1])]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        me = bpy.data.meshes.new("SM_" + name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
        ob = bpy.data.objects.new("SM_" + name, me); bpy.context.scene.collection.objects.link(ob)
        vs = me.vertices
        mn = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
        mx = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
        me.transform(Matrix.Translation(-(mn + mx) / 2))   # projétil: origem no centro
        if yaws_deg:
            import math
            me.transform(Matrix.Rotation(math.radians(-yaws_deg[i]), 4, 'Z'))   # ponta para +X (direção do voo)
        vs = me.vertices
        ext = Vector((max(v.co.x for v in vs) - min(v.co.x for v in vs), max(v.co.y for v in vs) - min(v.co.y for v in vs), max(v.co.z for v in vs) - min(v.co.z for v in vs)))
        k = size / max(ext)
        me.transform(Matrix.Scale(k, 4))
        n0 = len(me.polygons)
        if n0 > tris:
            d = ob.modifiers.new("Dec", "DECIMATE"); d.ratio = tris / n0; d.use_collapse_triangulate = True
            _apply_modifiers(ob)
        out = os.path.join(FBX, "SM_%s.fbx" % name)
        with bpy.context.temp_override(**_ctx()):
            for o in bpy.context.view_layer.objects:
                o.select_set(False)
            ob.select_set(True); bpy.context.view_layer.objects.active = ob
            bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                                     apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE", axis_forward="-Z", axis_up="Y",
                                     path_mode="AUTO", embed_textures=False)
        d = ob.dimensions
        res.append((name, len(ob.data.polygons), [round(d.x, 3), round(d.y, 3), round(d.z, 3)]))
    return {"cuts": [round(c, 3) for c in cuts], "pieces": res, "sheet_tex": "T_%s_*" % sheet}


def render_icons(items, res=256):
    """Ícones das armas (vista lateral, fundo transparente) para os cartões do HUD."""
    out_dir = os.path.join(ROOT, "Textures", "UI")
    os.makedirs(out_dir, exist_ok=True)
    out = []
    for glb, name in items:
        bpy.ops.wm.read_homefile(use_empty=True)
        sc = bpy.context.scene
        for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                sc.render.engine = e; break
            except TypeError:
                pass
        sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"; sc.view_settings.view_transform = "Standard"
        sc.render.resolution_x = sc.render.resolution_y = res
        w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.7, 0.7, 0.72, 1); bg.inputs[1].default_value = 1.0
        bpy.ops.import_scene.gltf(filepath=glb)
        objs = [o for o in sc.objects if o.type == "MESH"]
        mn = Vector((9, 9, 9)); mx = Vector((-9, -9, -9))
        for o in objs:
            for c in o.bound_box:
                p = o.matrix_world @ Vector(c); mn = Vector(map(min, mn, p)); mx = Vector(map(max, mx, p))
        c = (mn + mx) / 2
        cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam
        cd.type = "ORTHO"; cd.ortho_scale = max(mx.x - mn.x, mx.z - mn.z) * 1.08
        cam.location = c + Vector((0, -5, 0)); cam.rotation_euler = (1.5708, 0, 0)
        ld = bpy.data.lights.new("S", "SUN"); ld.energy = 2.4; lo = bpy.data.objects.new("S", ld); sc.collection.objects.link(lo); lo.rotation_euler = (1.0, 0.2, -0.4)
        p = os.path.join(out_dir, "T_Icon_%s.png" % name)
        sc.render.filepath = p; bpy.ops.render.render(write_still=True); out.append(p)
    return out
