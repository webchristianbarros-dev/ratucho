"""
Ratucho — Rato JOVEM v3 (modelado à mão, alvo: referência Tripo do usuário).

Medidas tiradas das referências (altura total 0,74 m com orelhas):
  cabeça 0,185 larg x 0,17 compr; nariz 0,11 à frente do centro da cabeça (focinho de camundongo);
  olhos 2,7 cm, ±4,2 cm, com halo claro; orelhas 11 x 13 cm inclinadas ~25° para fora;
  tronco 15 cm; canelas ~2 cm; pés 10 cm com calcanhar levantado; cauda sai do fundilho,
  encosta no chão ~25 cm atrás e enrola a ponta para cima.
Técnica: metaballs (fusão suave tipo escultura) -> malha -> remesh voxel -> suavização.
Mesmos nomes de ossos do v1/v2 (animação procedural em C++).
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, Euler, Matrix, Quaternion, noise

exec(open(r"C:\Users\Chris\Documents\GitHub\ratucho\Tools\Blender\rat_builder_v2.py", encoding="utf-8").read())

J = dict(
    fur=(0.5, 0.36, 0.24), light=(0.88, 0.78, 0.64), skin=(0.74, 0.4, 0.33),
    ear_in=(0.86, 0.5, 0.42), ear_in_dark=(0.76, 0.36, 0.3), nose=(0.72, 0.3, 0.32),
    whisker=(0.2, 0.17, 0.13), iris=(0.045, 0.02, 0.008),
    shirt=(0.68, 0.6, 0.45), vest=(0.07, 0.088, 0.115), pants=(0.42, 0.235, 0.05),
    belt=(0.14, 0.05, 0.02), pouch=(0.45, 0.36, 0.24), button=(0.3, 0.15, 0.06), pencil=(0.8, 0.3, 0.03),
)
# Anatomia (metros; frente = -Y)
HC = Vector((0, -0.022, 0.6))       # centro da cabeça
EYE = (0.036, 0.618, 0.0165)          # x, z, raio do olho
SHOULDER = (0.08, 0.002, 0.5)
ELBOW = (0.128, -0.03, 0.42)
WRIST = (0.098, -0.125, 0.402)
HAND_END = (0.094, -0.172, 0.392)
KNEE = (0.052, 0.02, 0.17)
ANKLE = (0.052, 0.058, 0.068)
BALL = (0.057, -0.022, 0.011)
TAIL = [(0, 0.07, 0.345), (0, 0.09, 0.27), (0.01, 0.11, 0.2), (0.03, 0.14, 0.145), (0.06, 0.175, 0.105),
        (0.1, 0.21, 0.088), (0.13, 0.24, 0.092), (0.145, 0.255, 0.125), (0.145, 0.252, 0.17)]


# ---------------------------------------------------------------------------
def meta(name, elems, res=0.0025):
    """elems: (centro, semi-eixos, rot_euler_graus|None, rigidez, negativo). Extensão da superfície = semi-eixos."""
    mb = bpy.data.metaballs.new(name); mb.resolution = res; mb.render_resolution = res; mb.threshold = 0.6
    for el in elems:
        co, semi = el[0], el[1]
        rot = el[2] if len(el) > 2 else None
        stiff = el[3] if len(el) > 3 else 2.0
        neg = el[4] if len(el) > 4 else False
        e = mb.elements.new(type='ELLIPSOID'); m = max(semi)
        e.radius = m / 0.575; e.size_x, e.size_y, e.size_z = (s / m for s in semi)
        e.co = co; e.stiffness = stiff; e.use_negative = neg
        if rot is not None:
            e.rotation = rot if isinstance(rot, Quaternion) else Euler(tuple(math.radians(a) for a in rot)).to_quaternion()
    o = bpy.data.objects.new(name, mb); bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.context.view_layer.update()
    bpy.ops.object.convert(target='MESH')
    out = bpy.context.view_layer.objects.active; out.name = name
    return out


def chain(p0, p1, r0, r1, stiff=2.0, step=0.7):
    """Bolas ao longo de um segmento (membro), raio interpolado."""
    p0, p1 = Vector(p0), Vector(p1); L = (p1 - p0).length
    n = max(2, int(L / (min(r0, r1) * step)) + 1)
    return [(tuple(p0.lerp(p1, i / (n - 1))), (r0 + (r1 - r0) * i / (n - 1),) * 3, None, stiff) for i in range(n)]


def seg_ell(p0, p1, rad, stiff=2.0):
    """Elipsoide alongado alinhado ao segmento p0->p1 (raio transversal rad)."""
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    q = d.normalized().to_track_quat('X', 'Z')
    return ((p0 + p1) / 2, (d.length / 2 + rad * 0.6, rad, rad), q, stiff)


def ear_mesh3(R, H, depth, name, rim=0.0):
    """Orelha oval em concha; rim>0 enrola a borda para a frente (hélix), envolvendo a parte rosada."""
    o = _sphere((0, 0, 0), (1, 1, 1), 64)
    me = o.data; bm = bmesh.new(); bm.from_mesh(me)
    for v in bm.verts:
        x, y, z = v.co
        t = z
        wx = R * (1 - 0.22 * max(t, 0) ** 2.4) * (1 - 0.42 * max(-t, 0) ** 1.7)
        v.co.x = x * wx; v.co.z = z * H * (1 + 0.06 * max(t, 0)); v.co.y = y * 0.006
    for v in bm.verts:
        r = min(1.0, math.sqrt((v.co.x / R) ** 2 + (v.co.z / H) ** 2))
        v.co.y += depth * (1 - r * r)
        if rim:
            v.co.y -= rim * sm(r, 0.82, 1.0)                     # borda curvada para frente
            k = sm(r, 0.86, 1.0)
            v.co.x *= 1 - 0.04 * k; v.co.z *= 1 - 0.04 * k       # e levemente para dentro
    bm.to_mesh(me); bm.free(); o.name = name
    return o


def mir(p, s):
    return (p[0] * s, p[1], p[2])


def smooth_mesh(o, voxel=None, iters=8):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    if voxel:
        r = o.modifiers.new("R", 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = voxel; bpy.ops.object.modifier_apply(modifier=r.name)
    if iters:
        s = o.modifiers.new("S", 'CORRECTIVE_SMOOTH'); s.iterations = iters; s.factor = 0.5; s.use_only_smooth = True
        bpy.ops.object.modifier_apply(modifier=s.name)
    bpy.ops.object.shade_smooth()
    return o


def bm_edit(o, fn):
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); fn(bm); bm.to_mesh(o.data); bm.free(); o.data.update()


def sm(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------
def build_head():
    """Crânio + focinho afilado de camundongo + bochechas fofas + pescoço (pelo)."""
    c = HC
    E = []
    E.append((tuple(c + Vector((0, 0.014, 0.022))), (0.076, 0.072, 0.07)))             # crânio
    E.append((tuple(c + Vector((0, -0.03, 0.02))), (0.055, 0.05, 0.045)))               # testa descendo para o focinho
    for s in (1, -1):
        E.append((tuple(c + Vector((s * 0.043, -0.02, -0.012))), (0.044, 0.044, 0.04)))  # bochechas (cabeça mais larga embaixo dos olhos)
    E.append((tuple(c + Vector((0, -0.058, -0.018))), (0.037, 0.046, 0.034)))           # base do focinho
    E.append((tuple(c + Vector((0, -0.088, -0.027))), (0.025, 0.034, 0.023)))             # meio do focinho
    E.append((tuple(c + Vector((0, -0.106, -0.031))), (0.017, 0.02, 0.016)))             # ponta
    for s in (1, -1):
        E.append((tuple(c + Vector((s * 0.012, -0.097, -0.037))), (0.012, 0.015, 0.011)))  # almofadas dos bigodes
        E.append((tuple(c + Vector((s * 0.034, -0.068, -0.03))), (0.024, 0.026, 0.021)))   # bochechas fofas ao lado do focinho
        E.append((tuple(c + Vector((s * 0.062, -0.03, -0.018))), (0.024, 0.026, 0.026), None, 1.6))   # maçã do rosto (topete lateral)
    E.append((tuple(c + Vector((0, -0.055, -0.046))), (0.022, 0.032, 0.016)))            # queixo/mandíbula
    E.append((tuple(Vector((0, -0.01, 0.545))), (0.042, 0.04, 0.034)))                  # pescoço
    # órbitas: leve depressão onde entram os olhos
    for s in (1, -1):
        E.append(((s * EYE[0], c.y - 0.066, EYE[1]), (0.009, 0.009, 0.009), None, 2.0, True))
    o = meta("RatHead", E, 0.002)
    return smooth_mesh(o, 0.0032, 10)


def build_limbs():
    """Antebraços e canelas (pelo), finos como na referência."""
    E = []
    for s in (1, -1):
        E += chain(mir(ELBOW, s), mir(WRIST, s), 0.0165, 0.0128)
        E += chain(mir(KNEE, s), mir(ANKLE, s), 0.017, 0.0115)
        E.append((tuple(Vector(mir(KNEE, s)).lerp(Vector(mir(ANKLE, s)), 0.35) + Vector((0, 0.004, 0))), (0.0175, 0.019, 0.022), None, 2.0))   # panturrilha
    o = meta("RatLimbs", E, 0.002)
    return smooth_mesh(o, 0.003, 6)


def build_hands_feet():
    """Mãos de dedos longos e pés compridos com calcanhar levantado; dedos com garrinhas."""
    parts = []
    for s in (1, -1):
        w = Vector(mir(WRIST, s)); he = Vector(mir(HAND_END, s)); fwd = (he - w).normalized()
        side = Vector((s, 0, 0)); dn = fwd.cross(side).normalized()
        if dn.z > 0: dn = -dn
        palm_c = w + fwd * 0.014
        E = [(tuple(palm_c), (0.0135, 0.016, 0.0078), fwd.to_track_quat('Y', 'Z'), 2.0)]
        E += chain(w - fwd * 0.004, palm_c, 0.0095, 0.0105)
        claws = []
        for k in range(4):
            off = (k - 1.5) * 0.0058
            k0 = palm_c + fwd * 0.011 + side * off * s * -1
            spread = side * s * -1 * off * 0.35
            k1 = k0 + fwd * 0.012 + spread + dn * 0.002
            k2 = k1 + fwd * 0.011 + spread * 0.6 + dn * 0.004
            E += chain(k0, k1, 0.0044, 0.0039, step=0.5) + chain(k1, k2, 0.0037, 0.0029, step=0.5)
            claws.append((k2, (k2 - k1).normalized()))
        th0 = palm_c - side * s * 0.009 + fwd * 0.002
        th1 = th0 + fwd * 0.012 - side * s * 0.008 + dn * 0.004
        E += chain(th0, th1, 0.0038, 0.003, step=0.5)
        claws.append((th1, (th1 - th0).normalized()))
        h = smooth_mesh(meta("Hand_" + ("l" if s > 0 else "r"), E, 0.0011), None, 4)
        parts.append((h, "hand_" + ("l" if s > 0 else "r"), claws))
        # ---- pé: calcanhar alto -> peito do pé inclinado -> almofada -> 4 dedos abertos
        a = Vector(mir(ANKLE, s)); b = Vector(mir(BALL, s)); b.x = s * 0.058
        heel = a + Vector((0, 0.01, -0.006))
        # tornozelo fino -> calcanhar arredondado atrás -> peito do pé afinando -> almofada larga e chata
        F = chain(a + Vector((0, 0, 0.006)), a, 0.0085, 0.009, step=0.6)
        F.append((tuple(heel), (0.0095, 0.011, 0.0105), None, 2.0))
        mid = a.lerp(b, 0.5) + Vector((0, 0, 0.002))
        F.append(seg_ell(a + Vector((0, 0.002, -0.004)), mid, 0.0095))
        F.append(seg_ell(mid, b + Vector((0, 0.004, 0.003)), 0.0105))
        F.append((tuple(b + Vector((0, 0, -0.001))), (0.018, 0.013, 0.0078), None, 2.0))
        fclaws = []
        for k in range(4):            # 4 dedos longos e separados, deitados no chão, abertos em leque
            ang = math.radians((k - 1.5) * 16 + s * 10)
            dirv = Vector((math.sin(ang) * s, -math.cos(ang), 0.0)).normalized()
            t0 = b + Vector((s * (k - 1.5) * 0.0085, -0.006, -0.002))
            t0.z = 0.006
            t1 = t0 + dirv * 0.017 + Vector((0, 0, -0.0005)); t2 = t1 + dirv * 0.015 + Vector((0, 0, -0.0015))
            F += chain(t0, t1, 0.0036, 0.0033, 3.0, 0.45) + [(tuple(t1), (0.0038,) * 3, None, 3.0)]   # nó do dedo
            F += chain(t1, t2, 0.0031, 0.0025, 3.0, 0.45)
            fclaws.append((t2, (dirv + Vector((0, 0, -0.25))).normalized()))
        # dedinho interno (polegar do pé), menor e mais atrás
        t0 = b + Vector((-s * 0.015, 0.006, -0.002)); t0.z = 0.007; t1 = t0 + Vector((-s * 0.008, -0.012, -0.002))
        F += chain(t0, t1, 0.0032, 0.0026, 3.0, 0.45); fclaws.append((t1, (t1 - t0).normalized()))
        f = smooth_mesh(meta("Foot_" + ("l" if s > 0 else "r"), F, 0.0012), None, 4)
        parts.append((f, "foot_" + ("l" if s > 0 else "r"), fclaws))
    return parts


def build_tail():
    """Cauda longa afinando, com anéis sutis (escamas) — curva Bezier com raio por ponto."""
    cu = bpy.data.curves.new("TailCurve", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.0078
    cu.bevel_resolution = 5; cu.use_fill_caps = True; cu.resolution_u = 24
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(TAIL) - 1)
    n = len(TAIL)
    for i, p in enumerate(TAIL):
        bp = sp.bezier_points[i]; bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
        bp.radius = max(0.16, (1.0 - i / (n - 1)) ** 0.85)
    o = bpy.data.objects.new("Tail", cu); bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.convert(target='MESH'); o = bpy.context.view_layer.objects.active
    # anéis: sulcos rasos a cada ~4 mm ao longo do comprimento
    pts = [Vector(p) for p in TAIL]
    def ring(bm):
        for v in bm.verts:
            best = min(range(len(pts) - 1), key=lambda i: _dist_seg(v.co, pts[i], pts[i + 1])[0])
            d, t = _dist_seg(v.co, pts[best], pts[best + 1])
            along = sum((pts[i + 1] - pts[i]).length for i in range(best)) + t * (pts[best + 1] - pts[best]).length
            v.co -= v.normal * 0.00045 * (0.5 + 0.5 * math.cos(along / 0.0042 * 2 * math.pi))
    bm_edit(o, ring)
    bpy.ops.object.shade_smooth()
    return o


def _dist_seg(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length, t


# ---------------------------------------------------------------------------
def build_shirt():
    E = [((0, 0.003, 0.47), (0.079, 0.071, 0.07)), ((0, -0.004, 0.405), (0.08, 0.072, 0.064)),
         ((0, -0.016, 0.41), (0.066, 0.064, 0.056)),                      # barriguinha
         ((0, 0.0, 0.365), (0.075, 0.066, 0.032))]
    S = []
    for s in (1, -1):
        E.append((mir((0.07, 0.002, 0.502), s), (0.036, 0.036, 0.032)))
        sh = Vector(mir(SHOULDER, s)); el = Vector(mir(ELBOW, s))
        # manga em objeto separado (não funde com o tronco na axila -> não vira "asa" ao levantar o braço)
        S += chain(sh + (sh - el).normalized() * 0.004, el + (el - sh).normalized() * 0.006, 0.032, 0.033, step=0.6)
        S.append((tuple(sh.lerp(el, 0.55)), (0.037, 0.037, 0.037), None, 1.6))          # manga bufante
    torso = smooth_mesh(meta("Shirt", E, 0.003), 0.0034, 8)
    sleeves = smooth_mesh(meta("Sleeves", S, 0.003), 0.0034, 8)
    tg = torso.vertex_groups.new(name="_torso"); tg.add(list(range(len(torso.data.vertices))), 1.0, 'REPLACE')
    o = _join([torso, sleeves], "Shirt")
    # pregas de tecido nas mangas (ruído alongado ao longo do braço) e no tronco
    tgi = o.vertex_groups["_torso"].index
    def folds(bm):
        dl = bm.verts.layers.deform.active
        for v in bm.verts:
            p = v.co
            is_torso = dl is not None and tgi in v[dl]
            n = noise.noise(Vector((p.x * 45, p.y * 90, p.z * 90)))
            off = n * 0.0018 * (0.35 if is_torso else 0.8)
            if is_torso:
                # carcela (tira dos botões) levantada + costura dos lados dela
                if p.y < -0.02 and 0.37 < p.z < 0.53:
                    off += 0.0013 * (1 - sm(abs(p.x), 0.0065, 0.0085)) - 0.0007 * (1 - sm(abs(abs(p.x) - 0.0092), 0.0, 0.0012))
                # costura do ombro (anel em volta da cava)
                sh = Vector((math.copysign(0.08, p.x), 0.002, 0.5))
                off -= 0.0007 * (1 - sm(abs((p - sh).length - 0.036), 0.0, 0.0015))
                # pano repuxado na cintura (vincos horizontais para dentro do calção)
                off += math.sin(p.z * 300 + p.x * 40) * 0.0007 * (1 - sm(p.z, 0.37, 0.4))
            else:
                # mangas: dobras de compressão perto do cotovelo (anéis irregulares) + vincos diagonais
                el = Vector(mir(ELBOW, 1 if p.x > 0 else -1)); sh = Vector(mir(SHOULDER, 1 if p.x > 0 else -1))
                ax = (el - sh).normalized(); tpos = (p - sh).dot(ax) / (el - sh).length
                ring = math.sin(tpos * 34 + noise.noise(p * 90) * 2.5) * 0.0018 * sm(tpos, 0.45, 0.85)
                diag = math.sin((tpos * 18) + math.atan2(p.y, abs(p.x) - 0.1) * 2) * 0.0009
                off += ring + diag
            v.co += v.normal * off
    bm_edit(o, folds); bpy.ops.object.shade_smooth()
    return o


def build_vest(shirt):
    """Colete aberto (dois painéis, ~8 cm de vão), acolchoado em losango, cavas, barra reta."""
    E = [((0, 0.003, 0.47), (0.086, 0.078, 0.074)), ((0, -0.004, 0.405), (0.087, 0.079, 0.068)),
         ((0, -0.016, 0.41), (0.073, 0.071, 0.06)),
         ((0, 0.0, 0.37), (0.082, 0.073, 0.032))]
    for s in (1, -1):
        E.append((mir((0.072, 0.002, 0.505), s), (0.04, 0.041, 0.035)))
    o = smooth_mesh(meta("Vest", E, 0.003), 0.003, 8)
    z0, z1 = 0.352, 0.532
    def cut(bm):
        for co, no in [((0, 0, z0), (0, 0, 1)), ((0, 0, z1), (0, 0, 1)), ((0.039, 0, 0), (1, 0, 0)), ((-0.039, 0, 0), (1, 0, 0))]:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
        kill = []
        for f in bm.faces:
            c = f.calc_center_median()
            gap = 0.039 + max(0.0, c.z - 0.49) * 0.6          # vão abre um pouco perto da gola
            if c.z < z0 or c.z > z1:
                kill.append(f)
            elif c.y < -0.01 and abs(c.x) < gap:
                kill.append(f)
            elif (Vector((abs(c.x), c.y, c.z)) - Vector((0.1, 0.0, 0.49))).length < 0.033:
                kill.append(f)                                  # cavas
            elif c.z > 0.515 and abs(c.x) < 0.045:
                kill.append(f)                                  # decote/gola atrás do pescoço
        bmesh.ops.delete(bm, geom=kill, context='FACES')
        # acolchoado: costuras em losango (afunda) + gomos estufados
        for v in bm.verts:
            u = math.atan2(v.co.x, -v.co.y) * 0.075; w = v.co.z
            a = (u + w) / 0.026; b = (u - w) / 0.026
            da = abs(a - round(a)); db = abs(b - round(b)); seam = min(da, db)
            v.co += v.normal * (0.0012 * sm(seam, 0.0, 0.18) - 0.0006)
    bm_edit(o, cut)
    loops = []
    def relax_border(bm):
        # suaviza a borda (tira o serrilhado do corte) e coleta os laços de borda para o debrum
        bm.edges.ensure_lookup_table()
        border = [e for e in bm.edges if e.is_boundary]
        nb = {}
        for e in border:
            a, b = e.verts; nb.setdefault(a, []).append(b); nb.setdefault(b, []).append(a)
        for _ in range(12):
            new = {v: (v.co * 0.5 + (sum((w.co for w in ns), Vector()) / len(ns)) * 0.5) for v, ns in nb.items() if len(ns) == 2}
            for v, co in new.items():
                v.co = co
        seen = set()
        for v0 in nb:
            if v0 in seen or len(nb[v0]) != 2:
                continue
            loop = [v0]; seen.add(v0); prev, cur = None, v0
            while True:
                nxt = [w for w in nb[cur] if w is not prev and len(nb.get(w, [])) == 2]
                if not nxt or nxt[0] in seen:
                    break
                prev, cur = cur, nxt[0]; loop.append(cur); seen.add(cur)
            if len(loop) > 8:
                loops.append([Vector(v.co) for v in loop] + [Vector(loop[0].co)])
    bm_edit(o, relax_border)
    so = o.modifiers.new("Sol", 'SOLIDIFY'); so.thickness = 0.0042; so.offset = 1.0; so.use_rim = True; so.material_offset_rim = 1
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=so.name); bpy.ops.object.shade_smooth()
    # debrum (vivo costurado) ao longo de todas as bordas, como na referência
    pipes = []
    for lp in loops:
        pts = lp[::2] if len(lp) > 60 else lp
        cu = bpy.data.curves.new("Piping", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.0026; cu.bevel_resolution = 2
        sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            sp.points[i].co = (*p, 1)
        sp.use_cyclic_u = True
        po = bpy.data.objects.new("Piping", cu); bpy.context.scene.collection.objects.link(po)
        bpy.ops.object.select_all(action='DESELECT'); po.select_set(True); bpy.context.view_layer.objects.active = po
        bpy.ops.object.convert(target='MESH'); pipes.append(bpy.context.view_layer.objects.active)
    if pipes:
        for pp in pipes:
            pp.data.materials.clear()
        o = _join([o] + pipes, "Vest")
        # material do debrum = 2º slot (aro), aplicado às faces vindas dos tubos
        me = o.data
        if len(me.materials) == 0:
            pass
    return o


def build_pants():
    E = [((0, 0.008, 0.345), (0.097, 0.072, 0.04)), ((0, 0.036, 0.312), (0.086, 0.058, 0.046)),
         ((0, 0.004, 0.305), (0.095, 0.068, 0.048))]
    for s in (1, -1):
        E.append((mir((0.058, 0.012, 0.25), s), (0.056, 0.06, 0.08)))
        E.append((mir((0.054, 0.016, 0.182), s), (0.046, 0.049, 0.045)))
        E.append((mir((0.052, 0.02, 0.147), s), (0.035, 0.037, 0.018)))
    E.append(((0, 0.012, 0.19), (0.011, 0.09, 0.075), None, 2.0, True))           # entreperna
    o = smooth_mesh(meta("Pants", E, 0.003), 0.0034, 8)
    def shape(bm):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0.137), plane_no=(0, 0, 1))
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < 0.137], context='FACES')
        for v in bm.verts:
            p = v.co
            k = 1.0 - sm(p.z, 0.16, 0.24)                        # franzido perto da barra
            ang = math.atan2(p.x - math.copysign(0.052, p.x), p.y - 0.018)
            pleat = math.sin(ang * 9) * 0.0017 * k
            n = noise.noise(Vector((p.x * 80, p.y * 80, p.z * 22))) * 0.0026
            # vincos horizontais atrás do joelho e na virilha (tecido dobrando)
            knee = (1 - sm(abs(p.z - 0.2), 0.0, 0.035)) * sm(p.y, 0.0, 0.04)
            groin = (1 - sm(abs(p.z - 0.27), 0.0, 0.03)) * (1 - sm(abs(abs(p.x) - 0.03), 0.0, 0.03)) * sm(-p.y, 0.0, 0.04)
            crease = math.sin(p.z * 260 + noise.noise(p * 40) * 3) * 0.0016 * max(knee, groin)
            seam = 0.0
            ax_ = abs(p.x)
            # costura lateral (lado de fora de cada perna)
            phi = math.atan2(p.y - 0.012, ax_ - 0.058)
            if 0.15 < p.z < 0.34 and ax_ > 0.07:
                seam -= 0.0009 * (1 - sm(abs(phi), 0.0, 0.07))
            # abertura dos bolsos da frente: curva da cintura (x≈0,045) até a lateral (x≈0,09, z≈0,29)
            if p.y < -0.015 and 0.285 < p.z < 0.35:
                xc = 0.045 + (0.35 - p.z) / 0.065 * 0.045
                seam -= 0.0013 * (1 - sm(abs(ax_ - xc), 0.0, 0.0016))
                seam += 0.0006 * sm(ax_ - xc, 0.0, 0.004) * (1 - sm(ax_ - xc, 0.004, 0.012))   # borda do bolso estufada
            # braguilha: pesponto curvo do lado esquerdo + costura central
            if p.y < -0.02 and 0.27 < p.z < 0.35:
                xc = 0.013 * sm(p.z, 0.27, 0.295)
                if p.x > 0:
                    seam -= 0.0008 * (1 - sm(abs(p.x - xc), 0.0, 0.0012))
                seam -= 0.0007 * (1 - sm(ax_, 0.0, 0.0012))
            # cós: linha de costura logo abaixo do cinto
            seam -= 0.0007 * (1 - sm(abs(p.z - 0.348), 0.0, 0.0015))
            v.co += v.normal * (pleat + n + crease + seam)
    bm_edit(o, shape); bpy.ops.object.shade_smooth()
    for s, side in ((1, "l"), (-1, "r")):          # barra (punho do calção)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.034, minor_radius=0.008, major_segments=40, minor_segments=10,
                                         location=mir((0.052, 0.02, 0.143), s))
        cf = bpy.context.view_layer.objects.active; cf.name = "PantsCuff_" + side
        bm_edit(cf, lambda bm: [setattr(v, "co", v.co + v.normal * 0.0007 * math.sin(math.atan2(v.co.x, v.co.y) * 14)) for v in bm.verts])
        bpy.ops.object.shade_smooth()
        yield_ = None
    return o


def belt_on(pants, z0=0.352, z1=0.372, thick=0.0035, n=72):
    """Cinto que segue a superfície do calção (ray cast radial)."""
    dg = bpy.context.evaluated_depsgraph_get(); pe = pants.evaluated_get(dg)
    vs, fs = [], []
    ctr = Vector((0, 0.01, 0))
    for i in range(n):
        a = i / n * 2 * math.pi; d = Vector((math.sin(a), -math.cos(a), 0))
        for z in (z0, z1):
            o = Vector((ctr.x, ctr.y, z)) + d * 0.3
            ok, loc, nor, _ = pe.ray_cast(o, -d)
            r = (loc - Vector((ctr.x, ctr.y, z))).length if ok else 0.09
            vs.append(tuple(Vector((ctr.x, ctr.y, z)) + d * (r + thick)))
            vs.append(tuple(Vector((ctr.x, ctr.y, z)) + d * (r - 0.001)))
    for i in range(n):
        j = (i + 1) % n
        a0, a1, b0, b1 = i * 4, i * 4 + 2, j * 4, j * 4 + 2     # externo baixo/alto
        fs.append((a0, b0, b1, a1)); fs.append((a0 + 1, a1 + 1, b1 + 1, b0 + 1))
        fs.append((a1, b1, b1 + 1, a1 + 1)); fs.append((a0, a0 + 1, b0 + 1, b0))
    me = bpy.data.meshes.new("Belt"); me.from_pydata(vs, [], fs); me.validate()
    o = bpy.data.objects.new("Belt", me); bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bv = o.modifiers.new("B", 'BEVEL'); bv.width = 0.0008; bv.segments = 2; bpy.ops.object.modifier_apply(modifier=bv.name)
    bpy.ops.object.shade_smooth()
    return o


def box(name, c, s, bev=0.002, rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.view_layer.objects.active; o.name = name
    o.scale = s; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bev:
        b = o.modifiers.new("B", 'BEVEL'); b.width = bev; b.segments = 3; bpy.ops.object.modifier_apply(modifier=b.name)
    if rot:
        _rot(o, rot)
    bpy.ops.object.shade_smooth()
    return o


def curve_strand(name, pts, r0, r1, res=8):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r0; cu.bevel_resolution = 1; cu.resolution_u = res
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (*p, 1); sp.points[i].radius = 1.0 + (r1 / r0 - 1.0) * i / (len(pts) - 1)
    o = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.convert(target='MESH'); return bpy.context.view_layer.objects.active


# ---------------------------------------------------------------------------
def build_jovem():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.curves, bpy.data.metaballs):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)
    M = {k: _mat(n, J[c], r, *rest) for k, n, c, r, *rest in (
        ("fur", "M_RatFur", "fur", 0.85), ("skin", "M_RatSkin", "skin", 0.5), ("earin", "M_RatEarIn", "ear_in", 0.5),
        ("nose", "M_RatNose", "nose", 0.28), ("whisker", "M_RatWhisker", "whisker", 0.45), ("iris", "M_RatIris", "iris", 0.08),
        ("shirt", "M_RatShirt", "shirt", 0.85), ("vest", "M_RatVest", "vest", 0.8), ("pants", "M_RatPants", "pants", 0.85),
        ("belt", "M_RatBelt", "belt", 0.5), ("pouch", "M_RatPouch", "pouch", 0.8), ("button", "M_RatButton", "button", 0.45),
        ("pencil", "M_RatPencil", "pencil", 0.5))}
    M["eye"] = _mat("M_RatEye", (0.008, 0.005, 0.004), 0.05)
    M["white"] = _mat("M_RatWhite", (0.92, 0.9, 0.86), 0.15)
    M["metal"] = _mat("M_RatMetal", (0.75, 0.56, 0.24), 0.3, 1.0)
    M["vestrim"] = _mat("M_RatVestRim", tuple(c * 1.25 for c in J["vest"]), 0.8)
    M["claw"] = _mat("M_RatClaw", (0.85, 0.78, 0.7), 0.35)

    rigid = []      # (obj, osso)
    head = build_head(); limbs = build_limbs()
    fur_body = _join([head, limbs], "RatBody"); fur_body.data.materials.clear(); fur_body.data.materials.append(M["fur"])

    # ---- olhos -------------------------------------------------------------
    ex, ez, er = EYE
    eye_c = []
    for s in (1, -1):
        loc, nor = _front(fur_body, s * ex, ez)
        d = Vector((s * 0.12, -1.0, 0.04)).normalized()
        c = Vector((s * ex, loc.y, ez)) - d * er * 0.05; eye_c.append(c)      # olho saltado, não enterrado
        sc_ = _sphere(tuple(c), (er, er, er), 32)
        ir = _sphere(tuple(c + d * er * 0.34), (er * 0.8, er * 0.8, er * 0.8), 32)
        pu = _sphere(tuple(c + d * er * 0.5), (er * 0.66, er * 0.66, er * 0.66), 24)
        h1 = _sphere(tuple(c + d * er * 0.98 + Vector((-s * er * 0.28, 0, er * 0.34))), (er * 0.22, er * 0.08, er * 0.22), 16)
        h2 = _sphere(tuple(c + d * er * 0.97 + Vector((s * er * 0.25, 0, -er * 0.32))), (er * 0.09, er * 0.04, er * 0.09), 12)
        for o_, m_ in ((sc_, "white"), (ir, "iris"), (pu, "eye"), (h1, "white"), (h2, "white")):
            o_.data.materials.append(M[m_]); rigid.append((o_, "head"))
        # pálpebras: anel escuro fino, mais grosso em cima (como desenho), levemente caído nas pontas
        bpy.ops.mesh.primitive_torus_add(major_radius=er * 0.8, minor_radius=er * 0.065, major_segments=48, minor_segments=8, location=tuple(c + d * er * 0.6))
        rim = bpy.context.view_layer.objects.active; _orient(rim, d)
        cc = c + d * er * 0.6
        def thick(bm, cc=cc):
            for v in bm.verts:
                rel = v.co - cc
                if rel.z > 0:
                    v.co += rel.normalized() * er * 0.0 * (rel.z / er) ** 1.5
        bm_edit(rim, thick); rim.data.materials.append(M["eye"]); rigid.append((rim, "head"))
        # prega da pálpebra superior: arco de pele/pelo logo acima do olho
        bpy.ops.mesh.primitive_torus_add(major_radius=er * 1.02, minor_radius=er * 0.14, major_segments=48, minor_segments=10, location=tuple(c + d * er * 0.3))
        lid = bpy.context.view_layer.objects.active; _orient(lid, d)
        lc = c + d * er * 0.3
        bm_edit(lid, lambda bm, lc=lc: bmesh.ops.delete(bm, geom=[v for v in bm.verts if (v.co - lc).z < er * 0.35], context='VERTS'))
        bpy.ops.object.shade_smooth(); _set_col(lid, 0.6); lid.data.materials.append(M["fur"]); rigid.append((lid, "head"))
    # ---- nariz, boca, bigodes ---------------------------------------------
    tip, tn = _front(fur_body, 0.0, HC.z - 0.027)
    nose = _sphere(tuple(tip + Vector((0, 0.005, 0.002))), (0.0128, 0.0098, 0.0092), 32)
    def nose_shape(bm):
        # triângulo arredondado: topo largo, base afinando; narinas levemente marcadas
        for v in bm.verts:
            rz = v.co.z / 0.0092
            v.co.x *= 1.0 - 0.28 * max(0.0, -rz)
            if v.co.y < -0.004 and rz < -0.1 and abs(v.co.x) > 0.002:
                v.co.y += 0.0012 * (1 - sm(abs(abs(v.co.x) - 0.0045), 0.0, 0.003))
    bm_edit(nose, nose_shape)
    nose.data.materials.append(M["nose"]); rigid.append((nose, "head"))
    mz = HC.z - 0.05
    ml, _ = _front(fur_body, 0.0, mz)
    for s in (1, -1):   # boca: dois arquinhos (sorriso de roedor) saindo do filtro
        pts = [ml + Vector((0, 0.0008, 0.006)), ml + Vector((s * 0.004, 0.0012, 0.0)), ml + Vector((s * 0.009, 0.003, 0.0015)), ml + Vector((s * 0.012, 0.005, 0.004))]
        mo = curve_strand("Mouth", [tuple(p) for p in pts], 0.0009, 0.0006); mo.data.materials.append(M["eye"]); rigid.append((mo, "head"))
    # filtro: risquinho do nariz até a boca
    nb = Vector(nose.location) + Vector((0, 0.001, -0.0085))
    ph = [nb + (ml + Vector((0, 0.0008, 0.006)) - nb) * t for t in (0, 0.35, 0.7, 1.0)]
    ph = [_front(fur_body, p.x, p.z)[0] + Vector((0, -0.0004, 0)) for p in ph]
    pho = curve_strand("Philtrum", [tuple(p) for p in ph], 0.0006, 0.0006); pho.data.materials.append(M["eye"]); rigid.append((pho, "head"))
    # pontinhos dos folículos dos bigodes nas almofadas
    rr = random.Random(3)
    for s in (1, -1):
        for row in range(3):
            for col_ in range(4):
                x = s * (0.012 + col_ * 0.0045 + rr.uniform(-0.0008, 0.0008)); z = HC.z - 0.03 - row * 0.0045 + col_ * 0.0006
                pt, pn = _front(fur_body, x, z)
                dot = _sphere(tuple(pt - pn * 0.0002), (0.0007, 0.0007, 0.0007), 8); dot.data.materials.append(M["whisker"]); rigid.append((dot, "head"))
    for s in (1, -1):
        base, _ = _front(fur_body, s * 0.017, HC.z - 0.035)
        for k, (yaw, pit, L) in enumerate(((-4, 14, 0.1), (5, 6, 0.115), (14, -2, 0.12), (23, -10, 0.11), (32, -18, 0.095))):
            d0 = Vector((s * math.cos(math.radians(yaw)), -math.sin(math.radians(yaw)) - 0.12, math.sin(math.radians(pit)))).normalized()
            p0 = base + Vector((0, 0.008, 0.004 - k * 0.0025))
            pts = [p0 + d0 * L * t + Vector((0, 0.012 * t * t, -0.012 * t * t)) for t in (0, 0.25, 0.5, 0.75, 1.0)]
            wk = curve_strand("Whisker", [tuple(p) for p in pts], 0.00075, 0.00012); wk.data.materials.append(M["whisker"]); rigid.append((wk, "head"))

    # ---- orelhas -------------------------------------------------------------
    ear_meshes = []
    for s, side in ((1, "l"), (-1, "r")):
        R, H = 0.06, 0.071
        outer = ear_mesh3(R, H, 0.03, "Ear", rim=0.008)
        inner = ear_mesh3(R * 0.9, H * 0.9, 0.029, "EarIn")
        for v in inner.data.vertices:
            v.co.y -= 0.0052; v.co.z -= 0.002
        # dobra na base (a orelha "nasce" da cabeça e abre)
        for o_ in (outer, inner):
            for v in o_.data.vertices:
                t = max(0.0, -(v.co.z / H) - 0.35) / 0.65
                v.co.y -= 0.014 * t * t
                v.co.x *= 1 - 0.18 * t
        _set_col(outer, 0.0)
        ica = inner.data.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
        for v in inner.data.vertices:          # rosado mais escuro no centro-baixo (cartilagem)
            r = math.sqrt((v.co.x / (R * 0.84)) ** 2 + ((v.co.z + H * 0.25) / (H * 0.86)) ** 2)
            w = (1 - sm(r, 0.0, 0.8)) * 0.8
            # veias finas ramificadas (ruído "ridged"): linhas um pouco mais escuras
            nv = abs(noise.noise(Vector((v.co.x * 140, v.co.z * 70, 1.7))))
            vein = (1 - sm(nv, 0.0, 0.07)) * (1 - sm(r, 0.55, 0.95)) * 0.45
            w = min(1.0, w + vein); ica.data[v.index].color = (w, w, w, 1)
        eul = (-10, s * 40, s * -12)
        rm = Euler(tuple(math.radians(a) for a in eul), 'XYZ').to_matrix()
        basept = Vector((s * 0.058, HC.y + 0.018, HC.z + 0.04))
        shift = basept - rm @ Vector((0, 0, -H * 0.82))
        for o_ in (outer, inner):
            _rot(o_, eul)
            for v in o_.data.vertices:
                v.co += shift
        outer.data.materials.append(M["fur"]); inner.data.materials.append(M["earin"])
        rigid += [(outer, "ear_" + side), (inner, "ear_" + side)]

    # ---- mãos, pés, garras, cauda ------------------------------------------
    for o_, bone_, claws in build_hands_feet():
        o_.data.materials.append(M["skin"]); rigid.append((o_, bone_))
        for p, dvec in claws:
            bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.0017, radius2=0.0002, depth=0.0055, location=tuple(p + dvec * 0.0025))
            cl = bpy.context.view_layer.objects.active; _orient(cl, dvec); cl.data.materials.append(M["claw"]); rigid.append((cl, bone_))
    tail = build_tail(); tail.data.materials.append(M["skin"])

    # ---- roupa ---------------------------------------------------------------
    shirt = build_shirt(); shirt.data.materials.append(M["shirt"])
    for s, side in ((1, "l"), (-1, "r")):     # punho dobrado grosso no cotovelo (2 voltas)
        el = Vector(mir(ELBOW, s)); dv = (Vector(mir(WRIST, s)) - el).normalized(); up_ = (el - Vector(mir(SHOULDER, s))).normalized()
        for k, (rr, off) in enumerate(((0.029, 0.0), (0.027, 0.009))):
            bpy.ops.mesh.primitive_torus_add(major_radius=rr, minor_radius=0.0075, major_segments=40, minor_segments=10, location=tuple(el + up_ * (0.004 - off)))
            cf = bpy.context.view_layer.objects.active; _orient(cf, up_)
            bm_edit(cf, lambda bm: [setattr(v, "co", v.co + v.normal * 0.0012 * noise.noise(v.co * 300)) for v in bm.verts]); bpy.ops.object.shade_smooth()
            cf.data.materials.append(M["shirt"]); rigid.append((cf, "lowerarm_" + side))
    for s in (1, -1):   # gola de pontas grandes caindo sobre o peito
        a = Vector((s * 0.007, -0.056, 0.545)); b = Vector((s * 0.056, -0.03, 0.542)); tp = Vector((s * 0.05, -0.075, 0.488))
        cm = bpy.data.meshes.new("Collar"); cm.from_pydata([a, b, tp, (a + b) / 2 + Vector((0, -0.006, -0.004))], [], [(0, 3, 2), (3, 1, 2)] if s > 0 else [(0, 2, 3), (3, 2, 1)])
        co_ = bpy.data.objects.new("Collar", cm); bpy.context.scene.collection.objects.link(co_)
        bpy.ops.object.select_all(action='DESELECT'); co_.select_set(True); bpy.context.view_layer.objects.active = co_
        for mt, kw in (('SUBSURF', dict(levels=2)), ('SOLIDIFY', dict(thickness=0.0028)), ('BEVEL', dict(width=0.001, segments=2))):
            md = co_.modifiers.new(mt, mt)
            for k_, v_ in kw.items(): setattr(md, k_, v_)
            bpy.ops.object.modifier_apply(modifier=md.name)
        bpy.ops.object.shade_smooth(); co_.data.materials.append(M["shirt"]); rigid.append((co_, "chest"))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.047, minor_radius=0.009, major_segments=40, location=(0, -0.012, 0.542))
    band = bpy.context.view_layer.objects.active; band.scale = (1.0, 0.95, 1.0); bpy.ops.object.transform_apply(location=False, scale=True)
    _rot(band, (10, 0, 0)); band.data.materials.append(M["shirt"]); rigid.append((band, "chest"))
    for z in (0.44, 0.475, 0.51):     # botões da camisa na carcela
        loc, nor = _front(shirt, 0.0, z)
        bt = _sphere(tuple(loc + nor * 0.0006), (0.0032, 0.0016, 0.0032), 12); bt.data.materials.append(M["white"]); rigid.append((bt, "chest"))
    vest = build_vest(shirt); vest.data.materials.append(M["vest"]); vest.data.materials.append(M["vestrim"])
    for z in (0.395, 0.43):           # botões de madeira no painel direito do rato (esquerda da tela)
        loc, nor = _front(vest, -0.048, z)
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.0062, depth=0.0028, location=tuple(loc + nor * 0.0012))
        bt = bpy.context.view_layer.objects.active; _orient(bt, nor)
        b2 = bt.modifiers.new("B", 'BEVEL'); b2.width = 0.0009; b2.segments = 2; bpy.ops.object.modifier_apply(modifier=b2.name)
        bpy.ops.object.shade_smooth(); bt.data.materials.append(M["button"]); rigid.append((bt, "spine"))
    for s in (1, -1):                 # bolsos com lapela na altura da cintura
        loc, nor = _front(vest, s * 0.058, 0.378)
        pk = box("Pocket", tuple(loc + nor * 0.0016), (0.03, 0.003, 0.007), 0.0012)
        _orient(pk, nor); pk.rotation_euler = (0, 0, 0)
        pk.data.materials.append(M["vest"]); rigid.append((pk, "spine"))
    pants = build_pants(); pants.data.materials.append(M["pants"])
    for side in ("l", "r"):
        cf = bpy.data.objects["PantsCuff_" + side]; cf.data.materials.append(M["pants"]); rigid.append((cf, "calf_" + side))
    belt = belt_on(pants); belt.data.materials.append(M["belt"]); rigid.append((belt, "pelvis"))
    loc, nor = _front(belt, 0.0, 0.362)
    for nm, c_, s_ in (("BuckleT", (0, 0, 0.0095), (0.03, 0.004, 0.003)), ("BuckleB", (0, 0, -0.0095), (0.03, 0.004, 0.003)),
                       ("BuckleL", (0.0135, 0, 0), (0.003, 0.004, 0.022)), ("BuckleR", (-0.0135, 0, 0), (0.003, 0.004, 0.022)),
                       ("Prong", (0.0, -0.001, 0), (0.0016, 0.0024, 0.018))):
        bk = box(nm, tuple(loc + Vector((0, -0.003, 0)) + Vector(c_)), s_, 0.0008); bk.data.materials.append(M["metal"]); rigid.append((bk, "pelvis"))
    # ponta do cinto saindo da fivela (passa por cima, para o lado) + furos
    for i in range(6):
        x = 0.018 + i * 0.0045
        lp_, ln_ = _front(belt, x, 0.362)
        tg_ = box("BeltTip", tuple(lp_ + ln_ * 0.0028), (0.0055, 0.0022, 0.0175), 0.0006); _orient(tg_, ln_)
        tg_.data.materials.append(M["belt"]); rigid.append((tg_, "pelvis"))
    for i in range(4):
        x = -0.022 - i * 0.008
        hp_, hn_ = _front(belt, x, 0.362)
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.0011, depth=0.002, location=tuple(hp_ + hn_ * 0.0004))
        ho = bpy.context.view_layer.objects.active; _orient(ho, hn_); ho.data.materials.append(M["eye"]); rigid.append((ho, "pelvis"))
    for x in (0.06, -0.06, 0.0):     # passadores do cinto
        l2, n2 = _front(belt, x, 0.362) if x else (Vector((0, 0.095, 0.362)), Vector((0, 1, 0)))
        lp = box("Loop", tuple(l2 + n2 * 0.0018), (0.007, 0.003, 0.028), 0.001); _orient(lp, n2); lp.data.materials.append(M["belt"]); rigid.append((lp, "pelvis"))
    # bolsinha de lona no quadril esquerdo do rato (direita da tela), com lápis laranja
    # bolsinha de lona macia encostada no quadril (ray cast na lateral do calção), aba curva com botão, lápis atrás
    dg = bpy.context.evaluated_depsgraph_get()
    ok_, hit, hn, _ = pants.evaluated_get(dg).ray_cast(Vector((0.3, -0.018, 0.322)), Vector((-1, 0, 0)))
    if not ok_:
        hit, hn = Vector((0.1, -0.018, 0.322)), Vector((1, 0, 0))
    pl = hit + hn * 0.0145
    po = smooth_mesh(meta("Pouch", [(tuple(pl), (0.0145, 0.026, 0.032)), (tuple(pl + Vector((0, 0, -0.014))), (0.014, 0.025, 0.02)),
                                    (tuple(pl + Vector((0, 0, 0.01))), (0.014, 0.026, 0.02))], 0.0015), None, 4)
    po.data.materials.append(M["pouch"]); rigid.append((po, "pelvis"))
    fl = smooth_mesh(meta("PouchFlap", [(tuple(pl + hn * 0.004 + Vector((0, 0, 0.016))), (0.013, 0.0275, 0.017))], 0.0012), None, 4)
    fl.data.materials.append(M["pouch"]); rigid.append((fl, "pelvis"))
    bt = _sphere(tuple(pl + hn * 0.0175 + Vector((0, 0, 0.002))), (0.0024, 0.004, 0.004), 12); bt.data.materials.append(M["button"]); rigid.append((bt, "pelvis"))
    st = box("PouchStrap", tuple(pl + hn * 0.002 + Vector((0, 0, 0.04))), (0.004, 0.012, 0.022), 0.0012); st.data.materials.append(M["belt"]); rigid.append((st, "pelvis"))
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0032, depth=0.05, location=tuple(pl + Vector((0, 0.016, 0.036))))
    pc = bpy.context.view_layer.objects.active; _rot(pc, (10, -8, 0)); pc.data.materials.append(M["pencil"]); rigid.append((pc, "pelvis"))
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.0032, radius2=0.0006, depth=0.007, location=tuple(pl + Vector((0.0005, 0.0195, 0.0635))))
    tipc = bpy.context.view_layer.objects.active; _rot(tipc, (10, -8, 0)); tipc.data.materials.append(M["pouch"]); rigid.append((tipc, "pelvis"))

    # ---- cor de vértice do pelo: halo dos olhos, focinho, queixo --------------
    me = fur_body.data
    ca = me.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
    for v in me.vertices:
        p = v.co; w = 0.0
        if p.z > 0.5:
            for ec in eye_c:
                dz = p.z - ec.z
                dd = math.sqrt((p.x - ec.x) ** 2 + (p.y - ec.y) ** 2 + (dz * (0.78 if dz > 0 else 1.25)) ** 2)
                w = max(w, 0.95 * (1 - sm(dd, er * 1.12, er * 1.5)))
                # "sobrancelha" clara: faixa acima do olho que sobe um pouco para fora
                bz = ec.z + er * 1.25 + (abs(p.x) - abs(ec.x)) * 0.25
                brow = (1 - sm(abs(p.z - bz), er * 0.15, er * 0.55)) * (1 - sm(abs(abs(p.x) - abs(ec.x) - er * 0.1), er * 0.6, er * 1.2)) * sm(-(p.y - ec.y), -er * 0.6, 0.0)
                w = max(w, 0.85 * brow)
            rel = p - HC
            muzzle = sm(-rel.y, 0.088, 0.104) * (1 - sm(rel.z, -0.024, -0.01))
            pad = max(1 - sm((p - Vector((s * 0.016, HC.y - 0.1, HC.z - 0.04))).length, 0.008, 0.017) for s in (1, -1))
            chin = sm(-rel.y, 0.05, 0.08) * (1 - sm(rel.z, -0.058, -0.048))
            w = max(w, 0.5 * muzzle, 0.72 * pad, 0.55 * chin)
        ca.data[v.index].color = (w, w, w, 1.0)

    # ---- UVs -------------------------------------------------------------------
    for o_ in (fur_body, shirt, vest, pants, tail):
        bpy.ops.object.select_all(action='DESELECT'); o_.select_set(True); bpy.context.view_layer.objects.active = o_
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.008); bpy.ops.object.mode_set(mode='OBJECT')

    # ---- esqueleto -------------------------------------------------------------
    arm = bpy.data.objects.new("Armature", bpy.data.armatures.new("RatArmature")); bpy.context.scene.collection.objects.link(arm)
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT'); eb = arm.data.edit_bones
    def bone(n, h, t, p=None, con=False):
        b = eb.new(n); b.head = h; b.tail = t
        if p: b.parent = eb[p]; b.use_connect = con
    bone("root", (0, 0, 0), (0, 0.08, 0))
    bone("pelvis", (0, 0.01, 0.3), (0, 0.01, 0.38), "root")
    bone("spine", (0, 0.01, 0.38), (0, 0.005, 0.455), "pelvis", True)
    bone("chest", (0, 0.005, 0.455), (0, -0.006, 0.53), "spine", True)
    bone("head", (0, -0.006, 0.53), (0, HC.y, 0.69), "chest", True)
    for s, n in ((1, "l"), (-1, "r")):
        bone("ear_" + n, (s * 0.068, HC.y + 0.012, HC.z + 0.03), (s * 0.11, HC.y + 0.02, HC.z + 0.12), "head")
        bone("upperarm_" + n, mir(SHOULDER, s), mir(ELBOW, s), "chest")
        bone("lowerarm_" + n, mir(ELBOW, s), mir(WRIST, s), "upperarm_" + n, True)
        bone("hand_" + n, mir(WRIST, s), mir(HAND_END, s), "lowerarm_" + n, True)
        bone("thigh_" + n, mir((0.05, 0.01, 0.3), s), mir(KNEE, s), "pelvis")
        bone("calf_" + n, mir(KNEE, s), mir(ANKLE, s), "thigh_" + n, True)
        bone("foot_" + n, mir(ANKLE, s), mir(BALL, s), "calf_" + n, True)
    tb = [TAIL[0], TAIL[1], TAIL[3], TAIL[5], TAIL[7], TAIL[8]]
    prev = "pelvis"
    for i in range(5):
        nme = "tail_%02d" % (i + 1); bone(nme, tb[i], tb[i + 1], prev, i > 0); prev = nme
    bpy.ops.object.mode_set(mode='OBJECT')

    deform = [fur_body, shirt, vest, pants, tail]
    T = ("tail_01", "tail_02", "tail_03", "tail_04", "tail_05")
    allowed = {fur_body: ("head", "chest", "lowerarm_l", "lowerarm_r", "hand_l", "hand_r", "calf_l", "calf_r", "foot_l", "foot_r", "upperarm_l", "upperarm_r"),
               shirt: ("chest", "spine", "pelvis", "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r"),
               vest: ("chest", "spine", "pelvis", "upperarm_l", "upperarm_r"),
               pants: ("pelvis", "spine", "thigh_l", "thigh_r", "calf_l", "calf_r"),
               tail: ("pelvis",) + T}
    for o_ in deform:
        if o_ is vest:
            vest.vertex_groups.clear(); tg_ = vest.vertex_groups.new(name="_torso"); tg_.add(list(range(len(vest.data.vertices))), 1.0, 'REPLACE')
            geo_weights(vest, arm, allowed[vest])                           # colete é todo tronco: braço só puxa o alto do ombro
        else:
            geo_weights(o_, arm, allowed[o_])
        bpy.ops.object.select_all(action='DESELECT'); o_.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type='ARMATURE_NAME')
        # parent_set ARMATURE_NAME cria grupos vazios para todos os ossos: mantém os pesos já calculados

    # ---- pelo curto (cartões) ---------------------------------------------------
    excl = [(tuple(ec), er * 1.3) for ec in eye_c] + [(tuple(tip), 0.012)]
    fur = add_fur_cards_v3(fur_body, eye_c, count=15000, exclude=excl)
    fur.data.materials.append(_mat("M_RatFurCard", J["fur"], 0.9))
    transfer_weights(fur_body, fur)

    # ---- junta tudo (peças rígidas no osso certo) ------------------------------
    parts = []
    for o_, bn in rigid:
        o_.vertex_groups.clear(); g = o_.vertex_groups.new(name=bn); g.add(list(range(len(o_.data.vertices))), 1.0, 'REPLACE')
        if "Col" not in o_.data.color_attributes:
            _set_col(o_, 0.0)
        parts.append(o_)
    for o_ in deform + [fur]:
        if "Col" not in o_.data.color_attributes:
            _set_col(o_, 0.0)
    body = _join([fur_body] + parts + [fur, tail, shirt, vest, pants], "SK_Rat_Pip")
    body.data.name = body.name
    bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    if not body.modifiers:
        bpy.ops.object.parent_set(type='ARMATURE_NAME')
    names = {g.index: g.name for g in body.vertex_groups}
    for gl, gr in (("ear_l", "ear_r"), ("hand_l", "hand_r"), ("foot_l", "foot_r"), ("lowerarm_l", "lowerarm_r"), ("calf_l", "calf_r")):
        if gl not in body.vertex_groups or gr not in body.vertex_groups:
            continue
        L, R = body.vertex_groups[gl], body.vertex_groups[gr]; to_l, to_r = [], []
        for v in body.data.vertices:
            w = {names[g.group]: g.weight for g in v.groups}
            if w.get(gl, 0) > 0.99 or w.get(gr, 0) > 0.99:
                (to_l if v.co.x > 0 else to_r).append(v.index)
        L.remove(to_l + to_r); R.remove(to_l + to_r); L.add(to_l, 1.0, 'REPLACE'); R.add(to_r, 1.0, 'REPLACE')
    return body


def geo_weights(obj, arm, bones, power=7.0, keep=3):
    """Pesos por distância aos segmentos dos ossos permitidos (robusto onde o bone-heat falha:
    malhas de metaball sobrepostas, roupas). Influência ~ 1/d^power, mantém os 'keep' maiores."""
    segs = []
    for n in bones:
        b = arm.data.bones.get(n)
        if b:
            segs.append((n, arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local))
    torso_set = set()
    tg = obj.vertex_groups.get("_torso")
    if tg:
        torso_set = {v.index for v in obj.data.vertices if any(g.group == tg.index for g in v.groups)}
    obj.vertex_groups.clear()
    groups = {n: obj.vertex_groups.new(name=n) for n, _, _ in segs}
    mw = obj.matrix_world
    buckets = {n: {} for n in groups}
    for v in obj.data.vertices:
        p = mw @ v.co
        ws = []
        for n, a, b in segs:
            d, t = _dist_seg(p, a, b)
            limb = n.split("_")[0]
            if limb in ("upperarm", "lowerarm"):
                if v.index in torso_set:
                    shoulder = sm(abs(p.x), 0.06, 0.09) * sm(p.z, 0.47, 0.51)     # só o alto do ombro acompanha o braço
                    d = d * (1.6 + 4.0 * (1 - shoulder)) + 0.02 * (1 - shoulder)
                elif not torso_set and 0.34 < p.z < 0.53 and (p.x / 0.09) ** 2 + (p.y / 0.082) ** 2 < 1.0:
                    d = d * 4.0 + 0.02     # malhas sem marcação: tronco pela elipse do peito
            if t <= 0.0 and limb in ("upperarm", "thigh", "lowerarm", "calf"):
                # antes da articulação (lado do tronco): o membro quase não puxa — evita a roupa do tronco virar "capa"
                d = d * 2.6 + 0.01
            ws.append((1.0 / max(d, 0.004) ** power, n))
        ws.sort(reverse=True); ws = ws[:keep]; tot = sum(w for w, _ in ws)
        for w, n in ws:
            if w / tot > 0.01:
                buckets[n].setdefault(round(w / tot, 3), []).append(v.index)
    for n, bk in buckets.items():
        for w, idx in bk.items():
            groups[n].add(idx, w, 'REPLACE')


FUR_TEX = os.path.join(ROOT, "Textures", "T_FurStrands.png")


def make_fur_strands_tex(path=FUR_TEX, W=256, H=512, n=46, seed=5):
    """Textura RGBA de mecha: muitos fios finos afinando da raiz (v=0) à ponta, raiz mais escura.
    Usada pelos cartões de pelo (alpha recortado + leve variação de brilho por fio)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    a = np.zeros((H, W), np.float32); lum = np.zeros((H, W), np.float32)
    ys = np.arange(H, dtype=np.float32)[:, None] / (H - 1); xs = np.arange(W, dtype=np.float32)[None, :]
    for _ in range(n):
        x0 = rng.uniform(0.08, 0.92) * W; L = rng.uniform(0.55, 1.0); wpx = rng.uniform(2.2, 4.2)
        bend = rng.uniform(-0.12, 0.12) * W; br = rng.uniform(0.8, 1.0)
        t = np.clip(ys / L, 0, 1)
        xc = x0 + bend * t ** 2 + (W * 0.5 - x0) * 0.25 * t        # fios convergem levemente para a ponta
        wid = wpx * (1 - 0.75 * t)
        g = np.exp(-((xs - xc) ** 2) / (2 * np.maximum(wid, 0.4) ** 2))
        g *= (ys <= L) * (1 - t ** 3)
        upd = g > a
        lum = np.where(upd, br * (0.72 + 0.28 * t), lum)
        a = np.maximum(a, g)
    a = np.clip(a * 1.25, 0, 1)
    img = bpy.data.images.new("T_FurStrands", W, H, alpha=True)
    px = np.stack([lum, lum, lum, a], -1)                       # linha 0 = base (v=0), como no UV dos cartões
    img.pixels = px.ravel(); img.filepath_raw = path; img.file_format = 'PNG'; img.save()
    return img


