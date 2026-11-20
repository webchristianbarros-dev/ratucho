"""RATAZANA — os ratos ORIGINAIS (Pedrinho, Nina, Juno) refeitos peça por peça, limpos e sem roupa.

Referência: as malhas antigas (Ratazana_Rigged.blend, objetos <Nome>_HI), que eram um "monte de pedaços" com a roupa
grudada e os braços na cintura. Aqui cada peça é reconstruída:
  cabeça  -> esfera de quads "encolhida" sobre o crânio antigo (raios de dentro para fora: pega o rosto e ignora
             laço/óculos/orelhas/bigodes que ficam por fora); mesmo rosto, mesmos olhos, dentes e sobrancelhas
  orelhas -> concha fechada reconstruída pelas duas faces da orelha antiga (frente e costas), espelhada
  corpo   -> novo (metaballs), nas mesmas proporções, com braços soltos em "A" e mãos de 4 dedos
  bigodes, topete, rabo -> novos
  textura -> cabeça e orelhas copiadas (bake) da textura 4K antiga; corpo com pelo nas mesmas cores
Saída: SourceArt/Blender/Characters/RatHQ/<Nome>.blend e Export/FBX/Characters/RatHQ/SK_RatHQ_<Nome>.fbx

Uso (MCP do Blender): exec(open(r".../rat_remake.py", encoding="utf-8").read(), g := {}); g["build_and_export"]("Pedrinho")
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
OLD = os.path.join(ROOT, "Blender", "Characters", "Ratazana_Rigged.blend")
OUT = os.path.join(ROOT, "Blender", "Characters", "RatHQ")
TEX = os.path.join(ROOT, "Textures", "Characters", "RatHQ")
FBX = os.path.join(ROOT, "Export", "FBX", "Characters", "RatHQ")
RATS = ("Pedrinho", "Nina", "Juno")

# por rato: corte do pescoço, centro do crânio, lado da orelha mais completa, proporções do corpo
CFG = {
    "Pedrinho": dict(neck=0.442, center=(0.0, -0.035, 0.565), ear_side=-1, belly=1.0, slim=1.0),
    "Nina":     dict(neck=0.442, center=(0.0, -0.035, 0.565), ear_side=-1, belly=0.92, slim=0.94),
    # o Juno antigo tinha óculos e goggles fundidos no rosto (não há rosto por baixo para copiar):
    # usa a estrutura limpa da cabeça do Pedrinho, recolorida de cinza, + bigodão/sobrancelhas/topete novos
    "Juno":     dict(neck=0.442, center=(0.0, -0.035, 0.565), ear_side=-1, belly=1.12, slim=1.02, geo="Pedrinho"),
}
# rosto do Pedrinho (para o Juno): nariz e olhos medidos na malha antiga
FACE = dict(nose=(0.044, -0.245, 0.523), eyes=((-0.044, 0.569), (0.092, 0.567)))


def _ctx():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    return dict(window=win, area=area, region=next(r for r in area.regions if r.type == "WINDOW"), screen=win.screen)


def _apply_all(ob):
    with bpy.context.temp_override(**_ctx(), object=ob, active_object=ob, selected_objects=[ob]):
        for m in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)


def _new_obj(name, me):
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


# ------------------------------------------------------------------------------------------- referência

def load_ref(name):
    with bpy.data.libraries.load(OLD, link=False) as (fr, to):
        to.objects = [name + "_HI"]
    ref = to.objects[0]
    bpy.context.scene.collection.objects.link(ref)
    ref.location = (0, 0, 0); ref.name = "REF_" + name; ref.hide_render = True
    me = ref.data
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    nr = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3)
    bvh = BVHTree.FromObject(ref, bpy.context.evaluated_depsgraph_get())
    th = np.empty(len(co))
    for i in range(len(co)):                       # espessura: distância até o outro lado (orelha/bigode = fino)
        p = Vector(co[i]); n = Vector(nr[i])
        h = bvh.ray_cast(p - n * 0.0005, -n, 0.5)
        th[i] = h[3] if h[0] is not None else 0.5
    return ref, co, th


def _subset(ref, keep, name):
    bm = bmesh.new(); bm.from_mesh(ref.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not keep[v.index]], context="VERTS")
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = _new_obj(name, me); ob.hide_render = True
    return ob


def _quad_sphere(cuts=71):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    bm.verts.ensure_lookup_table()
    return bm


# ------------------------------------------------------------------------------------------- cabeça

def make_head(name, ref, co, th):
    c = CFG[name]
    raw = _subset(ref, (co[:, 2] > c["neck"]) & (th > 0.03), name + "_HeadRaw")
    bvh = BVHTree.FromObject(raw, bpy.context.evaluated_depsgraph_get())
    C = Vector(c["center"])
    bm = _quad_sphere()
    D = np.array([v.co.normalized()[:] for v in bm.verts]); N = len(D)
    nb = [np.array([e.other_vert(v).index for e in v.link_edges]) for v in bm.verts]
    R = np.full(N, np.nan)
    for i in range(N):                             # de dentro para fora: a 1ª superfície é a pele do crânio
        d = Vector(D[i]); h = bvh.ray_cast(C + d * 0.004, d, 0.45)
        if h[0] is not None:
            R[i] = h[3] + 0.004

    def fill(R, iters=300):
        miss = ~np.isfinite(R); X = np.where(miss, np.nanmedian(R), R); idx = np.where(miss)[0]
        for _ in range(iters):
            X[idx] = np.array([X[nb[i]].mean() for i in idx])
        return X

    def smooth(X, iters):
        for _ in range(iters):
            X = 0.5 * X + 0.5 * np.array([X[nb[i]].mean() for i in range(N)])
        return X
    # nas laterais e no topo: tira os "espinhos" (raios que passaram pelo furo da orelha / topete)
    zone = ((np.abs(D[:, 0]) > 0.3) | (D[:, 2] > 0.45)) & (D[:, 1] > -0.45)
    for _ in range(4):
        Rs = smooth(fill(R), 60)
        bad = zone & np.isfinite(R) & (R > Rs + 0.006)
        R[bad] = np.nan
    X = fill(R, 500)
    X = np.where(zone & ~np.isfinite(R), smooth(X, 3), X)
    for i, v in enumerate(bm.verts):
        v.co = C + Vector(D[i]) * X[i]
    me = bpy.data.meshes.new(name + "_Head"); bm.to_mesh(me); bm.free()
    bpy.data.objects.remove(raw, do_unlink=True)
    ob = _new_obj(name + "_Head", me)
    dec = ob.modifiers.new("Dec", "DECIMATE"); dec.ratio = 0.6
    _apply_all(ob)
    return ob


# ------------------------------------------------------------------------------------------- orelhas

def make_ears(name, ref, co, th):
    c = CFG[name]
    keep = (co[:, 2] > 0.47) & (th < 0.06) & (np.abs(co[:, 0]) > 0.095) & (co[:, 1] > -0.12)
    raw = _subset(ref, keep, name + "_EarsRaw")
    bvh = BVHTree.FromObject(raw, bpy.context.evaluated_depsgraph_get())
    P = co[keep]; side = c["ear_side"]
    Q = P[P[:, 0] * side > 0.0]
    cen = Q.mean(0); _, _, Vt = np.linalg.svd(Q - cen, full_matrices=False)
    n, a, b = Vt[2], Vt[0], Vt[1]
    if n[1] > 0:
        n = -n
    uv = (Q - cen) @ np.stack([a, b]).T
    step = 0.0018
    umin, vmin = uv.min(0) - 0.006; umax, vmax = uv.max(0) + 0.006
    nu = int((umax - umin) / step) + 1; nv = int((vmax - vmin) / step) + 1
    F = {}; B = {}
    for i in range(nu):
        for j in range(nv):
            p = cen + a * (umin + i * step) + b * (vmin + j * step)
            hf = bvh.ray_cast(Vector(p + n * 0.2), Vector(-n), 0.4)
            hb = bvh.ray_cast(Vector(p - n * 0.2), Vector(n), 0.4)
            if hf[0] is not None and hb[0] is not None:
                f = np.array(hf[0]); k = np.array(hb[0]); t = np.dot(f - k, n)
                if 0.001 < t < 0.06:
                    F[i, j] = f; B[i, j] = k
    # maior região contínua
    from collections import deque
    best = set(); seen = set()
    for s in F:
        if s in seen:
            continue
        comp = {s}; q = deque([s]); seen.add(s)
        while q:
            x, y = q.popleft()
            for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                t = (x + d[0], y + d[1])
                if t in F and t not in seen:
                    seen.add(t); comp.add(t); q.append(t)
        if len(comp) > len(best):
            best = comp
    bm = bmesh.new(); fv = {}; bv = {}
    for k in best:
        fv[k] = bm.verts.new(F[k]); bv[k] = bm.verts.new(B[k])
    for i in range(nu - 1):
        for j in range(nv - 1):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if all(k in fv for k in q):
                bm.faces.new([fv[k] for k in q]); bm.faces.new([bv[k] for k in reversed(q)])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    inv = {v: k for k, v in fv.items()}
    for e in [e for e in bm.edges if e.is_boundary]:
        v0, v1 = e.verts
        if v0 in inv and v1 in inv and bv[inv[v0]].is_valid and bv[inv[v1]].is_valid:
            try:
                bm.faces.new([v1, v0, bv[inv[v0]], bv[inv[v1]]])
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rim = set()
    for f in bm.faces:
        if abs(f.normal.dot(Vector(n))) < 0.5:
            rim.update(v.index for v in f.verts)
    bm.verts.ensure_lookup_table()
    for _ in range(2):
        rim |= {e.other_vert(bm.verts[i]).index for i in list(rim) for e in bm.verts[i].link_edges}
    me = bpy.data.meshes.new(name + "_Ear"); bm.to_mesh(me); bm.free()
    bpy.data.objects.remove(raw, do_unlink=True)
    ear = _new_obj(name + "_Ear_" + ("L" if side > 0 else "R"), me)
    vg = ear.vertex_groups.new(name="rim"); vg.add(list(rim), 1.0, "REPLACE")
    sm = ear.modifiers.new("rs", "SMOOTH"); sm.vertex_group = "rim"; sm.iterations = 25; sm.factor = 0.8
    sm2 = ear.modifiers.new("all", "CORRECTIVE_SMOOTH"); sm2.iterations = 4; sm2.use_only_smooth = True
    _apply_all(ear)
    dec = ear.modifiers.new("d", "DECIMATE"); dec.ratio = 0.25
    _apply_all(ear)
    ear.vertex_groups.clear()
    # a outra orelha: espelho (a UV/textura vem do bake, então o espelho também recebe a cor certa)
    other = ear.copy(); other.data = ear.data.copy(); bpy.context.scene.collection.objects.link(other)
    other.name = name + "_Ear_" + ("R" if side > 0 else "L")
    for v in other.data.vertices:
        v.co.x = -v.co.x
    other.data.flip_normals()
    return [ear, other], cen


# ------------------------------------------------------------------------------------------- corpo novo

def joints(name):
    """Juntas do esqueleto no corpo novo (mesmos nomes de ossos do jogo)."""
    J = {
        "root": ((0, 0, 0), (0, 0.08, 0)),
        "pelvis": ((0, 0.0, 0.15), (0, -0.01, 0.24)),
        "spine": ((0, -0.01, 0.24), (0, -0.02, 0.32)),
        "chest": ((0, -0.02, 0.32), (0, -0.03, 0.42)),
        "head": ((0, -0.03, 0.42), (0, -0.03, 0.66)),
    }
    ft = math.radians(FOOT_YAW)
    toe = (ANK[0] + math.sin(ft) * 0.12, ANK[1] - math.cos(ft) * 0.12, 0.012)
    hand_end = tuple(Vector(WRIST) + (Vector(WRIST) - Vector(ELBOW)).normalized() * 0.05)
    for s, sd in (("l", 1), ("r", -1)):
        M = lambda p: (p[0] * sd, p[1], p[2])
        J["ear_" + s] = (M((0.12, 0.02, 0.6)), M((0.2, 0.04, 0.7)))
        J["upperarm_" + s] = (M(SHOULDER), M(ELBOW))
        J["lowerarm_" + s] = (M(ELBOW), M(WRIST))
        J["hand_" + s] = (M(WRIST), M(hand_end))
        J["thigh_" + s] = (M(HIP), M(KNEE))
        J["calf_" + s] = (M(KNEE), M(ANK))
        J["foot_" + s] = (M(ANK), M(toe))
    for i in range(5):
        J["tail_%02d" % (i + 1)] = (TAIL_PTS[i], TAIL_PTS[i + 1])
    return J


SHOULDER, ELBOW, WRIST = (0.068, -0.04, 0.39), (0.12, -0.045, 0.315), (0.152, -0.062, 0.248)
HIP, KNEE, ANK = (0.048, -0.035, 0.175), (0.05, -0.055, 0.095), (0.055, -0.035, 0.035)
FOOT_YAW = 40.0
# rabo como o original: sai baixo, vai para o lado e enrola para cima
TAIL_PTS = [(0, 0.06, 0.11), (-0.04, 0.13, 0.07), (-0.12, 0.17, 0.045), (-0.21, 0.13, 0.06), (-0.25, 0.05, 0.12), (-0.22, 0.0, 0.2)]


def make_body(name):
    c = CFG[name]; Bf, Sl = c["belly"], c["slim"]
    mb = bpy.data.metaballs.new(name + "_MB"); mb.resolution = 0.005; mb.render_resolution = 0.005; mb.threshold = 0.6
    ob = bpy.data.objects.new(name + "_MB", mb); bpy.context.scene.collection.objects.link(ob)

    def el(co, r, s=(1, 1, 1), stiff=2.0, mirror=False, k=1.55, rot=None):
        for sx in ((1, -1) if mirror and abs(co[0]) > 1e-4 else (1,)):
            e = mb.elements.new(type="ELLIPSOID")
            e.co = (co[0] * sx, co[1], co[2]); e.radius = r * k; e.stiffness = stiff
            e.size_x, e.size_y, e.size_z = s
            if rot:
                e.rotation = Quaternion((0, 0, 1), rot * sx)

    def limb(a, b, r0, r1, n=6):
        for i in range(n + 1):
            t = i / n
            el([a[j] + (b[j] - a[j]) * t for j in range(3)], r0 + (r1 - r0) * t, mirror=True, k=1.4)

    # corpo pequeno e em pera (a cabeça é a estrela), como nos ratos originais
    el((0, -0.035, 0.435), 0.06 * Sl, (1.05, 1.0, 1.0))                          # pescoço (entra na cabeça)
    el((0, -0.04, 0.365), 0.082 * Sl, (1.0, 1.05, 1.05))                         # peito
    el((0, -0.05, 0.27), 0.098 * Bf, (0.95, 1.08, 1.05))                         # barriga
    el((0, -0.03, 0.19), 0.09 * Bf, (1.0, 1.05, 0.85))                       # quadril
    # pernas curtas e juntas, coxas fortes; pés grandes abertos para fora
    ft = math.radians(FOOT_YAW)
    el((HIP[0], -0.05, 0.13), 0.052, (1.05, 1.35, 1.1), mirror=True)        # coxas
    limb(KNEE, ANK, 0.03, 0.025)                                              # canelas
    fd = Vector((math.sin(ft), -math.cos(ft), 0))
    fc = Vector(ANK) + fd * 0.06; fc.z = 0.02
    el(tuple(fc), 0.035, (1.0, 2.6, 0.85), 2.6, mirror=True, rot=-ft)         # pé
    side = Vector((math.cos(ft), math.sin(ft), 0))
    for k in (-1.5, -0.5, 0.5, 1.5):                                           # dedinhos
        t = fc + fd * 0.058 + side * (0.012 * k); t.z = 0.017
        el(tuple(t), 0.0145, (1, 1.2, 0.85), 2.0, mirror=True)
    # braços soltos em "A", finos, mãos de 4 dedos
    limb(SHOULDER, ELBOW, 0.026 * Sl, 0.022 * Sl)
    limb(ELBOW, WRIST, 0.022 * Sl, 0.019 * Sl)
    hd = (Vector(WRIST) - Vector(ELBOW)).normalized()
    hc = Vector(WRIST) + hd * 0.018
    el(tuple(hc), 0.028, (0.85, 1.0, 1.0), 2.6, mirror=True)                   # palma
    across = Vector((hd.z, 0, -hd.x)).normalized()                             # atravessa a palma (frente/trás do dedo)
    for k in (-1.5, -0.5, 0.5, 1.5):
        b0 = hc + Vector((0, -0.0075 * k, 0)) + hd * 0.014
        b1 = b0 + hd * 0.017 + Vector((0, -0.003 * k, 0))
        limb(tuple(b0), tuple(b1), 0.0102, 0.0092, n=3)
    el(tuple(hc + Vector((-0.006, -0.022, 0.006))), 0.0105, (1, 1, 1.2), 3.0, mirror=True)       # polegar
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); bpy.data.objects.remove(ob, do_unlink=True)
    body = _new_obj(name + "_Body", me)
    rm = body.modifiers.new("Remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.0035
    sm = body.modifiers.new("Smooth", "CORRECTIVE_SMOOTH"); sm.iterations = 6; sm.use_only_smooth = True
    _apply_all(body)
    dec = body.modifiers.new("Dec", "DECIMATE"); dec.ratio = min(1.0, 22000 / max(1, len(body.data.polygons)))
    _apply_all(body)
    return body


def make_tail(name):
    cu = bpy.data.curves.new(name + "_Tail", "CURVE"); cu.dimensions = "3D"
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(TAIL_PTS) - 1)
    for i, (bp, p) in enumerate(zip(sp.bezier_points, TAIL_PTS)):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.radius = 1.35 * (1.0 - i / len(TAIL_PTS)) + 0.2
    cu.bevel_depth = 0.017; cu.bevel_resolution = 5; cu.resolution_u = 18; cu.use_fill_caps = True
    ob = bpy.data.objects.new(name + "_TailC", cu); bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); bpy.data.objects.remove(ob, do_unlink=True)
    return _new_obj(name + "_Tail", me)


def make_whiskers(name, head):
    """Bigodes novos: 3 de cada lado, saindo da lateral do focinho, finos e afilados."""
    bvh = BVHTree.FromObject(head, bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    for sd in (1, -1):
        for dz, ang, ln in ((0.012, 10, 0.2), (0.0, -2, 0.22), (-0.012, -14, 0.19)):
            o = Vector((0.08 * sd, -0.2, 0.495 + dz))
            h = bvh.ray_cast(o, Vector((-sd, 0, 0)), 0.2)
            start = (h[0] if h[0] is not None else Vector((0.045 * sd, -0.2, 0.495 + dz))) + Vector((-0.004 * sd, 0, 0))
            d = Vector((math.cos(math.radians(ang)) * sd, 0.22, math.sin(math.radians(ang)))).normalized()
            prev = None
            for i in range(11):
                t = i / 10
                cpt = start + d * (ln * t) + Vector((0, 0, -0.018 * t * t))
                ring = []
                for j in range(5):
                    a = j * 2 * math.pi / 5; r = 0.0026 * (1 - 0.8 * t)
                    ring.append(bm.verts.new(cpt + Vector((0, math.cos(a) * r, math.sin(a) * r))))
                if prev:
                    for j in range(5):
                        bm.faces.new((prev[j], prev[(j + 1) % 5], ring[(j + 1) % 5], ring[j]))
                prev = ring
    me = bpy.data.meshes.new(name + "_Whiskers"); bm.to_mesh(me); bm.free()
    return _new_obj(name + "_Whiskers", me)


def _ref_image(ref, key):
    mat = ref.data.materials[0]
    return next(n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and key in n.image.name)


def sample_ref(ref, origin, direction, spread=0.012, n=24):
    """Cor média (sRGB) da textura antiga onde o raio bate (com pequenas variações em volta)."""
    img = _ref_image(ref, "basecolor"); W, H = img.size
    px = np.asarray(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
    bvh = BVHTree.FromObject(ref, bpy.context.evaluated_depsgraph_get())
    me = ref.data; uvl = me.uv_layers.active.data
    rng = np.random.default_rng(1); acc = []
    from mathutils.geometry import barycentric_transform
    for _ in range(n):
        o = Vector(origin) + Vector(rng.normal(0, spread, 3))
        h = bvh.ray_cast(o, Vector(direction).normalized(), 2.0)
        if h[0] is None:
            continue
        poly = me.polygons[h[2]]
        vs = [me.vertices[i].co for i in poly.vertices[:3]]
        uvs = [Vector((*uvl[li].uv, 0)) for li in poly.loop_indices[:3]]
        uv = barycentric_transform(h[0], *vs, *uvs)
        x = int(min(W - 1, max(0, uv.x * W))); y = int(min(H - 1, max(0, uv.y * H)))
        acc.append(px[y, x, :3])
    return tuple(float(v) for v in np.median(np.array(acc), axis=0)) if acc else (0.5, 0.4, 0.3)


def ref_palette(ref):
    return {
        "fur": sample_ref(ref, (0.0, 0.5, 0.6), (0, -1, 0)),             # nuca
        "fur2": sample_ref(ref, (0.5, -0.06, 0.12), (-1, 0, 0)),         # coxa por fora
        "belly": sample_ref(ref, (0.0, -0.5, 0.17), (0, 1, 0), 0.008),   # barriga abaixo do cinto
        "skin": sample_ref(ref, (0.13, -0.16, 0.4), (0, 0, -1), 0.006),  # dorso do pé
    }


def make_tuft(name, head):
    """Topete: mechas finas e afiladas no alto da cabeça."""
    bvh = BVHTree.FromObject(head, bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    for k, (x, y, lean, ln) in enumerate(((-0.014, -0.07, -0.45, 0.028), (0.002, -0.062, 0.05, 0.034), (0.017, -0.066, 0.5, 0.027))):
        h = bvh.ray_cast(Vector((x, y, 0.9)), Vector((0, 0, -1)), 0.5)
        if h[0] is None:
            continue
        base = h[0] - Vector((0, 0, 0.004)); d = Vector((lean, -0.8, 1.0)).normalized()
        prev = None
        for i in range(7):
            t = i / 6; w = 0.011 * (1 - t) ** 0.8 + 0.0005
            cpt = base + d * (ln * t) + Vector((0, -0.014 * t * t, -0.006 * t * t))
            ring = [bm.verts.new(cpt + Vector((math.cos(a) * w, math.sin(a) * w * 0.45, 0))) for a in (0, 2.094, 4.189)]
            if prev:
                for j in range(3):
                    bm.faces.new((prev[j], prev[(j + 1) % 3], ring[(j + 1) % 3], ring[j]))
            prev = ring
    me = bpy.data.meshes.new(name + "_Tuft"); bm.to_mesh(me); bm.free()
    return _new_obj(name + "_Tuft", me)


# ------------------------------------------------------------------------------------------- pintura, UV e textura

def _lin(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c[:3])


def _sm(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ajustes de cor por rato (multiplicam o que veio da textura antiga)
TINT = {"Pedrinho": dict(belly=(0.93, 0.73, 0.53), skin=(0.86, 0.54, 0.45), whisker=(0.42, 0.28, 0.16)),
        "Nina": dict(belly=(0.96, 0.86, 0.72), skin=(0.9, 0.58, 0.52), whisker=(0.5, 0.36, 0.24)),
        "Juno": dict(belly=(0.8, 0.72, 0.66), skin=(0.84, 0.56, 0.5), whisker=(0.86, 0.84, 0.8))}


def _attrs(ob, col, fur, src):
    me = ob.data; n = len(me.vertices)
    for nm, data in (("Col", col), ("Fur", fur), ("Src", src)):
        a = me.color_attributes.get(nm) or me.color_attributes.new(nm, "FLOAT_COLOR", "POINT")
        arr = np.ones((n, 4), np.float32)
        d = np.asarray(data, np.float32)
        if d.ndim == 1 and d.shape[0] == n:
            arr[:, :3] = d[:, None]
        elif d.ndim == 1:
            arr[:, :3] = d[None, :3]
        else:
            arr[:, :3] = d[:, :3]
        a.data.foreach_set("color", arr.ravel())


def paint(name, parts, pal):
    t = TINT[name]
    fur = np.array(_lin(pal["fur"])); fur2 = np.array(_lin(pal["fur2"]))
    belly = np.array(_lin(t["belly"])); skin = np.array(_lin(t["skin"])); wh = np.array(_lin(t["whisker"]))
    body = parts["body"]; me = body.data; n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    nr = np.empty(n * 3); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]; ax = np.abs(x)
    fb = _sm(0.1, 0.6, -nr[:, 1]) * _sm(0.085, 0.045, ax) * _sm(0.1, 0.16, z) * _sm(0.45, 0.38, z)    # barriga clara
    back = _sm(0.2, 0.8, nr[:, 1]) * _sm(0.12, 0.2, z)                                                 # costas um pouco mais escuras
    col = fur[None] * (1 - fb[:, None]) + belly[None] * fb[:, None]
    col = col * (1 - 0.35 * back[:, None]) + fur2[None] * (0.35 * back[:, None])
    feet = _sm(0.055, 0.035, z) * _sm(0.03, 0.06, ax)                                                  # pés: pele
    col = col * (1 - feet[:, None]) + skin[None] * feet[:, None]
    hands = _sm(WRIST[2] + 0.005, WRIST[2] - 0.015, z) * _sm(WRIST[0] - 0.03, WRIST[0] - 0.005, ax)    # mãos: pelo mais claro
    col = col * (1 - 0.5 * hands[:, None]) + (belly[None] * 0.95) * (0.5 * hands[:, None])
    furm = 1.0 - 0.8 * feet - 0.3 * hands
    _attrs(body, col, furm, np.zeros(n))
    # Src: R = copiar da textura antiga, G = do lado espelhado (a 2ª orelha é o espelho da 1ª)
    for o, mir in ((parts["head"], 0.0), (parts["ears"][0], 0.0), (parts["ears"][1], 1.0)):
        nv = len(o.data.vertices); s = np.zeros((nv, 3)); s[:, 0] = 1.0; s[:, 1] = mir
        _attrs(o, fur, np.ones(nv), s)
    _attrs(parts["tail"], skin * 0.95, np.zeros(len(parts["tail"].data.vertices)), np.zeros(len(parts["tail"].data.vertices)))
    if parts.get("whiskers"):
        _attrs(parts["whiskers"], wh, np.zeros(len(parts["whiskers"].data.vertices)), np.zeros(len(parts["whiskers"].data.vertices)))
    if parts.get("tuft"):
        _attrs(parts["tuft"], fur * 0.92, np.ones(len(parts["tuft"].data.vertices)), np.zeros(len(parts["tuft"].data.vertices)))
    for o, c, fm in parts.get("extra", []):
        nv = len(o.data.vertices)
        _attrs(o, np.array(_lin(c)), np.full(nv, fm), np.zeros(nv))


def assemble(name, parts):
    """Junta tudo num objeto, UV automática com a cabeça e as orelhas maiores na textura (rosto nítido)."""
    objs = [parts["body"], parts["head"], *parts["ears"], parts["tail"]] + ([parts["whiskers"]] if parts.get("whiskers") else [])
    objs += [parts["tuft"]] if parts.get("tuft") else []
    objs += [o for o, _, _ in parts.get("extra", [])]
    with bpy.context.temp_override(**_ctx(), active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
        bpy.ops.object.join()
    ob = objs[0]; ob.name = name; ob.data.name = name
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    with bpy.context.temp_override(**_ctx()):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0.003)
        bpy.ops.object.mode_set(mode="OBJECT")
    # cabeça/orelhas com o dobro da resolução: escala as ilhas de UV delas antes de reempacotar
    me = ob.data; src = me.color_attributes["Src"]
    s = np.empty(len(me.vertices) * 4); src.data.foreach_get("color", s); s = s.reshape(-1, 4)[:, 0]
    uv = me.uv_layers.active.data
    co = np.empty(len(uv) * 2); uv.foreach_get("uv", co); co = co.reshape(-1, 2)
    li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li)
    big = s[li] > 0.5
    co[big] *= 2.2
    uv.foreach_set("uv", co.ravel())
    with bpy.context.temp_override(**_ctx()):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        try:
            bpy.ops.uv.pack_islands(rotate=True, margin=0.003)
        except TypeError:
            bpy.ops.uv.pack_islands(margin=0.003)
        bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def _bake(ob, kind, selected=None, extrusion=0.012, dist=0.04):
    sc = bpy.context.scene; bk = sc.render.bake
    bk.use_selected_to_active = selected is not None; bk.margin = 10; bk.target = "IMAGE_TEXTURES"
    if selected is not None:
        bk.cage_extrusion = extrusion; bk.max_ray_distance = dist
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    if selected is not None:
        selected.hide_set(False); selected.hide_render = False; selected.select_set(True)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    with bpy.context.temp_override(**_ctx()):
        bpy.ops.object.bake(type=kind)
    if selected is not None:
        selected.hide_render = True


def bake_textures(ob, ref, name, size=2048, post=None):
    """D/N/RM: cabeça e orelhas copiadas da textura 4K antiga (bake de superfície a superfície);
    corpo, rabo, bigodes e topete com pelo procedural nas cores do rato. Junta pela máscara "Src"."""
    os.makedirs(TEX, exist_ok=True)
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 4
    try:
        sc.cycles.device = "GPU"
    except Exception:
        pass
    # --- material de bake do rato novo
    mat = bpy.data.materials.new("M_Bake_" + name); mat.use_nodes = True; nt = mat.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    col = nt.nodes.new("ShaderNodeAttribute"); col.attribute_name = "Col"
    furm = nt.nodes.new("ShaderNodeAttribute"); furm.attribute_name = "Fur"
    srcm = nt.nodes.new("ShaderNodeAttribute"); srcm.attribute_name = "Src"
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # fios de pelo (ruído fino esticado na vertical) + tufos (voronoi), como o pelo pintado da cabeça
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (300.0, 300.0, 28.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 1.0; noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.55
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    mp2 = nt.nodes.new("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (1.0, 1.0, 0.45)
    nt.links.new(tc.outputs["Object"], mp2.inputs["Vector"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 40.0
    nt.links.new(mp2.outputs["Vector"], vor.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.32; mr.inputs["From Max"].default_value = 0.68
    mr.inputs["To Min"].default_value = 0.66; mr.inputs["To Max"].default_value = 1.26
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    mrc = nt.nodes.new("ShaderNodeMapRange"); mrc.inputs["To Min"].default_value = 1.08; mrc.inputs["To Max"].default_value = 0.82
    nt.links.new(vor.outputs["Distance"], mrc.inputs["Value"])
    furv = nt.nodes.new("ShaderNodeMath"); furv.operation = "MULTIPLY"
    nt.links.new(mr.outputs["Result"], furv.inputs[0]); nt.links.new(mrc.outputs["Result"], furv.inputs[1])
    sepf = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(furm.outputs["Color"], sepf.inputs["Color"])
    lerp = nt.nodes.new("ShaderNodeMix"); lerp.data_type = "FLOAT"; lerp.inputs[2].default_value = 1.0
    nt.links.new(sepf.outputs[0], lerp.inputs["Factor"]); nt.links.new(furv.outputs[0], lerp.inputs[3])
    mul = nt.nodes.new("ShaderNodeVectorMath"); mul.operation = "SCALE"
    nt.links.new(col.outputs["Color"], mul.inputs[0]); nt.links.new(lerp.outputs[0], mul.inputs["Scale"])
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.4; bump.inputs["Distance"].default_value = 0.002
    bm_ = nt.nodes.new("ShaderNodeMath"); bm_.operation = "MULTIPLY"
    nt.links.new(noise.outputs["Fac"], bm_.inputs[0]); nt.links.new(sepf.outputs[0], bm_.inputs[1])
    nt.links.new(bm_.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    rough = nt.nodes.new("ShaderNodeMapRange"); rough.inputs["To Min"].default_value = 0.45; rough.inputs["To Max"].default_value = 0.85
    nt.links.new(sepf.outputs[0], rough.inputs["Value"])
    rmc = nt.nodes.new("ShaderNodeCombineColor"); rmc.inputs[0].default_value = 1.0
    nt.links.new(rough.outputs["Result"], rmc.inputs[1])
    img = nt.nodes.new("ShaderNodeTexImage")
    ob.data.materials.clear(); ob.data.materials.append(mat)
    # --- materiais da referência: cor, rugosidade (canal G do rm) e normal
    rmat = ref.data.materials[0]; rt = rmat.node_tree
    rbsdf = next(nd for nd in rt.nodes if nd.type == "BSDF_PRINCIPLED"); rout = next(nd for nd in rt.nodes if nd.type == "OUTPUT_MATERIAL")
    rem = rt.nodes.new("ShaderNodeEmission")
    rbase = next(nd for nd in rt.nodes if nd.type == "TEX_IMAGE" and "basecolor" in nd.image.name)
    rrm = next(nd for nd in rt.nodes if nd.type == "TEX_IMAGE" and "_rm" in nd.image.name)
    rsep = rt.nodes.new("ShaderNodeSeparateColor"); nt_r = rt.links
    nt_r.new(rrm.outputs["Color"], rsep.inputs["Color"])
    rcomb = rt.nodes.new("ShaderNodeCombineColor"); rcomb.inputs[0].default_value = 1.0
    nt_r.new(rsep.outputs[1], rcomb.inputs[1])

    def set_out(tree, sock, node_out):
        for l in list(node_out.inputs["Surface"].links):
            tree.links.remove(l)
        tree.links.new(sock, node_out.inputs["Surface"])

    def new_img(tag, data=False):
        im = bpy.data.images.new("T_%s_%s" % (name, tag), size, size, alpha=False, float_buffer=data)
        if data:
            im.colorspace_settings.name = "Non-Color"
        img.image = im; nt.nodes.active = img
        return im

    def arr(im):
        return np.asarray(im.pixels[:], np.float32).reshape(size, size, 4)

    # a referência espelhada (para a 2ª orelha, que é o espelho da 1ª)
    refm = ref.copy(); refm.name = ref.name + "_Mirror"; bpy.context.scene.collection.objects.link(refm)
    refm.scale.x = -1.0; refm.hide_render = True
    bpy.context.view_layer.update()

    def from_ref(tag, kind, data):
        a = new_img(tag, data); _bake(ob, kind, ref); A = arr(a)
        b = new_img(tag + "m", data); _bake(ob, kind, refm); B = arr(b)
        return A * (1 - G) + B * G

    # máscara (R = copiar da referência, G = lado espelhado)
    set_out(nt, em.outputs[0], out); nt.links.new(srcm.outputs["Color"], em.inputs["Color"])
    mask = new_img("mask", True); _bake(ob, "EMIT"); MK = arr(mask); M = MK[:, :, :1]; G = MK[:, :, 1:2]
    # sombra de contato (AO) só nas partes procedurais
    sc.cycles.samples = 48
    ao = new_img("ao", True); _bake(ob, "AO"); sc.cycles.samples = 4
    AO = 0.5 + 0.5 * np.clip((arr(ao)[:, :, :1] - 0.25) / 0.75, 0, 1)
    # cor
    nt.links.new(mul.outputs[0], em.inputs["Color"]); dP = new_img("dP"); _bake(ob, "EMIT")
    set_out(rt, rem.outputs[0], rout); nt_r.new(rbase.outputs["Color"], rem.inputs["Color"])
    DP = arr(dP); DP[:, :, :3] *= AO
    D = from_ref("dR", "EMIT", False) * M + DP * (1 - M)
    # normal
    set_out(nt, bsdf.outputs[0], out); nP = new_img("nP", True); _bake(ob, "NORMAL")
    set_out(rt, rbsdf.outputs[0], rout)
    Nn = from_ref("nR", "NORMAL", True) * M + arr(nP) * (1 - M)
    # rugosidade (G)
    set_out(nt, em.outputs[0], out); nt.links.new(rmc.outputs["Color"], em.inputs["Color"]); rP = new_img("rP", True); _bake(ob, "EMIT")
    set_out(rt, rem.outputs[0], rout); nt_r.new(rcomb.outputs["Color"], rem.inputs["Color"])
    RM = from_ref("rR", "EMIT", True) * M + arr(rP) * (1 - M); RM[:, :, 0] = 1.0; RM[:, :, 2] = 0.0
    set_out(rt, rbsdf.outputs[0], rout)
    bpy.data.objects.remove(refm, do_unlink=True)
    if post:
        # posição de cada pixel (coordenada do objeto) para o retoque por região
        pos = nt.nodes.new("ShaderNodeTexCoord")
        set_out(nt, em.outputs[0], out); nt.links.new(pos.outputs["Object"], em.inputs["Color"])
        pim = new_img("pos", True); _bake(ob, "EMIT"); POS = arr(pim)[:, :, :3]
        D = post(D, POS, M)
    outs = {}
    for kind, data, A in (("D", False, D), ("N", True, Nn), ("RM", True, RM)):
        im = bpy.data.images.new("T_RatHQ_%s_%s" % (name, kind), size, size, alpha=False, float_buffer=data)
        if data:
            im.colorspace_settings.name = "Non-Color"
        A = A.copy(); A[:, :, 3] = 1.0
        im.pixels.foreach_set(A.ravel())
        p = os.path.join(TEX, "T_RatHQ_%s_%s.png" % (name, kind)); im.filepath_raw = p; im.file_format = "PNG"; im.save()
        outs[kind] = im
    for t in ("mask", "ao", "pos", "dP", "dR", "dRm", "nP", "nR", "nRm", "rP", "rR", "rRm"):
        im = bpy.data.images.get("T_%s_%s" % (name, t))
        if im:
            bpy.data.images.remove(im)
    view = bpy.data.materials.new("M_RatHQ_" + name); view.use_nodes = True; vt = view.node_tree
    pb = next(nd for nd in vt.nodes if nd.type == "BSDF_PRINCIPLED")
    td = vt.nodes.new("ShaderNodeTexImage"); td.image = outs["D"]; vt.links.new(td.outputs["Color"], pb.inputs["Base Color"])
    tn = vt.nodes.new("ShaderNodeTexImage"); tn.image = outs["N"]
    nm = vt.nodes.new("ShaderNodeNormalMap"); vt.links.new(tn.outputs["Color"], nm.inputs["Color"]); vt.links.new(nm.outputs["Normal"], pb.inputs["Normal"])
    tr = vt.nodes.new("ShaderNodeTexImage"); tr.image = outs["RM"]
    sp = vt.nodes.new("ShaderNodeSeparateColor"); vt.links.new(tr.outputs["Color"], sp.inputs["Color"]); vt.links.new(sp.outputs[1], pb.inputs["Roughness"])
    ob.data.materials.clear(); ob.data.materials.append(view)
    return outs

# ------------------------------------------------------------------------------------------- retoques por rato

def _hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.max(rgb, -1); mn = np.min(rgb, -1); d = mx - mn + 1e-6
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60.0
    s = np.where(mx > 1e-6, (mx - mn) / (mx + 1e-6), 0.0)
    return h, s, mx


def _fill(D, hole, iters=60):
    """Preenche os pixels marcados com a média dos vizinhos (difusão), em cada canal."""
    X = D.copy(); known = ~hole
    for _ in range(iters):
        acc = np.zeros_like(X); cnt = np.zeros(X.shape[:2] + (1,), np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
            sh = np.roll(np.roll(X, dy, 0), dx, 1); kn = np.roll(np.roll(known, dy, 0), dx, 1)[..., None]
            acc += sh * kn; cnt += kn
        upd = hole & (cnt[..., 0] > 0)
        X[upd] = acc[upd] / cnt[upd]
        known = known | upd
    return X


def magenta_mask(name, ref, head):
    """Vértices da cabeça cuja cor na textura antiga é o rosa do laço."""
    img = _ref_image(ref, "basecolor"); W, H = img.size
    px = np.asarray(img.pixels[:], np.float32).reshape(H, W, 4)
    bvh = BVHTree.FromObject(ref, bpy.context.evaluated_depsgraph_get())
    me = ref.data; uvl = me.uv_layers.active.data
    from mathutils.geometry import barycentric_transform
    out = np.zeros(len(head.data.vertices), bool)
    for v in head.data.vertices:
        if v.co.z < 0.6:
            continue
        loc, nrm, idx, dist = bvh.find_nearest(v.co)
        if idx is None:
            continue
        poly = me.polygons[idx]; vs = [me.vertices[i].co for i in poly.vertices[:3]]
        uvs = [Vector((*uvl[li].uv, 0)) for li in poly.loop_indices[:3]]
        uv = barycentric_transform(loc, *vs, *uvs)
        c = px[int(min(H - 1, max(0, uv.y * H))), int(min(W - 1, max(0, uv.x * W))), :3]
        h, s, val = _hsv(c[None])
        out[v.index] = bool(s[0] > 0.4 and (h[0] > 290 or h[0] < 5) and val[0] > 0.3)
    return out


def smooth_region(ob, mask, rings=3, iters=30):
    """Alisa a malha onde havia o laço (tira o calombo) — só os vértices marcados e um pouco em volta."""
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
    sel = set(np.where(mask)[0].tolist())
    for _ in range(rings):
        sel |= {e.other_vert(bm.verts[i]).index for i in list(sel) for e in bm.verts[i].link_edges}
    idx = sorted(sel)
    for _ in range(iters):
        new = {i: sum((e.other_vert(bm.verts[i]).co for e in bm.verts[i].link_edges), Vector()) / len(bm.verts[i].link_edges) for i in idx}
        for i in idx:
            bm.verts[i].co = bm.verts[i].co * 0.5 + new[i] * 0.5
    bm.to_mesh(ob.data); bm.free()
    return sel


def make_post(name, pal):
    """Retoque da textura final (sRGB) por rato."""
    if name == "Nina":
        def post(D, POS, M):
            h, s, v = _hsv(D[..., :3])
            bow = (M[..., 0] > 0.5) & (s > 0.4) & ((h > 285) | (h < 6)) & (POS[..., 2] > 0.6) & (POS[..., 0] > -0.02)
            grow = bow.copy()
            for _ in range(3):
                grow = grow | np.roll(grow, 1, 0) | np.roll(grow, -1, 0) | np.roll(grow, 1, 1) | np.roll(grow, -1, 1)
            grow &= M[..., 0] > 0.5
            return _fill(D, grow, 120)
        return post
    if name == "Juno":
        target = np.array(pal["fur"][:3], np.float32)

        def post(D, POS, M):
            rgb = D[..., :3]; h, s, v = _hsv(rgb)
            head = M[..., 0] > 0.5
            # protege olhos (íris laranja do Pedrinho fica), nariz e dentes; o resto do pelo laranja vira cinza
            eye = np.zeros(head.shape, bool)
            for ex, ez in FACE["eyes"]:
                eye |= ((POS[..., 0] - ex) ** 2 + (POS[..., 2] - ez) ** 2 < 0.034 ** 2) & (POS[..., 1] < -0.12)
            furpx = head & ~eye & (h > 17) & (h < 55) & (s > 0.18)
            ref_v = np.median(v[furpx]) if furpx.any() else 0.6
            k = np.clip(v / max(ref_v, 1e-3), 0.25, 1.6)[..., None]
            grey = np.clip(target[None, None] * k, 0, 1)
            # mistura suave conforme a saturação (bordas de pelo/olho não "quebram")
            w = (np.clip((s - 0.12) / 0.12, 0, 1) * np.clip((h - 17) / 8, 0, 1) * furpx)[..., None]
            D = D.copy(); D[..., :3] = rgb * (1 - w) + grey * w
            return D
        return post
    return None


def _strand_bunch(bm, roots, dirs, lengths, width, droop=0.0, flat=0.5):
    for base, d, ln in zip(roots, dirs, lengths):
        d = Vector(d).normalized(); prev = None
        side = d.cross(Vector((0, 0, 1)))
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        side.normalize(); up = side.cross(d).normalized()
        for i in range(8):
            t = i / 7; w = width * (1 - t) ** 0.7 + 0.0004
            c = Vector(base) + d * (ln * t) + Vector((0, 0, -droop * t * t))
            ring = [bm.verts.new(c + side * math.cos(a) * w + up * math.sin(a) * w * flat) for a in (0.0, 2.094, 4.189)]
            if prev:
                for j in range(3):
                    bm.faces.new((prev[j], prev[(j + 1) % 3], ring[(j + 1) % 3], ring[j]))
            prev = ring


def make_juno_hair(name, head):
    """Bigodão branco caído, sobrancelhas grossas brancas e topete cinza-escuro (peças novas)."""
    bvh = BVHTree.FromObject(head, bpy.context.evaluated_depsgraph_get())

    def surf(x, z, back=0.0):
        h = bvh.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1.0)
        return (h[0] + Vector((0, back, 0))) if h[0] is not None else Vector((x, -0.2, z))
    nx, ny, nz = FACE["nose"]
    bm = bmesh.new(); roots = []; dirs = []; lens = []
    for sd in (1, -1):                                   # bigode: 2 lados, 9 mechas cada
        for k in range(9):
            t = k / 8.0
            r = surf(nx + sd * (0.008 + 0.03 * t), nz - 0.022 - 0.012 * t, 0.006)
            roots.append(r); dirs.append((sd * (0.55 + 0.6 * t), -0.25, -0.75 - 0.2 * t)); lens.append(0.065 + 0.025 * (1 - abs(t - 0.5)))
    _strand_bunch(bm, roots, dirs, lens, 0.011, droop=0.012, flat=0.6)
    me = bpy.data.meshes.new(name + "_Mustache"); bm.to_mesh(me); bm.free()
    must = _new_obj(name + "_Mustache", me)
    bm = bmesh.new(); roots = []; dirs = []; lens = []
    for (ex, ez), sd in zip(FACE["eyes"], (-1, 1)):    # sobrancelhas: mechas para fora e para cima
        for k in range(7):
            t = k / 6.0
            r = surf(ex + sd * (-0.022 + 0.05 * t), ez + 0.045 + 0.006 * math.sin(t * math.pi), 0.004)
            roots.append(r); dirs.append((sd * (0.6 + 0.6 * t), -0.6, 0.45)); lens.append(0.034 + 0.014 * t)
    _strand_bunch(bm, roots, dirs, lens, 0.009, droop=0.004, flat=0.55)
    me = bpy.data.meshes.new(name + "_Brows"); bm.to_mesh(me); bm.free()
    brows = _new_obj(name + "_Brows", me)
    return [must, brows]


# ------------------------------------------------------------------------------------------- montagem completa

def build_rat(name, whiskers=True):
    """Cena nova -> todas as peças -> cores -> objeto único com UV -> texturas. Devolve (rato, referência)."""
    bpy.ops.wm.read_homefile(use_empty=True)
    geo = CFG[name].get("geo", name)
    ref, co, th = load_ref(geo)                          # malha de onde vêm cabeça/orelhas
    pal_ref = ref if geo == name else load_ref(name)[0]   # cores do próprio rato
    P = {"head": make_head(geo, ref, co, th)}
    P["ears"], _ = make_ears(geo, ref, co, th)
    if name == "Nina":
        smooth_region(P["head"], magenta_mask(name, ref, P["head"]))
    P["body"] = make_body(name); P["tail"] = make_tail(name)
    P["whiskers"] = make_whiskers(name, P["head"]) if whiskers else None; P["tuft"] = make_tuft(name, P["head"])
    pal = ref_palette(pal_ref) if name != "Juno" else JUNO_PAL
    if name == "Juno":
        P["extra"] = [(o, c, 0.35) for o, c in zip(make_juno_hair(name, P["head"]), ((0.9, 0.89, 0.86), (0.93, 0.92, 0.9)))]
        P["extra"].append((P.pop("tuft"), (0.32, 0.31, 0.32), 1.0))
        P["tuft"] = None
    paint(name, P, pal)
    ob = assemble(name, P)
    bake_textures(ob, ref, name, post=make_post(name, pal))
    if pal_ref is not ref:
        bpy.data.objects.remove(pal_ref, do_unlink=True)
    return ob, ref


# cores do Juno (cinza de rato velho), medidas na textura antiga dele
JUNO_PAL = {"fur": (0.56, 0.47, 0.43), "fur2": (0.4, 0.33, 0.3)}


def preview(name, out_png, with_ref=True):
    """Prévia lado a lado: original (esq.) e refeito (dir.), de frente e 3/4."""
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900; sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = False
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.55, 0.55, 0.58, 1); bg.inputs[1].default_value = 1.0
    cam = bpy.data.objects.get("PrevCam") or bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam"))
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = 1.65
    ob = bpy.data.objects[name]; ref = bpy.data.objects.get("REF_" + name)
    ob.location = (0.42 if with_ref else 0.0, 0, 0)
    if ref:
        ref.hide_render = not with_ref; ref.location = (-0.42, 0, 0)
    cam.location = (0, -3, 0.38); cam.rotation_euler = (math.pi / 2, 0, 0)
    sc.render.filepath = out_png; bpy.ops.render.render(write_still=True)
    ob.location = (0, 0, 0)
    if ref:
        ref.location = (0, 0, 0); ref.hide_render = True

CONCEPT = os.path.join(ROOT, "Concept", "Tripo")


def concept_views(name, res=1024):
    """Imagens de referência para o Tripo (imagem -> 3D): rato pelado, pose A, sem bigodes,
    fundo claro liso, câmera ortográfica: frente, esquerda, costas, direita e 3/4."""
    os.makedirs(CONCEPT, exist_ok=True)
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.resolution_x = sc.render.resolution_y = res; sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = False
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.82, 0.82, 0.84, 1); bg.inputs[1].default_value = 0.7
    for nm, rot, en in (("CK", (0.85, 0.2, -0.55), 1.7), ("CF", (1.15, 0.0, 2.6), 0.7), ("CR", (-0.7, 0.0, 3.1), 1.2)):
        if not bpy.data.objects.get(nm):
            ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en
            lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.rotation_euler = rot
    cam = bpy.data.objects.get("PrevCam") or bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam"))
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = 0.86
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = o.name != name
    ob = bpy.data.objects[name]; ob.location = (0, 0, 0)
    C = Vector((0, 0, 0.375)); outs = []
    for v, d in (("front", (0, -3, 0)), ("left", (3, 0, 0)), ("back", (0, 3, 0)), ("right", (-3, 0, 0)), ("threequarter", (2.1, -2.1, 0.35))):
        cam.location = C + Vector(d); cam.rotation_euler = (C - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(CONCEPT, "%s_%s.png" % (name, v)); bpy.ops.render.render(write_still=True)
        outs.append(sc.render.filepath)
    return outs