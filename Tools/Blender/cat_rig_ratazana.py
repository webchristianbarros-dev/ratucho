"""RATAZANA — gato "articulado" para andar/correr: corta a pose em pé (SM_Cat_Stand, já com textura) em
corpo, rabo e 4 patas, cada parte com o pivô no quadril (patas) ou na base do rabo, para o jogo balançar.
Saída: SourceArt/Export/FBX/Ratazana/Cat/SM_CatRig_<Parte>.fbx + CatRig_pivots.json (offsets em cm, eixos UE).
Uso (com Gato_Poses.blend aberto): exec(...); build_cat_rig()"""
import bpy, bmesh, os, json, math
from mathutils import Vector, Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho"
FBX = os.path.join(ROOT, "SourceArt", "Export", "FBX", "Ratazana", "Cat")
CAT_K = 4.4 / 0.395       # mesma escala das poses (cat_ratazana.py)
HIP = 0.40                # altura do pivô das patas (fração da altura)
LEG_TOP = 0.36            # abaixo disso (e no "quadrado" da pata) é pata


def _ctx():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    return dict(window=win, area=area, region=next(r for r in area.regions if r.type == "WINDOW"), screen=win.screen)


def _part_of(c, b):
    """Classifica o centro de uma face: 'TAIL', 'LegFL'... ou 'Body'."""
    x0, x1, y0, y1, z0, H = b
    yc = (y0 + y1) / 2
    zf = (c.z - z0) / H
    # rabo: atrás das patas traseiras, deitado no chão/baixo
    if c.x < -0.515 or (c.x < -0.49 and 0.24 < zf < 0.55 and abs(c.y - yc) < 0.045):
        return "Tail"
    if zf < LEG_TOP and abs(c.y - yc) > 0.022:
        side = "L" if c.y > yc else "R"   # +Y do Blender = esquerda do gato (frente em +X)
        if -0.51 < c.x < -0.41:
            return "LegB" + side
        if -0.37 < c.x < -0.26:
            return "LegF" + side
    return "Body"


def build_cat_rig():
    src = bpy.data.objects["SM_Cat_Stand"]
    me = src.data
    vs = [v.co for v in me.vertices]
    mn = Vector([min(v[i] for v in vs) for i in range(3)]); mx = Vector([max(v[i] for v in vs) for i in range(3)])
    H = mx.z - mn.z
    b = (mn.x, mx.x, mn.y, mx.y, mn.z, H)
    base = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))   # a mesma origem do SM_Cat_Stand exportado
    groups = {}
    for p in me.polygons:
        groups.setdefault(_part_of(p.center, b), []).append(p.index)
    os.makedirs(FBX, exist_ok=True)
    pivots = {}
    for part, faces in groups.items():
        old = bpy.data.objects.get("SM_CatRig_" + part)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
        keep = set(faces)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")   # sem vértices soltos (estragam o pivô)
        m = bpy.data.meshes.new("SM_CatRig_" + part); bm.to_mesh(m); bm.free()
        for mt in me.materials:
            m.materials.append(mt)
        ob = bpy.data.objects.new("SM_CatRig_" + part, m); bpy.context.scene.collection.objects.link(ob)
        pv = [v.co for v in m.vertices]
        pmn = Vector([min(v[i] for v in pv) for i in range(3)]); pmx = Vector([max(v[i] for v in pv) for i in range(3)])
        if part.startswith("Leg"):
            pivot = Vector(((pmn.x + pmx.x) / 2, (pmn.y + pmx.y) / 2, mn.z + H * HIP))
        elif part == "Tail":
            pivot = Vector((pmx.x, (pmn.y + pmx.y) / 2, (pmn.z + pmx.z) / 2))   # base do rabo (ponta mais à frente)
        else:
            pivot = base
        m.transform(Matrix.Scale(CAT_K, 4) @ Matrix.Translation(-pivot))
        off = (pivot - base) * CAT_K * 100.0   # cm
        pivots[part] = [round(off.x, 2), round(-off.y, 2), round(off.z, 2)]   # Blender +Y -> UE -Y
        out = os.path.join(FBX, ob.name + ".fbx")
        with bpy.context.temp_override(**_ctx()):
            for o in bpy.context.view_layer.objects:
                o.select_set(False)
            ob.select_set(True); bpy.context.view_layer.objects.active = ob
            bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                                     apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE", axis_forward="-Z", axis_up="Y",
                                     path_mode="AUTO", embed_textures=False)
        m.transform(Matrix.Translation(pivot) @ Matrix.Scale(1.0 / CAT_K, 4))
        ob.hide_set(True)
    with open(os.path.join(FBX, "CatRig_pivots.json"), "w") as f:
        json.dump(pivots, f, indent=1)
    bpy.ops.wm.save_mainfile()
    return {k: (len(v), pivots[k]) for k, v in groups.items()}


def preview_parts(path):
    """Render de cima e de lado com cada parte numa cor (para conferir o corte)."""
    sc = bpy.context.scene
    cols = {"Body": (0.8, 0.8, 0.8, 1), "Tail": (1, 0.2, 0.2, 1), "LegFL": (0.2, 1, 0.2, 1), "LegFR": (0.1, 0.5, 0.1, 1),
            "LegBL": (0.2, 0.4, 1, 1), "LegBR": (0.1, 0.2, 0.6, 1)}
    for o in sc.objects:
        if o.type == "MESH":
            o.hide_render = not o.name.startswith("SM_CatRig_")
            if o.name.startswith("SM_CatRig_"):
                o.hide_set(False)
                mat = bpy.data.materials.new("Prev_" + o.name); mat.use_nodes = True
                next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs[0].default_value = cols[o.name[10:]]
                o.data.materials.clear(); o.data.materials.append(mat)
    return path
