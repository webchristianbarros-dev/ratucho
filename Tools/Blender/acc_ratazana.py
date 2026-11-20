"""RATAZANA — acessórios (chapéus, óculos, pescoço) a partir da folha Roupas_Acessorios.

prepare_items(): separa os itens (alguns vieram grudados na folha), endireita e reduz -> Acc_Items.blend
fit_and_export(): encaixa cada item na cabeça/pescoço de cada rato, exporta FBX (espaço do personagem, cm) e
                   renderiza a "camada" do item na mesma câmera do retrato de corpo inteiro do menu (rato como recorte).
"""
import bpy, bmesh, os, math, json
from mathutils import Vector, Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
ENV = os.path.join(ROOT, "Blender", "Environment")
CHAR = os.path.join(ROOT, "Blender", "Characters")
FBX = os.path.join(ROOT, "Export", "FBX", "Ratazana", "Accessories")
TEX = os.path.join(ROOT, "Textures", "Ratazana")
UI = os.path.join(ROOT, "Textures", "UI")
RATS = ("Pedrinho", "Nina", "Juno")

# item: (peça, recorte x (fração) ou None, slot, largura alvo (m), yaw extra)
ITEMS = {
    "RedCap":     ("P00", (0.0, 0.47), "head", 0.23, 0.0),
    "PirateHat":  ("P00", (0.47, 1.0), "head", 0.30, 0.0),
    "CowboyHat":  ("P01", None, "head", 0.33, 0.0),
    "Beanie":     ("P02", None, "head", 0.21, 0.0),
    "HardHat":    ("P03", None, "head", 0.25, 0.0),
    "GreenCap":   ("P04", (0.0, 0.58), "head", 0.23, 0.0),
    "Goggles":    ("P04", (0.58, 1.0), "eyes", 0.19, 0.0),
    "Sunglasses": ("P20", None, "eyes", 0.17, 0.0),
    "GogglesRound": ("P21", None, "eyes", 0.19, 0.0),
    "RedScarf":   ("P17", None, "neck", 0.21, 0.0),
    "BlueScarf":  ("P18", None, "neck", 0.21, 0.0),
    "Chain":      ("P19", None, "neck", 0.17, 0.0),
}
SLOTS = {"head": [k for k, v in ITEMS.items() if v[2] == "head"], "eyes": [k for k, v in ITEMS.items() if v[2] == "eyes"],
         "neck": [k for k, v in ITEMS.items() if v[2] == "neck"]}


def _ctx():
    wins = bpy.context.window_manager.windows
    if not wins:                       # Blender sem janela (-b): não precisa de contexto de viewport
        return {}
    win = wins[0]
    area = next((a for a in win.screen.areas if a.type == "VIEW_3D"), None)
    if not area:
        return {}
    return dict(window=win, area=area, region=next(r for r in area.regions if r.type == "WINDOW"), screen=win.screen)


def _apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data; ob.modifiers.clear(); ob.data = new
    if old.users == 0:
        bpy.data.meshes.remove(old)


def _bbox(ob):
    vs = ob.data.vertices
    mn = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
    mx = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
    return mn, mx


def prepare_items(tris=3500):
    _kit = {}
    exec(open(r"C:\Users\Chris\Documents\GitHub\ratucho\Tools\Blender\kit_ratazana.py", encoding="utf-8-sig").read(), _kit)   # só para usar align_yaw (sem sobrescrever TEX/FBX daqui)
    align_yaw = _kit["align_yaw"]
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ENV, "Roupas_Split.blend"))
    # textura da folha (compartilhada por todos os acessórios), 2K
    mat = next(o for o in bpy.data.objects if o.type == "MESH").data.materials[0]
    mat.name = "M_Roupas"
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            nm = n.image.name.lower()
            suf = "N" if "normal" in nm else ("RM" if "_rm" in nm or "rough" in nm or "metal" in nm else "D")
            cp = n.image.copy(); cp.name = "T_Roupas_" + suf
            if max(cp.size) > 2048:
                cp.scale(2048, 2048)
            cp.filepath_raw = os.path.join(TEX, "T_Roupas_%s.png" % suf); cp.file_format = "PNG"; cp.save(); n.image = cp
    out = {}
    for name, (pid, xcut, slot, width, yaw) in ITEMS.items():
        src = bpy.data.objects[pid]
        mn, mx = _bbox(src)
        bm = bmesh.new(); bm.from_mesh(src.data)
        if xcut:
            x0 = mn.x + (mx.x - mn.x) * xcut[0]; x1 = mn.x + (mx.x - mn.x) * xcut[1]
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if not (x0 <= f.calc_center_median().x <= x1)], context="FACES")
        me = bpy.data.meshes.new("Acc_" + name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
        ob = bpy.data.objects.new("Acc_" + name, me); bpy.context.scene.collection.objects.link(ob)
        ang = align_yaw(ob)
        if len(me.polygons) > tris:
            d = ob.modifiers.new("Dec", "DECIMATE"); d.ratio = tris / len(me.polygons); d.use_collapse_triangulate = True
            _apply_modifiers(ob)
        a, b = _bbox(ob)
        ob.data.transform(Matrix.Translation(-Vector(((a.x + b.x) / 2, (a.y + b.y) / 2, a.z))))   # origem: centro da base
        out[name] = (ang, [round(v, 3) for v in (b - a)])
    for o in list(bpy.data.objects):
        if o.name.startswith("P") and o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ENV, "Acc_Items.blend"))
    return out