def add_fur_cards_v3(body, eye_c, count=4200, seed=21, exclude=()):
    """Pelúcia curta penteada para trás/baixo; tufos nas bochechas (para fora) e topete no alto."""
    rnd = random.Random(seed)
    me = body.data; me.calc_loop_triangles(); tris = list(me.loop_triangles)
    import bisect
    cum = []; acc = 0.0
    for t in tris:
        acc += t.area; cum.append(acc)
    col = me.color_attributes.get("Col")
    vs, fs, uvs, cols, nrm = [], [], [], [], []
    up = Vector((0, 0, 1)); back = Vector((0, 1, 0))
    made = guard = 0
    while made < count and guard < count * 25:
        guard += 1
        t = tris[min(bisect.bisect_left(cum, rnd.random() * acc), len(tris) - 1)]
        a, b, c = (me.vertices[i].co for i in t.vertices)
        u, v = rnd.random(), rnd.random()
        if u + v > 1: u, v = 1 - u, 1 - v
        p = a + (b - a) * u + (c - a) * v; n = t.normal.copy()
        if any((p - Vector(ec)).length < r for ec, r in exclude):
            continue
        head = p.z > 0.53
        if not head and rnd.random() < 0.15:
            continue
        rel = p - HC
        # pesos CONTÍNUOS por região (sem bordas visíveis entre "manchas" de pelo)
        k_top = sm(rel.z, 0.035, 0.065) * (1 - sm(abs(rel.x), 0.025, 0.05)) if head else 0.0
        k_cheek = sm(abs(rel.x), 0.045, 0.068) * (1 - sm(abs(rel.z + 0.014), 0.012, 0.032)) * (1 - sm(rel.y, 0.0, 0.03)) if head else 0.0
        k_snout = sm(-rel.y, 0.06, 0.085) if head else 0.0
        L = (0.0065 if head else 0.0055) * (1 - 0.6 * k_snout) + 0.006 * k_top + 0.009 * k_cheek
        L *= rnd.uniform(0.75, 1.2)
        side_out = Vector((math.copysign(1, p.x), 0, 0))
        if head:
            comb = (-up * 0.35 + back * 0.9 + side_out * 0.25) * (1 - k_top - k_cheek * 0.8) \
                   + Vector((0, 0.55, 0.8)) * k_top + (side_out + Vector((0, 0.35, -0.2))) * k_cheek * 0.8
        else:
            comb = -up * 0.8 + back * 0.2
        f = comb - n * comb.dot(n)
        if f.length < 1e-4: f = back - n * back.dot(n)
        f.normalize()
        lift = 0.1 + 0.2 * max(k_top, k_cheek)
        d = (f * (1 - lift) + n * lift).normalized(); side = n.cross(d).normalized()
        w = L * rnd.uniform(0.75, 1.0); base = p - n * 0.0007      # cartão largo: a textura já tem muitos fios
        tip = base + d * L + f * rnd.uniform(-0.15, 0.15) * L
        q = [base - side * w * 0.5, base + side * w * 0.5, tip + side * w * 0.08, tip - side * w * 0.08]
        k = len(vs); vs += q
        nrm += [tuple(n)] * 4                       # normal da pele: a mecha é iluminada como a superfície
        # face da mecha voltada para FORA da pele (senão o render vê o verso e inverte a luz -> manchas escuras)
        fnorm = (q[1] - q[0]).cross(q[2] - q[1])
        if fnorm.dot(n) >= 0:
            fs.append((k, k + 1, k + 2, k + 3)); uvs.append(((0, 0), (1, 0), (0.6, 1), (0.4, 1)))
        else:
            fs.append((k, k + 3, k + 2, k + 1)); uvs.append(((0, 0), (0.4, 1), (0.6, 1), (1, 0)))
        if col:
            ca_, cb_, cc_ = (Vector(col.data[i].color[:3]) for i in t.vertices)
            m_ = ca_ + (cb_ - ca_) * u + (cc_ - ca_) * v; cc = (m_.x, m_.y, m_.z, rnd.uniform(0.25, 1.0))
        else:
            cc = (0, 0, 0, rnd.uniform(0.25, 1.0))
        cols.append(cc); made += 1                 # alpha da cor = brilho próprio da mecha (variação fio a fio)
    fm = bpy.data.meshes.new("FurCards"); fm.from_pydata([tuple(x) for x in vs], [], fs)
    uvl = fm.uv_layers.new(name="UVMap"); ca = fm.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
    for fi, poly in enumerate(fm.polygons):
        for j, li in enumerate(poly.loop_indices):
            uvl.data[li].uv = uvs[fi][j]
        for vi in poly.vertices:
            ca.data[vi].color = cols[fi]
    try:
        fm.normals_split_custom_set_from_vertices(nrm)
    except Exception as e:
        print("custom normals:", e)
    fo = bpy.data.objects.new("FurCards", fm); bpy.context.scene.collection.objects.link(fo)
    return fo


