"""
RATAZANA — prepara os 3 ratos próprios (Pedrinho, Nina, Juno) a partir da folha Personagens_Ratos_3x3.glb.

Etapas (cada uma é uma função; o estado fica em SourceArt/Blender/Characters/Ratazana_<Nome>.blend):
  1. extract_all(): separa a fileira da FRENTE da folha (3 ratos), reduz a malha, escala para TARGET_H e
     põe pés no chão / centro na origem / frente = -Y.
  2. bake_textures(name): UV nova + bake de cor e normal da malha original (2K, uma textura por rato).
  3. rig(name): nosso esqueleto (mesmos nomes da animação procedural) + pesos.
  4. export(name): FBX + texturas para a Unreal.
"""
import bpy, bmesh, os, math
from mathutils import Vector, Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
SHEET = os.path.join(ROOT, "Import", "Ratazana", "Personagens_Ratos_3x3.glb")
WORK = os.path.join(ROOT, "Blender", "Characters")
TEX = os.path.join(ROOT, "Textures", "Characters", "Ratazana")
TARGET_H = 0.75
TARGET_TRIS = 60000
NAMES = ("Pedrinho", "Nina", "Juno")   # colunas da esquerda para a direita (marrom, bege/laço, cinza)


def _clear():
    bpy.ops.wm.read_homefile(use_empty=True)


def _gaps(values, lo, hi, bins=400, need=2):
    """Acha as faixas vazias (separação entre figuras) num histograma 1D."""
    h = [0] * bins
    for v in values:
        i = int((v - lo) / (hi - lo) * (bins - 1))
        h[max(0, min(bins - 1, i))] += 1
    cuts, run, start = [], 0, 0
    for i, c in enumerate(h):
        if c == 0:
            if run == 0:
                start = i
            run += 1
        else:
            if run >= 3 and start > 0:
                cuts.append(lo + (start + run / 2) / (bins - 1) * (hi - lo))
            run = 0
    return cuts


def import_sheet():
    _clear()
    bpy.ops.import_scene.gltf(filepath=SHEET)
    src = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    # aplica a transformação do glTF na malha
    src.data.transform(src.matrix_world)
    src.matrix_world = Matrix.Identity(4)
    src.parent = None
    for o in list(bpy.context.scene.objects):
        if o is not src:
            bpy.data.objects.remove(o, do_unlink=True)
    src.name = "Sheet"
    return src


def grid_cells(src):
    xs = [v.co.x for v in src.data.vertices]
    zs = [v.co.z for v in src.data.vertices]
    xc = _gaps(xs, min(xs), max(xs))
    zc = _gaps(zs, min(zs), max(zs))
    return (min(xs), max(xs), xc), (min(zs), max(zs), zc)


def extract_figure(src, x0, x1, z0, z1, name):
    """Copia só as faces cujo centro está no retângulo (x0..x1, z0..z1)."""
    me = src.data
    bm = bmesh.new()
    bm.from_mesh(me)
    kill = [f for f in bm.faces if not (x0 <= f.calc_center_median().x <= x1 and z0 <= f.calc_center_median().z <= z1)]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    new = bpy.data.meshes.new(name)
    bm.to_mesh(new)
    bm.free()
    for m in me.materials:
        new.materials.append(m)
    ob = bpy.data.objects.new(name, new)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def normalize(ob):
    """Pés em Z=0, centro em X/Y=0, altura TARGET_H."""
    vs = ob.data.vertices
    mn = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
    mx = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
    k = TARGET_H / (mx.z - mn.z)
    c = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    ob.data.transform(Matrix.Scale(k, 4) @ Matrix.Translation(-c))
    ob.data.update()
    return k


