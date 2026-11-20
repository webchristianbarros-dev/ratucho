"""RATAZANA — roupas para os ratos novos (rat_model.py), feitas do próprio corpo do rato.

Cada roupa é um pedaço da pele do rato (tronco + braços nas de cima; quadril + pernas nas de baixo), levantado
alguns milímetros e com espessura: veste certinho, não atravessa o corpo e deforma com os mesmos pesos.
A imagem da roupa (frente/costas, das renders da folha de roupas) é projetada nela; onde a roupa não tem pano
(colete aberto, short curto) a malha é cortada.

Uso: exec(open(r".../garment_new.py").read()); build_garments("Pedrinho")  -> FBX/RatNew/Garments/SK_GarmentNew_<Item>_<Rato>.fbx
"""
import bpy, bmesh, os, math
import numpy as np
from mathutils import Vector

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
NEW_DIR = os.path.join(ROOT, "Blender", "Characters", "RatNew")
WORK = os.path.join(ROOT, "Textures", "Ratazana", "Clothes", "_work")
TEX = os.path.join(ROOT, "Textures", "Characters", "RatNew", "Garments")
FBX = os.path.join(ROOT, "Export", "FBX", "Characters", "RatNew", "Garments")
RATS = ("Pedrinho", "Nina", "Juno")
TOPS = ["HoodieBlack", "HoodiePink", "DenimVest", "PlaidShirt", "LabCoat", "SafetyVest", "SkullTee"]
BOTTOMS = ["JeanShorts", "CamoShorts", "CargoPants", "PlaidSkirt", "SportShorts", "StripedPants", "Sweatpants", "Jeans"]
SLEEVES = {"HoodieBlack": "long", "HoodiePink": "long", "DenimVest": "none", "PlaidShirt": "long", "LabCoat": "long",
           "SafetyVest": "none", "SkullTee": "short"}
LONG = {"CargoPants", "StripedPants", "Sweatpants", "Jeans"}
SKIRT = {"PlaidSkirt"}


def _ctx():
    wins = bpy.context.window_manager.windows
    area = next((a for a in wins[0].screen.areas if a.type == "VIEW_3D"), None) if wins else None
    if not area:                       # Blender sem janela (-b)
        return {}
    return dict(window=wins[0], area=area, region=next(r for r in area.regions if r.type == "WINDOW"), screen=wins[0].screen)


# ratos finais (Tools/Blender/rat_tripo.py): pastas, prefixo e alturas das juntas (as faixas das roupas seguem o corpo)
PREFIX = "GarmentNew"
BODY_PREFIX = "SK_RatNew_"
Z = {}


def use_hq():
    global NEW_DIR, TEX, FBX, PREFIX, BODY_PREFIX
    NEW_DIR = os.path.join(ROOT, "Blender", "Characters", "RatHQ")
    TEX = os.path.join(ROOT, "Textures", "Characters", "RatHQ", "Garments")
    FBX = os.path.join(ROOT, "Export", "FBX", "Characters", "RatHQ", "Garments")
    PREFIX = "GarmentHQ"; BODY_PREFIX = ""
    rt = {}
    exec(open(os.path.join(os.path.dirname(ROOT), "Tools", "Blender", "rat_tripo.py"), encoding="utf-8").read().split("if __name__")[0], rt)
    for r, j in rt["J"].items():
        Z[r] = dict(hip=j["hip"][2], knee=j["knee"][2], ankle=j["ankle"][2], wrist=j["wrist"][2], neck=j["neck"][1])


def _z(rat):
    """Faixas de altura (rato antigo como padrão)."""
    if rat in Z:
        z = Z[rat]
        return dict(top=(z["hip"] - 0.005, z["neck"] - 0.012), hand=z["wrist"] + 0.01,
                    long=z["ankle"] - 0.005, short=z["knee"] - 0.01, bottom_top=z["hip"] + 0.065, skirt=z["hip"] + 0.03)
    return dict(top=(0.17, 0.41), hand=0.19, long=0.035, short=0.075, bottom_top=0.235, skirt=0.2)