def preview_jovem():
    """Materiais de avaliação no Blender (pelo com fios, orelha em degradê, colete acolchoado)."""
    if not os.path.exists(FUR_TEX):
        make_fur_strands_tex()
    card_img = FUR_TEX
    def furmat(name, alpha=False):
        m = bpy.data.materials.get(name)
        if not m: return
        nt = m.node_tree
        for nd in [x for x in nt.nodes if x.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL')]:
            nt.nodes.remove(nd)
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
        mix.inputs[6].default_value = (*J["fur"], 1); mix.inputs[7].default_value = (*J["light"], 1)
        nt.links.new(vc.outputs["Color"], mix.inputs[0])
        # fios: ruído fino esticado, escurece/clareia levemente (textura de pelo pintado)
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (900, 900, 160)
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.0; nz.inputs["Detail"].default_value = 4
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 0.35
        nt.links.new(mix.outputs[2], mul.inputs[6]); nt.links.new(nz.outputs["Color"], mul.inputs[7])
        # estrias de pelo (ondas distorcidas) + oclusão nas dobras: dá textura de pelúcia ao rosto e corpo
        wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'
        wv.inputs["Scale"].default_value = 260.0; wv.inputs["Distortion"].default_value = 9.0; wv.inputs["Detail"].default_value = 3
        nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
        st = nt.nodes.new("ShaderNodeMix"); st.data_type = 'RGBA'; st.blend_type = 'MULTIPLY'; st.inputs[0].default_value = 0.22
        nt.links.new(mul.outputs[2], st.inputs[6]); nt.links.new(wv.outputs["Color"], st.inputs[7])
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.012
        aom = nt.nodes.new("ShaderNodeMix"); aom.data_type = 'RGBA'; aom.blend_type = 'MULTIPLY'; aom.inputs[0].default_value = 0.3
        nt.links.new(st.outputs[2], aom.inputs[6]); nt.links.new(ao.outputs["AO"], aom.inputs[7])
        last = aom
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.3; bump.inputs["Distance"].default_value = 0.0006
        hmix = nt.nodes.new("ShaderNodeMath"); hmix.operation = 'MULTIPLY'
        nt.links.new(nz.outputs["Fac"], hmix.inputs[0]); nt.links.new(wv.outputs["Fac"], hmix.inputs[1])
        nt.links.new(hmix.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        if alpha:
            tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(card_img, check_existing=True)
            nt.links.new(tx.outputs["Alpha"], bsdf.inputs["Alpha"])
            # brilho por mecha (alpha da cor de vértice) x brilho por fio (textura)
            jit = nt.nodes.new("ShaderNodeMapRange"); jit.inputs["To Min"].default_value = 1.08; jit.inputs["To Max"].default_value = 1.4
            nt.links.new(vc.outputs["Alpha"], jit.inputs["Value"])
            j1 = nt.nodes.new("ShaderNodeMix"); j1.data_type = 'RGBA'; j1.blend_type = 'MULTIPLY'; j1.inputs[0].default_value = 1.0
            nt.links.new(st.outputs[2], j1.inputs[6]); nt.links.new(tx.outputs["Color"], j1.inputs[7])     # mecha sem AO (senão escurece em grupo)
            j2 = nt.nodes.new("ShaderNodeVectorMath"); j2.operation = 'SCALE'
            nt.links.new(j1.outputs[2], j2.inputs[0]); nt.links.new(jit.outputs["Result"], j2.inputs["Scale"])
            last = j2
            try: m.surface_render_method = 'DITHERED'
            except Exception: pass
        nt.links.new(last.outputs[0] if last is not aom else aom.outputs[2], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.8
        if "Sheen Weight" in bsdf.inputs: bsdf.inputs["Sheen Weight"].default_value = 0.08
        m.use_backface_culling = False
    furmat("M_RatFur"); furmat("M_RatFurCard", True)
    m = bpy.data.materials.get("M_RatEarIn")
    if m:
        nt = m.node_tree; bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
        mix.inputs[6].default_value = (*J["ear_in"], 1); mix.inputs[7].default_value = (*J["ear_in_dark"], 1)
        nt.links.new(vc.outputs["Color"], mix.inputs[0]); nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        if "Subsurface Weight" in bsdf.inputs: bsdf.inputs["Subsurface Weight"].default_value = 0.4
    for nm in ("M_RatSkin", "M_RatNose"):
        m = bpy.data.materials.get(nm)
        if m:
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            if "Subsurface Weight" in b.inputs: b.inputs["Subsurface Weight"].default_value = 0.3
    # tecidos: trama fina (bump) — colete também tem o acolchoado na geometria
    for nm, sc_, st in (("M_RatShirt", 2600, 0.12), ("M_RatPants", 2200, 0.18), ("M_RatVest", 2400, 0.15), ("M_RatPouch", 1800, 0.2)):
        m = bpy.data.materials.get(nm)
        if not m: continue
        nt = m.node_tree; bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tc = nt.nodes.new("ShaderNodeTexCoord"); wv = nt.nodes.new("ShaderNodeTexWave"); wv.inputs["Scale"].default_value = sc_ / 10
        wv2 = nt.nodes.new("ShaderNodeTexWave"); wv2.inputs["Scale"].default_value = sc_ / 10; wv2.bands_direction = 'Z'
        mx = nt.nodes.new("ShaderNodeMath"); mx.operation = 'MULTIPLY'
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = st; bump.inputs["Distance"].default_value = 0.0003
        for w_ in (wv, wv2): nt.links.new(tc.outputs["Object"], w_.inputs["Vector"])
        nt.links.new(wv.outputs["Fac"], mx.inputs[0]); nt.links.new(wv2.outputs["Fac"], mx.inputs[1])
        nt.links.new(mx.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        # sombra de oclusão nas dobras/costuras (dá leitura aos vincos)
        base_rgb = tuple(bsdf.inputs["Base Color"].default_value)
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.008
        aom = nt.nodes.new("ShaderNodeMix"); aom.data_type = 'RGBA'; aom.blend_type = 'MULTIPLY'; aom.inputs[0].default_value = 0.45
        aom.inputs[6].default_value = base_rgb; nt.links.new(ao.outputs["AO"], aom.inputs[7])
        nt.links.new(aom.outputs[2], bsdf.inputs["Base Color"])
    studio(0.4)
    sc = bpy.context.scene; sc.view_settings.exposure = -1.0
    try: sc.view_settings.look = "AgX - Punchy"
    except TypeError: pass
    # luz de recorte atrás para as costas não ficarem pretas na comparação
    ld = bpy.data.lights.get("Back") or bpy.data.lights.new("Back", 'AREA'); ld.energy = 220; ld.size = 1.2
    ob = bpy.data.objects.get("Back") or bpy.data.objects.new("Back", ld)
    if ob.name not in sc.collection.objects: sc.collection.objects.link(ob)
    ob.location = (0.4, 1.3, 1.0)
    ob.rotation_euler = (Vector((0, 0, 0.45)) - ob.location).to_track_quat('-Z', 'Y').to_euler()