def _drop_small_islands(ob, frac=0.06):
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
    seen = set(); comps = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack = [v]; comp = []; seen.add(v.index)
        while stack:
            a = stack.pop(); comp.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen:
                    seen.add(b.index); stack.append(b)
        comps.append(comp)
    big = max(len(c) for c in comps)
    kill = [v for c in comps if len(c) < big * frac for v in c]
    if kill:
        bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(ob.data); bm.free()


def measure_head(o):
    P = [v.co.copy() for v in o.data.vertices]      # espaço do personagem (pés na origem)
    cheek = [p for p in P if 0.48 <= p.z <= 0.54]
    cx = (min(p.x for p in cheek) + max(p.x for p in cheek)) / 2
    cy = (min(p.y for p in cheek) + max(p.y for p in cheek)) / 2
    col = sorted(p.z for p in P if abs(p.x - cx) < 0.035 and abs(p.y - cy) < 0.05 and p.z > 0.5)
    ztop = col[int(len(col) * 0.97)] if col else 0.66
    eyes = [p for p in P if abs(p.x - cx) < 0.06 and 0.555 <= p.z <= 0.6]
    yfront = min(p.y for p in eyes)
    neck = [p for p in P if 0.42 <= p.z <= 0.45]
    nx = (min(p.x for p in neck) + max(p.x for p in neck)) / 2
    ny = (min(p.y for p in neck) + max(p.y for p in neck)) / 2
    return {"cx": cx, "cy": cy, "ztop": ztop, "yfront": yfront, "zeye": 0.577, "nx": nx, "ny": ny, "zneck": 0.405}


# ajuste fino por item: quanto o chapéu "afunda" (fração da altura) e deslocamento em y
SINK = {"RedCap": 0.62, "PirateHat": 0.55, "CowboyHat": 0.52, "Beanie": 0.7, "HardHat": 0.6, "GreenCap": 0.62}
# óculos com hastes/tira: largura alvo só da frente (lentes), em m
LENS_FRONT = {"Sunglasses": 0.2, "Goggles": 0.21}
LENS_GAP = {"Goggles": 0.026, "Sunglasses": 0.02, "GogglesRound": 0.022}   # m à frente do rosto (o olho saltado do rato atravessava a lente)


def place(ob, item, H):
    pid, xcut, slot, width, yaw = ITEMS[item]
    width = width * H.get("scale", 1.0) * (H.get("hat", 1.0) if slot == "head" else 1.0)
    a, b = _bbox(ob)
    k = width / max(b.x - a.x, 1e-6)
    M = Matrix.Scale(k, 4)
    hgt = (b.z - a.z) * k
    if slot == "head":
        T = Vector((H["cx"], H["cy"] + 0.0, H["ztop"] - SINK.get(item, 0.6) * hgt))
        if "hat" in H:      # ratos finais: a borda do chapéu fica acima das sobrancelhas (não cobre os olhos)
            T.z = max(T.z, H["zeye"] + H.get("hatz", 0.042))
    elif slot == "eyes":
        depth = (b.y - a.y) * k
        T = Vector((H["cx"], H["yfront"] - 0.008 + depth / 2 - (b.y - a.y) * k / 2 + ((a.y + b.y) / 2) * -k, H["zeye"] - hgt / 2))
        T.y = H["yfront"] - LENS_GAP.get(item, 0.006) - H.get("eyegap", 0.0) - a.y * k      # lentes à frente do rosto (não cortam no olho)
        if item in LENS_FRONT:
            # hastes/tira para trás aumentavam a largura da caixa e as lentes ficavam pequenas e tortas:
            # mede só a frente (lentes + armação) e centraliza nelas
            front = [v.co for v in ob.data.vertices if v.co.y < a.y + 0.35 * (b.y - a.y)]
            fx0 = min(p.x for p in front); fx1 = max(p.x for p in front)
            fz = sum(p.z for p in front) / len(front)
            k = LENS_FRONT[item] * H.get("scale", 1.0) / max(fx1 - fx0, 1e-6)
            M = Matrix.Scale(k, 4)
            T = Vector((H["cx"] - k * (fx0 + fx1) / 2, H["yfront"] - LENS_GAP.get(item, 0.006) - H.get("eyegap", 0.0) - a.y * k, H["zeye"] - fz * k))
    else:
        T = Vector((H["nx"], H["ny"] - (0.035 if item == "Chain" else 0.0), H["zneck"] - hgt * (0.45 if item == "Chain" else 0.25)))
    return Matrix.Translation(T) @ M