def _load(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)


def garment_image(item):
    """Imagem 2:1 [frente | costas espelhada] da roupa inteira (com mangas), sem cortes."""
    os.makedirs(TEX, exist_ok=True)
    F = _load(os.path.join(WORK, item + "_F.png")); B = _load(os.path.join(WORK, item + "_B.png"))
    # costas de outra cor que a frente (a geração errou, ex.: moletom rosa com costas cinza): usa a frente
    # bem desfocada (mesma cor, sem a estampa)
    def med(a):
        o = a[a[..., 3] > 0.6][:, :3]
        return np.median(o, axis=0) if len(o) else np.zeros(3)
    if np.linalg.norm(med(F) - med(B)) > 0.15:
        Bl = F.copy()
        for _ in range(3):
            for ax in (0, 1):
                Bl[..., :3] = sum(np.roll(Bl[..., :3], s, axis=ax) for s in range(-12, 13)) / 25.0
        B = Bl[:, ::-1].copy()
    h = max(F.shape[0], B.shape[0]); w = max(F.shape[1], B.shape[1])

    def fit(a):
        out = np.zeros((h, w, 4), dtype=np.float32)
        out[:a.shape[0], :a.shape[1]] = a
        return out
    tex = np.concatenate([fit(F), fit(B)], axis=1)
    # sangra a cor para fora da silhueta (sem borda clara no filtro)
    rgb = tex[..., :3]; al = tex[..., 3:4]
    mean = (rgb * al).sum(axis=(0, 1)) / max(float(al.sum()), 1e-3)
    tex[..., :3] = np.where(al > 0.05, rgb / np.maximum(al, 1e-3), mean)
    tex[..., 3] = 1.0   # opaca: o PNG zerava a cor onde a transparência era total (laterais pretas)
    name = "T_%s_%s_D" % (PREFIX, item)
    im = bpy.data.images.get(name) or bpy.data.images.new(name, tex.shape[1], tex.shape[0], alpha=True)
    im.scale(tex.shape[1], tex.shape[0])
    im.pixels.foreach_set(np.clip(tex, 0, 1).ravel())
    im.filepath_raw = os.path.join(TEX, name + ".png"); im.file_format = "PNG"; im.save()
    return im, tex


def _dominant(ob):
    names = {g.index: g.name for g in ob.vertex_groups}
    dom = []
    for v in ob.data.vertices:
        best, bw = None, 0.0
        for g in v.groups:
            if g.weight > bw:
                best, bw = names.get(g.group), g.weight
        dom.append(best)
    return dom