def decimate(ob, target=TARGET_TRIS):
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if tris <= target:
        return tris
    mod = ob.modifiers.new("Dec", "DECIMATE")
    mod.ratio = target / tris
    mod.use_collapse_triangulate = True
    _apply_modifiers(ob)
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def _apply_modifiers(ob):
    """Aplica os modificadores sem operadores (o contexto do MCP não tem janela)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    new = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = new
    new.name = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)


def _ctx():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    return dict(window=win, area=area, region=region, screen=win.screen)


def _select_only(objs, active):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


def bake_textures(name, size=2048):
    """UV nova na malha baixa + bake (cor e normal) a partir da alta. Gera T_<Nome>_D/N.png."""
    lo = bpy.data.objects[name]
    hi = bpy.data.objects[name + "_HI"]
    hi.location = lo.location
    os.makedirs(TEX, exist_ok=True)
    # UV
    with bpy.context.temp_override(**_ctx()):
        _select_only([lo], lo)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    # material novo na baixa com as imagens de destino
    mat = bpy.data.materials.new("M_" + name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    imgs = {}
    for suf, cs in (("D", "sRGB"), ("N", "Non-Color")):
        im = bpy.data.images.new("T_%s_%s" % (name, suf), size, size, alpha=False)
        im.colorspace_settings.name = cs
        imgs[suf] = im
    tD = nt.nodes.new("ShaderNodeTexImage"); tD.image = imgs["D"]
    tN = nt.nodes.new("ShaderNodeTexImage"); tN.image = imgs["N"]
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tD.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tN.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.78
    lo.data.materials.clear()
    lo.data.materials.append(mat)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 1
    try:
        sc.cycles.device = "GPU"
    except Exception:
        pass
    bk = sc.render.bake
    bk.use_selected_to_active = True
    bk.cage_extrusion = 0.012
    bk.max_ray_distance = 0.03
    bk.margin = 6
    with bpy.context.temp_override(**_ctx()):
        _select_only([hi, lo], lo)
        nt.nodes.active = tD
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})
        nt.nodes.active = tN
        bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
    paths = {}
    for suf, im in imgs.items():
        p = os.path.join(TEX, "T_%s_%s.png" % (name, suf))
        im.filepath_raw = p
        im.file_format = "PNG"
        im.save()
        paths[suf] = p
    return paths


def extract_all():
    """Separa os 3 ratos da fileira da frente; guarda alta (para o bake) e baixa resolução num .blend."""
    src = import_sheet()
    (xa, xb, xc), (za, zb, zc) = grid_cells(src)
    xcuts = [xa - 1] + xc + [xb + 1]
    zcuts = [za - 1] + zc + [zb + 1]
    info = {"xcuts": [round(v, 3) for v in xc], "zcuts": [round(v, 3) for v in zc]}
    # fileira de cima = vista de frente
    z0, z1 = zcuts[-2], zcuts[-1]
    out = []
    for i, name in enumerate(NAMES):
        if i + 1 >= len(xcuts):
            break
        hi = extract_figure(src, xcuts[i], xcuts[i + 1], z0, z1, name + "_HI")
        k = normalize(hi)
        lo = hi.copy(); lo.data = hi.data.copy(); lo.name = name; lo.data.name = name
        bpy.context.scene.collection.objects.link(lo)
        tris = decimate(lo)
        lo.location.x = hi.location.x = (i - 1) * 0.8
        out.append((name, len(hi.data.polygons), tris, round(k, 3)))
    bpy.data.objects.remove(src, do_unlink=True)
    os.makedirs(WORK, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "Ratazana_Base.blend"))
    info["figs"] = out
    return info


# ---------------------------------------------------------------------------
# Rig: esqueleto com os mesmos nomes da animação procedural (C++) + pesos por "proxy" manifold.
# Coordenadas do modelo normalizado (altura 0,75 m, frente -Y, esquerda do personagem = +X).
JOINTS = {
    "pelvis": ((0, -0.03, 0.19), (0, -0.03, 0.27)),
    "spine": ((0, -0.03, 0.27), (0, -0.04, 0.34)),
    "chest": ((0, -0.04, 0.34), (0, -0.05, 0.43)),
    "head": ((0, -0.05, 0.43), (0, -0.06, 0.68)),
    "upperarm": ((0.105, -0.04, 0.375), (0.165, 0.0, 0.31)),
    "lowerarm": ((0.16, 0.0, 0.31), (0.148, -0.025, 0.282)),
    "hand": ((0.148, -0.025, 0.282), (0.125, -0.075, 0.252)),
    "thigh": ((0.055, -0.03, 0.18), (0.07, -0.07, 0.10)),
    "calf": ((0.07, -0.07, 0.10), (0.085, -0.02, 0.035)),
    "foot": ((0.085, -0.02, 0.035), (0.12, -0.17, 0.01)),
    "ear": ((0.11, 0.03, 0.60), (0.25, 0.08, 0.68)),
}
# braços medidos de cada lado (o modelo não é simétrico: o punho direito fica mais para dentro)
ARM_SIDE = {
    "l": {"upperarm": ((0.1, -0.04, 0.375), (0.155, 0.0, 0.315)), "lowerarm": ((0.155, 0.0, 0.315), (0.14, -0.035, 0.27)),
          "hand": ((0.14, -0.035, 0.27), (0.115, -0.08, 0.25))},
    "r": {"upperarm": ((-0.1, -0.04, 0.375), (-0.155, 0.0, 0.315)), "lowerarm": ((-0.155, 0.0, 0.315), (-0.115, -0.045, 0.262)),
          "hand": ((-0.115, -0.045, 0.262), (-0.09, -0.085, 0.245))},
}
TAIL = [(-0.02, 0.08, 0.16), (-0.06, 0.14, 0.08), (-0.14, 0.19, 0.06), (-0.24, 0.23, 0.08), (-0.29, 0.22, 0.15), (-0.22, 0.2, 0.21)]
GAME_ARM_DIRS = {"upperarm": (0.5, -0.33, -0.8), "lowerarm": (-0.3, -0.94, -0.18), "hand": (-0.08, -0.97, -0.2)}


def build_armature(name, offset, arm_side=None):
    arm = bpy.data.objects.new(name + "_Armature", bpy.data.armatures.new(name + "_Arm"))
    bpy.context.scene.collection.objects.link(arm)
    arm.location = offset
    with bpy.context.temp_override(**_ctx()):
        _select_only([arm], arm)
        bpy.ops.object.mode_set(mode="EDIT")
        eb = arm.data.edit_bones
        def bone(n, h, t, p=None, con=False):
            b = eb.new(n); b.head = Vector(h); b.tail = Vector(t)
            if p:
                b.parent = eb[p]; b.use_connect = con
        bone("root", (0, 0, 0), (0, 0.08, 0))
        bone("pelvis", *JOINTS["pelvis"], "root")
        bone("spine", *JOINTS["spine"], "pelvis", True)
        bone("chest", *JOINTS["chest"], "spine", True)
        bone("head", *JOINTS["head"], "chest", True)
        for s, sg in (("l", 1), ("r", -1)):
            M = lambda p: (p[0] * sg, p[1], p[2])
            bone("ear_" + s, M(JOINTS["ear"][0]), M(JOINTS["ear"][1]), "head")
            A = (arm_side or ARM_SIDE)[s]
            bone("upperarm_" + s, A["upperarm"][0], A["upperarm"][1], "chest")
            bone("lowerarm_" + s, A["lowerarm"][0], A["lowerarm"][1], "upperarm_" + s, True)
            bone("hand_" + s, A["hand"][0], A["hand"][1], "lowerarm_" + s, True)
            bone("thigh_" + s, M(JOINTS["thigh"][0]), M(JOINTS["thigh"][1]), "pelvis")
            bone("calf_" + s, M(JOINTS["calf"][0]), M(JOINTS["calf"][1]), "thigh_" + s, True)
            bone("foot_" + s, M(JOINTS["foot"][0]), M(JOINTS["foot"][1]), "calf_" + s, True)
        prev = "pelvis"
        for i in range(5):
            n = "tail_%02d" % (i + 1); bone(n, TAIL[i], TAIL[i + 1], prev, i > 0); prev = n
        bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def rig(name, voxel=0.0045):
    lo = bpy.data.objects[name]
    off = lo.location.copy()
    arm = build_armature(name, off)
    # proxy manifold: cópia com remesh em voxel (pesos automáticos falham em malhas "sopa" do gerador)
    px = lo.copy(); px.data = lo.data.copy(); px.name = name + "_Proxy"
    bpy.context.scene.collection.objects.link(px)
    px.modifiers.clear()
    rm = px.modifiers.new("Remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = voxel; rm.use_smooth_shade = True
    _apply_modifiers(px)
    with bpy.context.temp_override(**_ctx()):
        _select_only([px, arm], arm)
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    # transfere os pesos do proxy para a malha real
    lo.vertex_groups.clear()
    for b in arm.data.bones:
        lo.vertex_groups.new(name=b.name)
    dt = lo.modifiers.new("DT", "DATA_TRANSFER")
    dt.object = px
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    _apply_modifiers(lo)
    empty = sum(1 for v in lo.data.vertices if not v.groups)
    for v in lo.data.vertices:
        if not v.groups:
            lo.vertex_groups["pelvis"].add([v.index], 1.0, "REPLACE")
    bpy.data.objects.remove(px, do_unlink=True)
    lo.parent = arm
    lo.matrix_parent_inverse = arm.matrix_world.inverted()
    mod = lo.modifiers.new("Armature", "ARMATURE"); mod.object = arm
    return arm, empty


def set_game_rest(name):
    """Leva os braços da pose 'mãos na cintura' para a pose de jogo (arma à frente) e aplica como repouso."""
    lo = bpy.data.objects[name]; arm = bpy.data.objects[name + "_Armature"]
    with bpy.context.temp_override(**_ctx()):
        _select_only([arm], arm)
        bpy.ops.object.mode_set(mode="POSE")
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
        for side, s in (("l", 1), ("r", -1)):
            for bn in ("upperarm", "lowerarm", "hand"):
                pb = arm.pose.bones[bn + "_" + side]
                bpy.context.view_layer.update()
                cur = (pb.tail - pb.head).normalized()
                dx, dy, dz = GAME_ARM_DIRS[bn]; want = Vector((dx * s, dy, dz)).normalized()
                q = cur.rotation_difference(want)
                M = pb.matrix.copy(); loc = M.translation.copy()
                R = q.to_matrix().to_4x4() @ Matrix(M.to_3x3()).to_4x4(); R.translation = loc; pb.matrix = R
        bpy.context.view_layer.update()
        bpy.ops.object.mode_set(mode="OBJECT")
    _apply_modifiers(lo)       # a malha fica na pose
    with bpy.context.temp_override(**_ctx()):
        _select_only([arm], arm)
        bpy.ops.object.mode_set(mode="POSE"); bpy.ops.pose.armature_apply(selected=False); bpy.ops.object.mode_set(mode="OBJECT")
    mod = lo.modifiers.new("Armature", "ARMATURE"); mod.object = arm


def _seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length, t


def geodesic_weights(lo, arm, power=4.0, keep=3, seed_r=0.035, weld=0.0006):
    """Pesos por distância geodésica (ao longo da superfície) até cada osso.
    Sementes: vértices cujo osso mais próximo (em linha reta) é aquele, até seed_r.
    Ilhas soltas sem semente (bigodes, laço, óculos) usam a distância em linha reta."""
    import heapq
    mw = lo.matrix_world
    P = [mw @ v.co for v in lo.data.vertices]
    nV = len(P)
    adj = [[] for _ in range(nV)]
    for e in lo.data.edges:
        a, b = e.vertices
        d = (P[a] - P[b]).length
        adj[a].append((b, d)); adj[b].append((a, d))
    # o glTF separa vértices nas costuras de UV: liga os vértices na mesma posição (distância 0)
    keymap = {}
    for i, p in enumerate(P):
        keymap.setdefault((round(p.x / weld), round(p.y / weld), round(p.z / weld)), []).append(i)
    for idx in keymap.values():
        for a in idx[1:]:
            adj[idx[0]].append((a, 0.0)); adj[a].append((idx[0], 0.0))
    bones = [b for b in arm.data.bones if b.name != "root"]
    segs = [(b.name, arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local) for b in bones]
    eu = [[_seg_dist(p, a, b)[0] for (_, a, b) in segs] for p in P]
    near = [min(range(len(segs)), key=lambda k: row[k]) for row in eu]
    INF = 1e9
    geo = []
    for k, (n, a, b) in enumerate(segs):
        dist = [INF] * nV
        h = []
        for i in range(nV):
            if near[i] == k and eu[i][k] < seed_r:
                dist[i] = eu[i][k]
                h.append((dist[i], i))
        heapq.heapify(h)
        while h:
            d, i = heapq.heappop(h)
            if d > dist[i] or d > 0.35:
                continue
            for j, w in adj[i]:
                nd = d + w
                if nd < dist[j]:
                    dist[j] = nd
                    heapq.heappush(h, (nd, j))
        geo.append(dist)
    lo.vertex_groups.clear()
    groups = {n: lo.vertex_groups.new(name=n) for n, _, _ in segs}
    lo.vertex_groups.new(name="root")
    buckets = {}
    fallback = 0
    for i in range(nV):
        ds = [geo[k][i] for k in range(len(segs))]
        loose = min(ds) >= INF
        if loose:
            ds = eu[i]; fallback += 1
        else:
            # o braço só pega o que está ligado a ele pela superfície (bolsinhas do cinto ficam no corpo)
            ds = [d if not (segs[k][0].split("_")[0] in TUBE and d >= INF) else INF for k, d in enumerate(ds)]
            ds = [eu[i][k] if d >= INF and segs[k][0].split("_")[0] not in TUBE else d for k, d in enumerate(ds)]
        p = P[i] - arm.matrix_world.translation
        inside = 0.17 < p.z < 0.42 and (p.x / 0.088) ** 2 + ((p.y + 0.03) / 0.085) ** 2 < 1.0
        cand = []
        for k, d in enumerate(ds):
            nm = segs[k][0]
            limb = nm.split("_")[0]
            if limb in TUBE and (eu[i][k] > TUBE[limb] or loose or d >= INF):
                continue                # fora do "tubo" do braço, ou ilha solta: sem influência do braço
            if limb in ("hand", "lowerarm") and p.z < 0.31:
                # cinto/bolsinha debaixo da mão (mais perto da linha do meio do corpo que o osso): fica no corpo
                a_, b_ = segs[k][1] - arm.matrix_world.translation, segs[k][2] - arm.matrix_world.translation
                ab = b_ - a_
                tt = max(0.0, min(1.0, (p - a_).dot(ab) / max(ab.length_squared, 1e-12)))
                cp = a_ + ab * tt
                if abs(p.x) < abs(cp.x) - 0.014:
                    continue
            if inside and limb in ("upperarm", "lowerarm", "hand"):
                d = d * 6.0 + 0.05      # o braço não arrasta a barriga/cinto onde a mão encosta
            cand.append((1.0 / max(d, 0.004) ** power, nm))
        if not cand:
            cand = [(1.0, "pelvis")]
        ws = sorted(cand, reverse=True)[:keep]
        tot = sum(w for w, _ in ws)
        for w, n in ws:
            f = round(w / tot, 3)
            if f > 0.01:
                buckets.setdefault((n, f), []).append(i)
    for (n, f), idx in buckets.items():
        groups[n].add(idx, f, "REPLACE")
    return fallback


def rig_geo(name):
    lo = bpy.data.objects[name]
    off = lo.location.copy()
    old = bpy.data.objects.get(name + "_Armature")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    arm = build_armature(name, off, measure_arms(lo))
    bpy.context.view_layer.update()
    lo.modifiers.clear()
    fb = geodesic_weights(lo, arm)
    lo.parent = arm
    lo.matrix_parent_inverse = arm.matrix_world.inverted()
    mod = lo.modifiers.new("Armature", "ARMATURE"); mod.object = arm
    return fb


TUBE = {"hand": 0.04, "lowerarm": 0.038, "upperarm": 0.04}
ARM_SET = ("hand", "lowerarm")
BODY_SET = ("pelvis", "spine", "chest", "thigh")


def detach_hands(lo):
    """Corta a malha onde mão/antebraço encostam no tronco (mãos na cintura), fecha os furos e separa os pesos.
    Assim a mão sai do quadril sem arrastar o cinto/barriga."""
    names = {g.index: g.name for g in lo.vertex_groups}
    def cls_of(v):
        best = max(v.groups, key=lambda g: g.weight, default=None)
        if not best:
            return 0
        n = names[best.group].split("_")[0]
        return 1 if n in ARM_SET else (2 if n in BODY_SET else 0)
    names_inv = {n: i for i, n in names.items()}
    vcls = [cls_of(v) for v in lo.data.vertices]
    bm = bmesh.new()
    bm.from_mesh(lo.data)
    bm.verts.ensure_lookup_table()
    dl = bm.verts.layers.deform.verify()
    def fcls(f):
        c = [vcls[v.index] for v in f.verts]
        a, b = c.count(1), c.count(2)
        return 1 if a > b and a > 0 else (2 if b > 0 else 0)
    fc = {f.index: fcls(f) for f in bm.faces}
    cut = [e for e in bm.edges if len(e.link_faces) == 2 and {fc[e.link_faces[0].index], fc[e.link_faces[1].index]} == {1, 2}]
    bmesh.ops.split_edges(bm, edges=cut)
    bm.faces.ensure_lookup_table()
    # pesos: lado do braço sem tronco; lado do tronco sem braço
    arm_g = {i for i, n in names.items() if n.split("_")[0] in ARM_SET}
    body_g = {i for i, n in names.items() if n.split("_")[0] in BODY_SET}
    arm_vs, body_vs = set(), set()
    for f in bm.faces:
        k = fcls(f) if f.index not in fc else fc[f.index]
        for v in f.verts:
            (arm_vs if k == 1 else body_vs if k == 2 else set()).add(v)
    hand_of = {}
    for i, n in names.items():
        if n.startswith("hand_"):
            hand_of[n[-1]] = i
    for v, drop in [(v, body_g) for v in arm_vs] + [(v, arm_g) for v in body_vs if v not in arm_vs]:
        d = v[dl]
        for g in list(d.keys()):
            if g in drop:
                del d[g]
        if not d.keys():
            side = "l" if v.co.x > 0 else "r"
            d[hand_of[side] if drop is body_g else names_inv["pelvis"]] = 1.0
    # fecha os furos abertos pelo corte (cada lado vira uma superfície fechada)
    bnd = [e for e in bm.edges if e.is_boundary]
    res = bmesh.ops.holes_fill(bm, edges=bnd, sides=64)
    bm.to_mesh(lo.data)
    bm.free()
    lo.data.update()
    return len(cut), len(res.get("faces", []))

def _flat_rm(name, rough=0.8):
    """Textura RM lisa (G = rugosidade, B = metal 0) para o material PBR da Unreal."""
    p = os.path.join(TEX, "T_%s_RM.png" % name)
    im = bpy.data.images.new("T_%s_RM" % name, 64, 64, alpha=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels = [0.0, rough, 0.0, 1.0] * (64 * 64)
    im.filepath_raw = p; im.file_format = "PNG"; im.save()
    return p


def export(name):
    """FBX do personagem (malha + esqueleto) com o esqueleto na origem."""
    lo = bpy.data.objects[name]; arm = bpy.data.objects[name + "_Armature"]
    off = arm.location.copy()
    arm.location = (0, 0, 0)
    bpy.context.view_layer.update()
    _flat_rm(name)
    fbx = os.path.join(ROOT, "Export", "FBX", "Characters", "SK_%s.fbx" % name)
    os.makedirs(os.path.dirname(fbx), exist_ok=True)
    with bpy.context.temp_override(**_ctx()):
        _select_only([lo, arm], arm)
        bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"}, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_UNITS", add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE",
                                 primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y",
                                 path_mode="AUTO", embed_textures=False)
    arm.location = off
    return fbx


def build_all():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, "Ratazana_Base.blend"))
    out = []
    for n in NAMES:
        fb = rig_geo(n)
        cut = detach_hands(bpy.data.objects[n])
        frag = fix_arm_fragments(bpy.data.objects[n], bpy.data.objects[n + "_Armature"])
        cut = (cut, frag)
        set_game_rest(n)
        out.append((n, fb, cut, export(n)))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "Ratazana_Rigged.blend"))
    return out


def fix_arm_fragments(lo, arm, keep_dist=0.03, weld=0.0006):
    """Ilhas de malha pesadas no braço (mão/antebraço) mas longe do osso da mão = pedaços do cinto/bolsa que
    iriam 'voar' junto com a mão: voltam para o corpo (pelve/coluna)."""
    from collections import deque
    mw = lo.matrix_world
    P = [mw @ v.co for v in lo.data.vertices]
    n = len(P)
    adj = [[] for _ in range(n)]
    for e in lo.data.edges:
        a, b = e.vertices; adj[a].append(b); adj[b].append(a)
    key = {}
    for i, p in enumerate(P):
        key.setdefault((round(p.x / weld), round(p.y / weld), round(p.z / weld)), []).append(i)
    for idx in key.values():
        for a in idx[1:]:
            adj[idx[0]].append(a); adj[a].append(idx[0])
    names = {g.index: g.name for g in lo.vertex_groups}
    def dom(i):
        gs = lo.data.vertices[i].groups
        return names[max(gs, key=lambda g: g.weight).group] if len(gs) else ""
    segs = {}
    for s in ("l", "r"):
        for b in ("hand", "lowerarm"):
            bb = arm.data.bones[b + "_" + s]
            segs[b + "_" + s] = (arm.matrix_world @ bb.head_local, arm.matrix_world @ bb.tail_local)
    seen = [False] * n
    moved = 0
    for s0 in range(n):
        if seen[s0]:
            continue
        comp = []; q = deque([s0]); seen[s0] = True
        while q:
            i = q.popleft(); comp.append(i)
            for j in adj[i]:
                if not seen[j]:
                    seen[j] = True; q.append(j)
        doms = [dom(i) for i in comp]
        armish = [d for d in doms if d.split("_")[0] in ("hand", "lowerarm")]
        if len(armish) < 0.5 * len(comp):
            continue
        if any(d.startswith("upperarm") for d in doms):
            continue        # ligado ao ombro: é o braço de verdade
        cen = sum((P[i] for i in comp), Vector()) / len(comp)
        side = "l" if cen.x - arm.matrix_world.translation.x > 0 else "r"
        dmin = min(_seg_dist(cen, *segs["hand_" + side])[0], _seg_dist(cen, *segs["lowerarm_" + side])[0])
        if dmin <= keep_dist:
            continue
        z = cen.z - arm.matrix_world.translation.z
        target = lo.vertex_groups["spine" if z > 0.27 else "pelvis"]
        for g in list(lo.vertex_groups):
            g.remove(comp)
        target.add(comp, 1.0, "REPLACE")
        moved += len(comp)
    return moved

def measure_arms(lo):
    """Mede o eixo de cada braço pela malha: cortes horizontais, pega a faixa mais lateral (o braço) e usa o centro dela.
    Cotovelo = corte onde o braço vai mais para fora (z 0,30–0,36); pulso = corte em z 0,28; ombro = corte em z 0,38."""
    off = lo.matrix_world.translation
    P = [lo.matrix_world @ v.co - off for v in lo.data.vertices]
    out = {}
    for s, sg in (("l", 1), ("r", -1)):
        def band(z0, w=0.045):
            sl = [p for p in P if z0 - 0.008 <= p.z < z0 + 0.008]
            far = max(sg * p.x for p in sl)
            b = [p for p in sl if sg * p.x > far - w]
            return far, sum(b, Vector()) / len(b)
        best = max((band(z / 100.0)[0], z / 100.0) for z in range(30, 37))
        ez = best[1]; elbow = band(ez)[1]; elbow = Vector((elbow.x, elbow.y, ez))
        wr = band(0.28)[1]; wrist = Vector((wr.x, wr.y, 0.28))
        sh = band(0.38)[1]; shoulder = Vector((sh.x * 0.85, sh.y, 0.375))
        d = (wrist - elbow).normalized()
        tip = wrist + d * 0.045
        out[s] = {"upperarm": (tuple(shoulder), tuple(elbow)), "lowerarm": (tuple(elbow), tuple(wrist)), "hand": (tuple(wrist), tuple(tip))}
    return out