SCARVES = ("RedScarf", "BlueScarf")


def measure_neck(rat, H):
    """Elipse do pescoço do rato (na altura do lenço) em volta do centro do pescoço."""
    P = [v.co for v in rat.data.vertices]
    z0, z1 = H.get("neck_band", (0.405, 0.44))
    band = [p for p in P if z0 <= p.z <= z1 and abs(p.x - H["nx"]) < 0.16 and abs(p.y - H["ny"]) < 0.16]
    xs = sorted(p.x for p in band); ys = sorted(p.y for p in band)
    rx = (xs[int(len(xs) * 0.97)] - xs[int(len(xs) * 0.03)]) / 2
    ry = (ys[int(len(ys) * 0.97)] - ys[int(len(ys) * 0.03)]) / 2
    cx = (xs[int(len(xs) * 0.97)] + xs[int(len(xs) * 0.03)]) / 2
    cy = (ys[int(len(ys) * 0.97)] + ys[int(len(ys) * 0.03)]) / 2
    return cx, cy, (z0 + z1) / 2, rx, ry


def build_scarf(name, src, rat, H):
    """Cachecol de verdade: anel macio em volta do pescoço (do tamanho medido do rato) com a textura da própria
    peça + as pontas da peça original penduradas na frente. A peça da folha era só as pontas (ficava solta na boca)."""
    cx, cy, zc, rx, ry = measure_neck(rat, H)
    me = src.data
    # cor dominante da peça (lida na textura da folha nas UVs dela) e um ponto da UV com essa cor: o anel usa
    # só esse pedacinho liso (o meio da UV caía em outras roupas da folha e virava uma mancha colorida)
    img = next(n.image for n in me.materials[0].node_tree.nodes if n.type == "TEX_IMAGE" and n.image and "_N" not in n.image.name and "RM" not in n.image.name)
    W, Hh = img.size
    import numpy as _np
    px = _np.empty(W * Hh * 4, dtype=_np.float32); img.pixels.foreach_get(px); px = px.reshape(Hh, W, 4)[..., :3]
    uvs = _np.array([d.uv[:] for d in me.uv_layers.active.data], dtype=_np.float32)
    cols = px[_np.clip((uvs[:, 1] * (Hh - 1)).astype(int), 0, Hh - 1), _np.clip((uvs[:, 0] * (W - 1)).astype(int), 0, W - 1)]
    sat = cols.max(axis=1) - cols.min(axis=1)
    dom = _np.median(cols[sat > _np.percentile(sat, 50)], axis=0)        # a cor "de verdade" (vermelho/azul), não o branco das listras
    best = uvs[int(_np.argmin(_np.linalg.norm(cols - dom, axis=1)))]
    u0 = u1 = float(best[0]); v0 = v1 = float(best[1])
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    seg, ring = 40, 12
    tube_h, tube_w = 0.02, 0.014
    grid = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        row = []
        for j in range(ring):
            b = 2 * math.pi * j / ring
            out = math.cos(b) * tube_w + 0.006                  # sai um pouco do pelo
            ox = (rx * 0.9 + out) * math.cos(a); oy = (ry * 0.9 + out) * math.sin(a)
            # leve ondulação (pano enrolado) e frente um tiquinho mais baixa
            wob = 0.004 * math.sin(a * 5) - 0.008 * max(0.0, -math.sin(a))
            row.append(bm.verts.new((cx + ox, cy + oy, zc + math.sin(b) * tube_h + wob)))
        grid.append(row)
    for i in range(seg):
        for j in range(ring):
            f = bm.faces.new((grid[i][j], grid[(i + 1) % seg][j], grid[(i + 1) % seg][(j + 1) % ring], grid[i][(j + 1) % ring]))
            for k, l in enumerate(f.loops):
                ii = i + (1 if k in (1, 2) else 0); jj = j + (1 if k in (2, 3) else 0)
                l[uvl].uv = (u0 + (u1 - u0) * ((ii % 8) / 8.0), v0 + (v1 - v0) * (jj / ring))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ring_me = bpy.data.meshes.new("Ring_" + name); bm.to_mesh(ring_me); bm.free()
    for p in ring_me.polygons:
        p.use_smooth = True
    # pontas: a peça original, menor, pendurada do nó (frente, um pouco para o lado)
    tails = me.copy()
    a, b = _bbox(src)
    k = 0.085 / max(b.x - a.x, 1e-6)
    tails.transform(Matrix.Translation(Vector((cx + rx * 0.35, cy - ry - 0.008 - (a.y + b.y) / 2 * k, zc - 0.012 - (b.z - a.z) * k))) @ Matrix.Scale(k, 4))
    out = bpy.data.meshes.new("SM_Acc_%s" % name)
    bm = bmesh.new(); bm.from_mesh(ring_me); bm.from_mesh(tails); bm.to_mesh(out); bm.free()
    out.materials.append(me.materials[0])
    bpy.data.meshes.remove(ring_me); bpy.data.meshes.remove(tails)
    return out