def _skirt_bm(rat_name, me0):
    """Saia de verdade: sino fechado da cintura até acima do joelho (a casca do corpo abria entre as pernas)."""
    zz = _z(rat_name)
    z_top = zz["bottom_top"]
    z_hem = (Z[rat_name]["knee"] + 0.025) if rat_name in Z else 0.11
    P = [v.co for v in me0.vertices]
    band = [p for p in P if abs(p.z - z_top) < 0.012 and abs(p.x) < 0.095]
    xs = sorted(p.x for p in band); ys = sorted(p.y for p in band)
    q = lambda arr, f: arr[int(len(arr) * f)]
    cx = (q(xs, 0.03) + q(xs, 0.97)) / 2; cy = (q(ys, 0.03) + q(ys, 0.97)) / 2
    rx = (q(xs, 0.97) - q(xs, 0.03)) / 2 + 0.008; ry = (q(ys, 0.97) - q(ys, 0.03)) / 2 + 0.008
    # largura do quadril/coxas mais abaixo (a saia precisa passar por fora delas)
    low = [p for p in P if abs(p.z - (z_top + z_hem) / 2) < 0.015 and abs(p.x) < 0.11 and abs(p.y - cy) < 0.1]
    if low:
        lx = sorted(p.x for p in low); ly = sorted(p.y for p in low)
        rx2 = max(rx, (q(lx, 0.98) - q(lx, 0.02)) / 2 + 0.01); ry2 = max(ry, (q(ly, 0.98) - q(ly, 0.02)) / 2 + 0.01)
    else:
        rx2, ry2 = rx * 1.2, ry * 1.2
    bm = bmesh.new(); seg, rows = 48, 10
    grid = []
    for j in range(rows + 1):
        t = j / rows
        z = z_top + (z_hem - z_top) * t
        k = t ** 0.8
        ax = rx + (rx2 - rx) * min(1.0, t * 2.0) + 0.016 * k          # abre em sino para a barra
        ay = ry + (ry2 - ry) * min(1.0, t * 2.0) + 0.014 * k
        row = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            pleat = 0.003 * k * math.cos(a * 16)                      # pregas
            row.append(bm.verts.new((cx + (ax + pleat) * math.cos(a), cy + (ay + pleat) * math.sin(a), z)))
        grid.append(row)
    for j in range(rows):
        for i in range(seg):
            bm.faces.new((grid[j][i], grid[j][(i + 1) % seg], grid[j + 1][(i + 1) % seg], grid[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # normais para fora
    for f in bm.faces:
        c = f.calc_center_median()
        if f.normal.dot(Vector((c.x - cx, c.y - cy, 0))) < 0:
            f.normal_flip()
    bm.normal_update()
    return bm


def build(rat_name, item, body, arm):
    kind = "top" if item in TOPS else "bottom"
    # região por exclusão (o que NÃO é roupa) + faixa de altura: as coxas grandes do rato dominam os pesos dos
    # lados da barriga, e escolher só "tronco" deixava buracos ali
    never = {"head", "ear_l", "ear_r", "hand_l", "hand_r", "tail_01", "tail_02", "tail_03", "tail_04", "tail_05", "foot_l", "foot_r", None}
    if kind == "top":
        sl = SLEEVES.get(item, "short")
        bad = never | {"calf_l", "calf_r"}
        if sl == "none":
            bad |= {"upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r"}
        elif sl == "short":
            bad |= {"lowerarm_l", "lowerarm_r"}
        zmin, zmax = _z(rat_name)["top"]
    else:
        bad = never | {"upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r", "chest"} | (set() if item in LONG else {"calf_l", "calf_r"})
        zz = _z(rat_name); zmin, zmax = (zz["long"] if item in LONG else zz["short"]), zz["bottom_top"]
    ok = None
    dom = _dominant(body)
    me0 = body.data
    keep = set()
    for p in me0.polygons:
        vs = p.vertices
        if sum(1 for i in vs if dom[i] in bad) * 2 > len(vs):
            continue
        c = p.center
        if not (zmin <= c.z <= zmax):
            continue
        if kind == "top" and dom[vs[0]] in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r") and c.z < _z(rat_name)["hand"]:
            continue   # nada da mão
        keep.add(p.index)
    bm = bmesh.new(); bm.from_mesh(me0)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.normal_update()
    if item in SKIRT:
        bm.free(); bm = _skirt_bm(rat_name, me0)
    # projeção da imagem: caixa da região (com mangas/pernas) -> imagem inteira da roupa
    im, tex = garment_image(item)
    th, tw = tex.shape[:2]; half = tw // 2
    xs = [v.co.x for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    uvl = bm.loops.layers.uv.verify()
    cut = []
    for f in bm.faces:
        back = f.normal.y > 0.0
        for l in f.loops:
            u = (l.vert.co.x - x0) / max(x1 - x0, 1e-6); vv = (l.vert.co.z - z0) / max(z1 - z0, 1e-6)
            l[uvl].uv = (0.5 + (1.0 - u) * 0.5 if back else u * 0.5, vv)
        c = f.calc_center_median()
        u = (c.x - x0) / max(x1 - x0, 1e-6); vv = (c.z - z0) / max(z1 - z0, 1e-6)
        px = int((half + (1.0 - u) * (half - 1)) if back else u * (half - 1)); py = int(vv * (th - 1))
        if False:   # sem cortes: o corte pelo contorno da imagem abria buracos nas laterais do corpo
            cut.append(f)
    bmesh.ops.delete(bm, geom=cut, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # levanta da pele (as de cima por cima das de baixo) e alisa a borda
    lift = 0.010 if kind == "top" else 0.007
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * lift
    border = [v for v in bm.verts if v.is_boundary]
    bmesh.ops.smooth_vert(bm, verts=border, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    me = bpy.data.meshes.new("SK_%s_%s_%s" % (PREFIX, item, rat_name)); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(ob)
    # mesmos grupos de pesos do corpo (os vértices são cópia dos do corpo)
    for g in body.vertex_groups:
        ob.vertex_groups.new(name=g.name)
    dt = ob.modifiers.new("w", "DATA_TRANSFER"); dt.object = body
    dt.use_vert_data = True; dt.data_types_verts = {"VGROUP_WEIGHTS"}; dt.vert_mapping = "NEAREST"
    dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
    with bpy.context.temp_override(**_ctx(), object=ob, active_object=ob):
        bpy.ops.object.modifier_apply(modifier=dt.name)
    if item in SKIRT:
        # saia: abre em sino a partir do quadril e fica presa só no quadril
        if rat_name not in Z:
            for v in me.vertices:
                k = max(0.0, (_z(rat_name)["skirt"] - v.co.z) / 0.12)
                r = Vector((v.co.x, v.co.y - 0.01, 0)); v.co += r.normalized() * 0.05 * k if r.length > 1e-4 else Vector()
        for g in list(ob.vertex_groups):
            ob.vertex_groups.remove(g)
        gp = ob.vertex_groups.new(name="pelvis")
        if rat_name in Z:
            # a barra acompanha um pouco as coxas (as pernas não atravessam a saia ao andar)
            gl = ob.vertex_groups.new(name="thigh_l"); gr = ob.vertex_groups.new(name="thigh_r")
            zt = _z(rat_name)["bottom_top"]; zh = Z[rat_name]["knee"] + 0.025
            for v in me.vertices:
                t = min(1.0, max(0.0, (zt - v.co.z) / max(zt - zh, 1e-3)))
                side = min(1.0, abs(v.co.x) / 0.05)
                wt = 0.55 * t * side
                gp.add([v.index], 1.0 - wt, "REPLACE")
                if wt > 0:
                    (gl if v.co.x > 0 else gr).add([v.index], wt, "REPLACE")
        else:
            gp.add(range(len(me.vertices)), 1.0, "REPLACE")
    sol = ob.modifiers.new("t", "SOLIDIFY"); sol.thickness = 0.0035; sol.offset = 1.0
    with bpy.context.temp_override(**_ctx(), object=ob, active_object=ob):
        bpy.ops.object.modifier_apply(modifier=sol.name)
    for p in me.polygons:
        p.use_smooth = True
    mat = bpy.data.materials.get("M_GarmentNew_" + item) or bpy.data.materials.new("M_GarmentNew_" + item)
    mat.use_nodes = True; nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tn = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None) or nt.nodes.new("ShaderNodeTexImage")
    tn.image = im; nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"]); bsdf.inputs["Roughness"].default_value = 0.85
    me.materials.clear(); me.materials.append(mat)
    ob.parent = arm
    am = ob.modifiers.new("Armature", "ARMATURE"); am.object = arm
    return ob


def export(ob, arm):
    os.makedirs(FBX, exist_ok=True)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    with bpy.context.temp_override(**_ctx()):
        bpy.ops.export_scene.fbx(filepath=os.path.join(FBX, ob.name + ".fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
                                 apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", add_leaf_bones=False, bake_anim=False,
                                 mesh_smooth_type="FACE", primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y",
                                 path_mode="AUTO", embed_textures=False)


def build_garments(rat_name, items=None, do_export=True):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(NEW_DIR, rat_name + ".blend"))
    body = bpy.data.objects[BODY_PREFIX + rat_name]; arm = bpy.data.objects["Armature"]
    made = []
    for it in (items or (TOPS + BOTTOMS)):
        ob = build(rat_name, it, body, arm)
        if do_export:
            export(ob, arm)
        made.append((ob.name, len(ob.data.polygons)))
    return made