NEW_DIR = os.path.join(CHAR, "RatNew")


def measure_head_new(o):
    """Ratos novos (rat_model.py): cabeça redonda centrada em x=0, olhos em z~0,55, pescoço em z~0,40."""
    P = [v.co.copy() for v in o.data.vertices]
    col = sorted(p.z for p in P if abs(p.x) < 0.03 and abs(p.y) < 0.05 and p.z > 0.5)
    ztop = col[-1] if col else 0.7
    eyes = [p for p in P if abs(p.x) < 0.1 and 0.52 <= p.z <= 0.58]
    yfront = min(p.y for p in eyes)
    neck = [p for p in P if 0.39 <= p.z <= 0.42]
    nx = (min(p.x for p in neck) + max(p.x for p in neck)) / 2
    ny = (min(p.y for p in neck) + max(p.y for p in neck)) / 2
    return {"cx": 0.0, "cy": -0.005, "ztop": ztop, "yfront": yfront, "zeye": 0.548, "nx": nx, "ny": ny, "zneck": 0.385}


HQ_DIR = os.path.join(CHAR, "RatHQ")
# ratos finais (Tripo): olhos, topo do crânio (sem topete/cabelo) e pescoço medidos nas vistas de frente/lado
HQ_HEAD = {"Pedrinho": dict(zeye=0.583, ztop=0.697, zneck=0.425, hat=1.22),
           "Nina": dict(zeye=0.592, ztop=0.69, zneck=0.455, eyegap=0.012),
           "Juno": dict(zeye=0.6, ztop=0.673, zneck=0.44, hatz=0.075, eyegap=0.004)}
HEAD_W_REF = 0.265      # largura da cabeça (bochechas) dos ratos para os quais as larguras dos itens foram ajustadas


def measure_head_hq(o, r):
    P = [v.co.copy() for v in o.data.vertices]
    h = HQ_HEAD[r]; ze = h["zeye"]
    face = [p for p in P if abs(p.x) < 0.1 and abs(p.z - ze) < 0.02]
    yfront = min(p.y for p in face)
    band = [p for p in P if ze <= p.z <= h["ztop"] and abs(p.x) < 0.1]
    cy = (min(p.y for p in band) + max(p.y for p in band)) / 2
    cheek = sorted(p.x for p in P if abs(p.z - (ze - 0.04)) < 0.01 and p.y < cy + 0.06)
    head_w = cheek[int(len(cheek) * 0.98)] - cheek[int(len(cheek) * 0.02)]
    neck = [p for p in P if abs(p.z - h["zneck"]) < 0.012]
    nx = (min(p.x for p in neck) + max(p.x for p in neck)) / 2
    ny = (min(p.y for p in neck) + max(p.y for p in neck)) / 2
    return {"cx": 0.0, "cy": cy, "ztop": h["ztop"], "yfront": yfront, "zeye": ze, "nx": nx, "ny": ny,
            "zneck": h["zneck"] - 0.02, "scale": head_w / HEAD_W_REF, "hat": h.get("hat", 1.0), "hatz": h.get("hatz", 0.042), "eyegap": h.get("eyegap", 0.0), "neck_band": (h["zneck"] - 0.03, h["zneck"] + 0.005)}


def fit_and_export(render_layers=True, only=None, new_rats=False, hq=False):
    os.makedirs(FBX, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ENV, "Acc_Items.blend"))
    items = {o.name[4:]: o for o in bpy.data.objects if o.name.startswith("Acc_")}
    _drop_small_islands(items["GreenCap"])
    if hq:
        for r in RATS:
            with bpy.data.libraries.load(os.path.join(HQ_DIR, r + ".blend")) as (src, dst):
                dst.objects = [r]
            o = dst.objects[0]; bpy.context.scene.collection.objects.link(o)
            o.modifiers.clear(); o.parent = None
        heads = {r: measure_head_hq(bpy.data.objects[r], r) for r in RATS}
    elif new_rats:
        # ratos novos (rat_model.py): cada um no seu .blend, na origem, em pose de referência
        for r in RATS:
            with bpy.data.libraries.load(os.path.join(NEW_DIR, r + ".blend")) as (src, dst):
                dst.objects = ["SK_RatNew_" + r]
            o = dst.objects[0]; bpy.context.scene.collection.objects.link(o)
            o.modifiers.clear(); o.parent = None; o.name = r
        heads = {r: measure_head_new(bpy.data.objects[r]) for r in RATS}
    else:
        # traz os ratos do arquivo base
        with bpy.data.libraries.load(os.path.join(CHAR, "Ratazana_Base.blend")) as (src, dst):
            dst.objects = [n for n in src.objects if n in RATS]
        for o in dst.objects:
            bpy.context.scene.collection.objects.link(o)
        heads = {r: measure_head(bpy.data.objects[r]) for r in RATS}
    placed = {}
    for r in RATS:
        rat = bpy.data.objects[r]
        for name, src in items.items():
            if only and name not in only:
                continue
            ob = src.copy(); ob.name = "SM_Acc_%s_%s" % (name, r)
            if name in SCARVES:
                ob.data = build_scarf(name, src, rat, heads[r])
            else:
                ob.data = src.data.copy()
            bpy.context.scene.collection.objects.link(ob)
            if name not in SCARVES:
                ob.data.transform(place(src, name, heads[r]))
            ob.location = (0, 0, 0)
            out = os.path.join(FBX, ob.name + ".fbx")
            with bpy.context.temp_override(**_ctx()):
                for o in bpy.context.view_layer.objects:
                    o.select_set(False)
                ob.select_set(True); bpy.context.view_layer.objects.active = ob
                bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                                         apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE", axis_forward="-Z", axis_up="Y",
                                         path_mode="AUTO", embed_textures=False)
            ob.location = rat.location       # para o render de prévia
            placed.setdefault(r, []).append(ob)
    if not only:   # com filtro não sobrescreve o arquivo com todos os itens encaixados
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ENV, "Acc_Fitted.blend"))
    if render_layers:
        return render_menu_layers(placed), {r: {k: round(v, 3) for k, v in h.items()} for r, h in heads.items()}
    return heads


def render_menu_layers(placed):
    """Camada de cada acessório na mesma câmera do retrato de corpo inteiro do menu (rato = recorte)."""
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.6, 0.6, 0.65, 1); bg.inputs[1].default_value = 0.9
    cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam; cd.lens = 70
    sc.render.resolution_x = 768; sc.render.resolution_y = 1024
    n = 0
    for r, obs in placed.items():
        rat = bpy.data.objects[r]
        for l in [l for l in sc.objects if l.type == "LIGHT"]:
            bpy.data.objects.remove(l, do_unlink=True)
        tgt = Vector((rat.location.x, 0, 0.37))
        cam.location = tgt + Vector((0.55, -1.55, 0.18)); cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        for nm, loc, en, col, sz in (("K", (0.9, -1.0, 1.1), 60, (1, 0.93, 0.84), 1.0), ("F", (-1.0, -0.8, 0.5), 25, (0.85, 0.9, 1), 1.2), ("R", (-0.3, 1.0, 0.9), 70, (0.85, 0.9, 1), 0.8)):
            d = bpy.data.lights.new(nm, "AREA"); d.energy = en; d.color = col; d.size = sz
            lo = bpy.data.objects.new(nm, d); sc.collection.objects.link(lo); lo.location = tgt + Vector(loc)
            lo.rotation_euler = (tgt - lo.location).to_track_quat("-Z", "Y").to_euler()
        for ob in obs:
            for m in sc.objects:
                if m.type == "MESH":
                    m.hide_render = m not in (ob, rat)
                    m.is_holdout = (m is rat)
            p = os.path.join(UI, "T_M_Layer_%s_%s.png" % (ob.name.split("_")[2], r))
            sc.render.filepath = p; bpy.ops.render.render(write_still=True); n += 1
        rat.is_holdout = False
    return n
