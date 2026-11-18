"""
Ratucho — rato v2 (estilo "livro ilustrado": corpo esguio, roupa de aventureiro).

Referência do usuário: rato com orelhas ovais altas (ponta levemente afinada),
olhos castanhos grandes com halo claro, focinho curto e rosado, camisa creme com
mangas dobradas, colete azul acolchoado, bermuda/calção mostarda franzido no joelho,
cinto marrom com fivela de latão, bolsinha no quadril, mãos e pés rosados compridos.

Mesmos nomes de ossos do v1 (a animação procedural em C++ depende deles).
Unidades em metros. Frente = -Y. Pés em Z = 0. Altura ~0,72 m com orelhas.

Uso (Blender MCP):
    exec(open(r".../rat_builder_v2.py", encoding="utf-8").read())
    build_rat_v2("Pip"); preview_materials_v2("Pip"); studio(); render_views(...)
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, noise

exec(open(r"C:\Users\Chris\Documents\GitHub\ratucho\Tools\Blender\rat_builder.py", encoding="utf-8").read())

VARIANTS_V2 = {
    # fur: pelo; light: halo dos olhos/focinho/queixo; age: 0..1 (pelos grisalhos, sobrancelhas)
    "Pip":  dict(fur=(0.16, 0.085, 0.042), light=(0.66, 0.5, 0.36), age=0.0, hunch=0.0, whisker=(0.06, 0.04, 0.03)),
    "Neve": dict(fur=(0.82, 0.78, 0.72), light=(0.97, 0.95, 0.92), age=0.0, hunch=0.0, whisker=(0.35, 0.3, 0.28)),
    "Vovo": dict(fur=(0.2, 0.13, 0.085), light=(0.66, 0.63, 0.58), age=1.0, hunch=0.5, whisker=(0.75, 0.73, 0.7)),
}
CLOTH = dict(shirt=(0.5, 0.42, 0.3), vest=(0.045, 0.065, 0.095), pants=(0.4, 0.2, 0.03),
             belt=(0.2, 0.085, 0.035), pouch=(0.32, 0.24, 0.13), button=(0.3, 0.14, 0.05))
SKIN = (0.93, 0.55, 0.5)
HEAD_SCALE = 1.15      # cabeça grande (apelo de personagem)


def _set_col(o, w):
    """Cor de vértice "Col" uniforme (0 = cor do pelo, 1 = cor clara) para peças de pelo avulsas."""
    ca = o.data.color_attributes.get("Col") or o.data.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
    for d in ca.data:
        d.color = (w, w, w, 1.0)


def _remesh(o, voxel, smooth=10, dec=None):
    r = o.modifiers.new("R", 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = voxel
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=r.name)
    if smooth:
        s = o.modifiers.new("S", 'CORRECTIVE_SMOOTH'); s.iterations = smooth; s.factor = 0.5
        bpy.ops.object.modifier_apply(modifier=s.name)
    if dec:
        d = o.modifiers.new("D", 'DECIMATE'); d.ratio = dec; bpy.ops.object.modifier_apply(modifier=d.name)
    bpy.ops.object.shade_smooth()
    return o


def _join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for p in objs:
        p.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); o = _act(); o.name = name
    return o


def _orient(o, direction, up='Y'):
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector(direction).normalized().to_track_quat('Z', up)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)


def _rot(o, euler_deg):
    o.rotation_mode = 'XYZ'; o.rotation_euler = tuple(math.radians(a) for a in euler_deg)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)


def _front(obj, x, z, y0=-0.5):
    """Ponto da superfície frontal de obj em (x, z) por ray cast (de -Y para +Y)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ok, loc, nor, _ = obj.evaluated_get(dg).ray_cast(Vector((x, y0, z)), Vector((0, 1, 0)))
    return (loc, nor) if ok else (Vector((x, 0, z)), Vector((0, -1, 0)))


def _limb(parts, pts, radii):
    for i in range(len(pts) - 1):
        _cap(parts, pts[i], pts[i + 1], radii[i], radii[i + 1])


def _ear_mesh(R, H, depth, name):
    """Orelha oval alta, ponta levemente afinada, base estreita, em concha."""
    o = _sphere((0, 0, 0), (1, 1, 1), 48)
    me = o.data; bm = bmesh.new(); bm.from_mesh(me)
    for v in bm.verts:
        x, y, z = v.co
        t = z                         # -1..1 (base..ponta)
        wx = R * (1 - 0.32 * max(t, 0) ** 2.2) * (1 - 0.45 * max(-t, 0) ** 1.6)
        v.co.x = x * wx
        v.co.z = z * H * (1 + 0.08 * max(t, 0))
        v.co.y = y * 0.0065
    for v in bm.verts:                # concha: centro empurrado para trás, borda para frente
        r = min(1.0, math.sqrt((v.co.x / R) ** 2 + (v.co.z / H) ** 2))
        v.co.y += depth * (1 - r * r) - 0.004 * r ** 6
    bm.to_mesh(me); bm.free(); o.name = name
    return o


# ---------------------------------------------------------------------------
def build_rat_v2(variant="Pip"):
    V = VARIANTS_V2[variant]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.curves):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)
    HU = V["hunch"]
    M = {
        "fur": _mat("M_RatFur", V["fur"], 0.85), "skin": _mat("M_RatSkin", SKIN, 0.5),
        "eye": _mat("M_RatEye", (0.01, 0.006, 0.005), 0.05), "white": _mat("M_RatWhite", (0.95, 0.93, 0.9), 0.15),
        "iris": _mat("M_RatIris", (0.075, 0.03, 0.01), 0.08), "nose": _mat("M_RatNose", (0.85, 0.38, 0.4), 0.3),
        "whisker": _mat("M_RatWhisker", V["whisker"], 0.4),
        "shirt": _mat("M_RatShirt", CLOTH["shirt"], 0.85), "vest": _mat("M_RatVest", CLOTH["vest"], 0.8),
        "pants": _mat("M_RatPants", CLOTH["pants"], 0.85), "belt": _mat("M_RatBelt", CLOTH["belt"], 0.5),
        "pouch": _mat("M_RatPouch", CLOTH["pouch"], 0.8), "button": _mat("M_RatButton", CLOTH["button"], 0.45),
        "metal": _mat("M_RatMetal", (0.8, 0.6, 0.25), 0.3, 1.0),
    }
    hz = 0.615 - 0.02 * HU          # centro da cabeça
    hy = -0.012 - 0.03 * HU         # vovô: cabeça um pouco à frente

    # ---- Pelo: cabeça + pescoço + antebraços + canelas (um corpo, remesh) ----
    fp = []
    HS = HEAD_SCALE
    def hp(dx, dy, dz):        # ponto relativo ao centro da cabeça, escalado
        return (dx * HS, hy + dy * HS, hz + dz * HS)
    def hr(*r):
        return tuple(x * HS for x in r)
    _ell(fp, hp(0, 0, 0), hr(0.084, 0.08, 0.076))                       # crânio
    _ell(fp, hp(0, 0.006, 0.03), hr(0.07, 0.066, 0.055))                # testa
    for s in (1, -1):
        _ell(fp, hp(s * 0.036, -0.032, -0.03), hr(0.05, 0.05, 0.042))   # bochechas fofas
    _ell(fp, hp(0, -0.062, -0.03), hr(0.04, 0.046, 0.034))              # focinho
    _ell(fp, hp(0, -0.094, -0.035), hr(0.024, 0.028, 0.021))            # ponta do focinho
    _ell(fp, hp(0, -0.06, -0.058), hr(0.026, 0.03, 0.014))              # queixo
    _ell(fp, (0, hy * 0.5, 0.525), (0.042, 0.04, 0.035))                # pescoço
    for s in (1, -1):
        _limb(fp, [(s * 0.104, -0.035, 0.425), (s * 0.072, -0.118, 0.402)], [0.016, 0.012])   # antebraço
        _limb(fp, [(s * 0.052, 0.006, 0.15), (s * 0.052, 0.018, 0.032)], [0.017, 0.012])       # canela
    body = _remesh(_join(fp, "RatBody"), 0.0048, 12, None)
    body.data.materials.append(M["fur"])

    # ---- Camisa (tronco + mangas até o cotovelo) ------------------------------
    sp = []
    _ell(sp, (0, 0.004 + 0.01 * HU, 0.47), (0.074, 0.062, 0.075))
    _ell(sp, (0, 0.0, 0.395), (0.077, 0.066, 0.07))
    for s in (1, -1):
        _ell(sp, (s * 0.07, 0.004, 0.495), (0.034, 0.034, 0.032))      # ombro
        _limb(sp, [(s * 0.078, 0.004, 0.495), (s * 0.104, -0.035, 0.428)], [0.03, 0.027])   # manga
    shirt = _remesh(_join(sp, "Shirt"), 0.0055, 10, None)
    shirt.data.materials.append(M["shirt"])
    cloth_rigid = []
    for s in (1, -1):    # punho dobrado no cotovelo
        bpy.ops.mesh.primitive_torus_add(major_radius=0.024, minor_radius=0.0085, major_segments=32, location=(s * 0.103, -0.037, 0.427))
        c = _act(); _orient(c, (s * -0.03, -0.083, -0.023)); cloth_rigid += _part("Cuff", M["shirt"], "lowerarm_" + ("l" if s > 0 else "r"), [c])
    # gola: faixa + duas pontas caídas
    bpy.ops.mesh.primitive_torus_add(major_radius=0.043, minor_radius=0.008, major_segments=40, location=(0, hy * 0.5 - 0.004, 0.527))
    g = _act(); _rot(g, (8, 0, 0)); cloth_rigid += _part("Collar", M["shirt"], "chest", [g])
    for s in (1, -1):   # pontas da gola: triângulos achatados caindo sobre o peito, apontando para baixo e para fora
        a = Vector((s * 0.008, hy * 0.5 - 0.044, 0.53)); b = Vector((s * 0.045, hy * 0.5 - 0.034, 0.528)); tip = Vector((s * 0.03, hy * 0.5 - 0.058, 0.49))
        cm = bpy.data.meshes.new("CollarTip"); cm.from_pydata([a, b, tip], [], [(0, 1, 2)] if s > 0 else [(0, 2, 1)])
        f = bpy.data.objects.new("CollarTip", cm); bpy.context.scene.collection.objects.link(f)
        bpy.ops.object.select_all(action='DESELECT'); f.select_set(True); bpy.context.view_layer.objects.active = f
        so2 = f.modifiers.new("S", 'SOLIDIFY'); so2.thickness = 0.003; bpy.ops.object.modifier_apply(modifier=so2.name)
        bv = f.modifiers.new("B", 'BEVEL'); bv.width = 0.003; bv.segments = 3; bpy.ops.object.modifier_apply(modifier=bv.name)
        bpy.ops.object.shade_smooth(); cloth_rigid += _part("CollarTip", M["shirt"], "chest", [f])

    # ---- Colete acolchoado aberto em V ------------------------------------------
    vp = []
    _ell(vp, (0, 0.004 + 0.01 * HU, 0.47), (0.081, 0.069, 0.08))
    _ell(vp, (0, 0.0, 0.395), (0.084, 0.073, 0.074))
    vest = _remesh(_join(vp, "Vest"), 0.0055, 6, None)
    bm = bmesh.new(); bm.from_mesh(vest.data)
    # cortes limpos: planos (bisect) nas bordas da gola em V, barra e topo; depois apaga as faces de dentro
    vz0, vz1 = 0.335, 0.528
    def vline(s):   # reta da gola: de (s*0.006, 0.39) a (s*0.075, 0.53)
        a = Vector((s * 0.006, 0, 0.39)); b = Vector((s * 0.075, 0, 0.53)); dvec = (b - a).normalized()
        return a, Vector((dvec.z, 0, -dvec.x)) * s
    cuts = [(Vector((0, 0, vz0)), Vector((0, 0, 1))), (Vector((0, 0, vz1)), Vector((0, 0, 1)))]
    for s in (1, -1):
        cuts.append(vline(s)); cuts.append((Vector((s * 0.006, 0, 0)), Vector((1, 0, 0))))
    for co, no in cuts:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no)
    def inside_v(c):
        if c.y > -0.01:
            return False
        ax = abs(c.x)
        if c.z < 0.39:
            return ax < 0.006
        a, n = vline(1)
        return (Vector((ax, 0, c.z)) - a).dot(n) < 0        # lado de dentro da reta
    kill = []
    for fc in bm.faces:
        c = fc.calc_center_median()
        if c.z > vz1 or c.z < vz0 or inside_v(c):
            kill.append(fc)
        elif abs(c.x) > 0.05 and c.z > 0.455 and (Vector((abs(c.x), c.y, c.z)) - Vector((0.08, 0.004, 0.49))).length < 0.04:
            kill.append(fc)                                   # cavas
    bmesh.ops.delete(bm, geom=kill, context='FACES'); bm.to_mesh(vest.data); bm.free()
    so = vest.modifiers.new("Sol", 'SOLIDIFY'); so.thickness = 0.0045; so.offset = 1.0
    bpy.ops.object.select_all(action='DESELECT'); vest.select_set(True); bpy.context.view_layer.objects.active = vest
    bpy.ops.object.modifier_apply(modifier=so.name)
    
    bpy.ops.object.shade_smooth(); vest.data.materials.append(M["vest"])

    # ---- Calção franzido -----------------------------------------------------
    pp = []
    _ell(pp, (0, 0.01, 0.335), (0.092, 0.074, 0.055))
    for s in (1, -1):
        _ell(pp, (s * 0.05, 0.008, 0.24), (0.056, 0.06, 0.09))
        _ell(pp, (s * 0.052, 0.006, 0.175), (0.046, 0.05, 0.045))
    pants = _remesh(_join(pp, "Pants"), 0.0055, 8, None)
    bm = bmesh.new(); bm.from_mesh(pants.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < 0.145], context='FACES')
    for v in bm.verts:     # pregas verticais (tecido franzido), mais fortes perto do joelho
        k = 1.0 - min(1.0, max(0.0, (v.co.z - 0.15) / 0.12))
        n = noise.noise(Vector((v.co.x * 90, v.co.y * 90, v.co.z * 14)))
        v.co += v.normal * n * (0.002 + 0.004 * k)
    bm.to_mesh(pants.data); bm.free()
    d = pants.modifiers.new("D", 'DECIMATE'); d.ratio = 1.0
    bpy.ops.object.select_all(action='DESELECT'); pants.select_set(True); bpy.context.view_layer.objects.active = pants
    bpy.ops.object.modifier_apply(modifier=d.name); bpy.ops.object.shade_smooth()
    pants.data.materials.append(M["pants"])
    for s, side in ((1, "l"), (-1, "r")):      # barra franzida abaixo do joelho
        bpy.ops.mesh.primitive_torus_add(major_radius=0.03, minor_radius=0.011, major_segments=32, location=(s * 0.052, 0.008, 0.148))
        cloth_rigid += _part("PantsCuff", M["pants"], "calf_" + side, [_act()])

    # ---- Cinto, fivela, bolsinha, botões ------------------------------------
    bpy.ops.mesh.primitive_torus_add(major_radius=0.087, minor_radius=0.007, major_segments=56, location=(0, 0.008, 0.37))
    belt = _act(); belt.scale = (1.0, 0.86, 1.6); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    cloth_rigid += _part("Belt", M["belt"], "pelvis", [belt])
    loc, nor = _front(belt, 0.0, 0.37)
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc + Vector((0, -0.004, 0)))
    bk = _act(); bk.scale = (0.03, 0.006, 0.022); bpy.ops.object.transform_apply(location=False, scale=True)
    b2 = bk.modifiers.new("B", 'BEVEL'); b2.width = 0.002; b2.segments = 2; bpy.ops.object.modifier_apply(modifier=b2.name)
    cloth_rigid += _part("Buckle", M["metal"], "pelvis", [bk])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.088, -0.02, 0.33))
    po = _act(); po.scale = (0.022, 0.045, 0.055); bpy.ops.object.transform_apply(location=False, scale=True)
    b3 = po.modifiers.new("B", 'BEVEL'); b3.width = 0.007; b3.segments = 3; bpy.ops.object.modifier_apply(modifier=b3.name)
    _rot(po, (0, 0, -12)); cloth_rigid += _part("Pouch", M["pouch"], "pelvis", [po])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.094, -0.02, 0.352))
    fl = _act(); fl.scale = (0.014, 0.047, 0.022); bpy.ops.object.transform_apply(location=False, scale=True)
    _rot(fl, (0, 0, -12)); cloth_rigid += _part("PouchFlap", M["pouch"], "pelvis", [fl])
    for z in (0.39, 0.425):          # botões de madeira no painel esquerdo do colete
        loc, nor = _front(vest, 0.014, z)
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.0065, depth=0.003, location=loc - nor * -0.0012)
        bt = _act(); _orient(bt, nor); cloth_rigid += _part("Button", M["button"], "spine", [bt])
    for z in (0.455, 0.49):          # botõezinhos da camisa
        loc, nor = _front(shirt, 0.0, z)
        cloth_rigid += _part("ShirtButton", M["white"], "chest", [_sphere(tuple(loc), (0.003, 0.0015, 0.003), 10)])

    # ---- Rosto: olhos grandes castanhos, nariz, boca, bigodes -----------------
    face = []
    er = 0.0185 * HS
    eye_c = []
    for s in (1, -1):
        loc, nor = _front(body, s * 0.04 * HS, hz + 0.004)
        c = Vector((s * 0.04 * HS, loc.y + er * 0.55, hz + 0.004)); eye_c.append(c)
        d = Vector((s * 0.22, -1.0, 0.02)).normalized()
        face += _part("Sclera", M["white"], "head", [_sphere(tuple(c), (er, er, er * 1.05), 32)])
        face += _part("Iris", M["iris"], "head", [_sphere(tuple(c + d * er * 0.36), (er * 0.84, er * 0.8, er * 0.88), 32)])
        face += _part("Pupil", M["eye"], "head", [_sphere(tuple(c + d * er * 0.6), (er * 0.48, er * 0.48, er * 0.5), 24)])
        face += _part("EyeHi", M["white"], "head", [_sphere(tuple(c + d * er * 1.0 + Vector((-s * er * 0.25, 0, er * 0.35))), (er * 0.2, er * 0.1, er * 0.2), 16)])
        face += _part("EyeHi2", M["white"], "head", [_sphere(tuple(c + d * er * 1.0 + Vector((s * er * 0.2, 0, -er * 0.3))), (er * 0.08, er * 0.05, er * 0.08), 12)])
        # contorno escuro fino do olho (como na referência), mais grosso em cima
        bpy.ops.mesh.primitive_torus_add(major_radius=er * 0.93, minor_radius=er * 0.075, major_segments=40, minor_segments=8,
                                         location=tuple(c + d * er * 0.42))
        rim = _act(); _orient(rim, d)
        for v in rim.data.vertices:
            rel = v.co - (c + d * er * 0.42)
            if rel.z > 0:
                v.co += rel.normalized() * er * 0.06 * (rel.z / er)
        face += _part("EyeRim", M["eye"], "head", [rim])
    tip, _n = _front(body, 0.0, hz - 0.03)
    face += _part("Nose", M["nose"], "head", [_sphere(tuple(tip + Vector((0, 0.004, 0.002))), (0.012, 0.009, 0.0085), 20)])
    mz = hz - 0.052 * HS
    mloc, _n = _front(body, 0.0, mz)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.011, minor_radius=0.0013, location=(0, mloc.y + 0.001, mz + 0.006))
    mouth = _act(); _rot(mouth, (90, 0, 0))
    me = mouth.data; bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > -0.004], context='VERTS'); bm.to_mesh(me); bm.free()
    face += _part("Mouth", M["eye"], "head", [mouth])
    wl = 0.1 + 0.03 * V["age"]
    for s in (1, -1):
        base, _n = _front(body, s * 0.018 * HS, hz - 0.034 * HS)
        for k, (yaw, pitch) in enumerate(((-6, 10), (4, 3), (14, -4), (24, -12))):
            dirv = Vector((s * math.cos(math.radians(yaw)), -math.sin(math.radians(yaw)) - 0.15, math.sin(math.radians(pitch)))).normalized()
            p0 = base + Vector((0, 0.006, -0.003 * k + 0.004))
            bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.0011, radius2=0.0002, depth=wl, location=p0 + dirv * wl * 0.5)
            w = _act(); _orient(w, dirv); face += _part("Whisker", M["whisker"], "head", [w])

    # ---- Orelhas ovais altas -------------------------------------------------
    ears = []
    for s, side in ((1, "l"), (-1, "r")):
        R, H = 0.05 * HS, 0.068 * HS
        outer = _ear_mesh(R, H, 0.012, "Ear"); _set_col(outer, 0.25)
        inner = _ear_mesh(R * 0.8, H * 0.82, 0.011, "EarIn")
        for v in inner.data.vertices:
            v.co.y -= 0.0042; v.co.z -= 0.004
        base = Vector((s * 0.056 * HS, hy + 0.004, hz + 0.052 * HS))
        from mathutils import Euler
        eul = (-8, s * 30, s * -14)       # inclina para fora, abre levemente para frente, recua um pouco
        rm = Euler(tuple(math.radians(a) for a in eul), 'XYZ').to_matrix()
        shift = base - rm @ Vector((0, 0, -H * 0.85))   # base da orelha encostada na cabeça
        for o in (outer, inner):
            _rot(o, eul)
            for v in o.data.vertices:
                v.co = v.co + shift
        ears += _part("Ear", M["fur"], "ear_" + side, [outer]) + _part("EarIn", M["skin"], "ear_" + side, [inner])

    # ---- Mãos e pés compridos e rosados -------------------------------------
    paws = []
    for s, side in ((1, "l"), (-1, "r")):
        hc = Vector((s * 0.07, -0.128, 0.4))
        paws += _part("Hand", M["skin"], "hand_" + side, [_sphere(tuple(hc), (0.012, 0.016, 0.009), 16)])
        for k in range(4):
            a = Vector((s * (0.062 + k * 0.0055), -0.14, 0.4 - 0.002 * k))
            fpp = []
            _limb(fpp, [a, a + Vector((s * 0.004 * (k - 1), -0.016, -0.004)), a + Vector((s * 0.006 * (k - 1), -0.026, -0.012))], [0.0034, 0.003, 0.0024])
            paws += _part("Finger", M["skin"], "hand_" + side, [_join(fpp, "Finger")])
        th = []
        _limb(th, [hc + Vector((-s * 0.008, -0.006, -0.002)), hc + Vector((-s * 0.016, -0.02, -0.004))], [0.0036, 0.0028])
        paws += _part("Thumb", M["skin"], "hand_" + side, [_join(th, "Thumb")])
        fc = Vector((s * 0.052, -0.02, 0.012))
        paws += _part("Foot", M["skin"], "foot_" + side, [_sphere(tuple(fc), (0.019, 0.05, 0.011), 20)])
        paws += _part("Heel", M["skin"], "foot_" + side, [_sphere((s * 0.052, 0.022, 0.022), (0.013, 0.016, 0.016), 16)])
        for k in range(4):
            a = Vector((s * (0.041 + k * 0.0075), -0.058, 0.008))
            tp = []
            _limb(tp, [a, a + Vector((s * 0.004 * (k - 1.5), -0.022, -0.003))], [0.0045, 0.0032])
            paws += _part("Toe", M["skin"], "foot_" + side, [_join(tp, "Toe")])

    # ---- Cauda longa e fina, curvando no chão --------------------------------
    cu = bpy.data.curves.new("TailCurve", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.009; cu.bevel_resolution = 4; cu.use_fill_caps = True
    spl = cu.splines.new('BEZIER'); pts = [(0, 0.07, 0.3), (0, 0.15, 0.19), (0.01, 0.24, 0.06), (0.05, 0.38, 0.015), (0.12, 0.46, 0.03), (0.16, 0.44, 0.09)]
    spl.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = spl.bezier_points[i]; bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'; bp.radius = 1.0 - i * 0.17
    tail = bpy.data.objects.new("Tail", cu); bpy.context.scene.collection.objects.link(tail)
    bpy.ops.object.select_all(action='DESELECT'); tail.select_set(True); bpy.context.view_layer.objects.active = tail
    bpy.ops.object.convert(target='MESH'); tail = _act(); tail.data.materials.clear(); tail.data.materials.append(M["skin"])

    # ---- Cor de vértice do pelo: halo dos olhos, focinho, queixo, (grisalho) ---
    me = body.data
    ca = me.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
    def sm_(x, a, b):
        t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
    age = V["age"]
    for v in me.vertices:
        c = v.co
        ring = max(1 - sm_((c - ec).length, er * 1.05, er * 1.55) for ec in eye_c) if c.z > 0.5 else 0.0
        muzzle = sm_(-(c.y - hy), 0.075 * HS, 0.1 * HS) * (1 - sm_(c.z - (hz - 0.03 * HS), 0.008, 0.025)) * (1 - sm_(abs(c.x), 0.03, 0.05))
        chin = sm_(-(c.y - hy), 0.04, 0.07) * (1 - sm_(c.z, hz - 0.062 * HS, hz - 0.05 * HS)) * sm_(c.z, 0.5, 0.52)
        cheek = sm_(abs(c.x), 0.06, 0.085) * (1 - sm_(c.z, hz - 0.035, hz - 0.015)) * sm_(c.z, 0.53, 0.55) * 0.3
        w = max(ring * 0.7, muzzle, chin, cheek)
        if age > 0:     # grisalho fino ("sal e pimenta"), concentrado no focinho, têmporas e sobrancelhas
            n = noise.noise(c * 420.0) * 0.5 + 0.5                       # grão fino, não manchas
            zone = max(sm_(-(c.y - hy), 0.075, 0.1),                       # focinho/bochecha da frente
                       sm_(abs(c.x), 0.07, 0.09) * sm_(c.z, hz, hz + 0.02) * 0.7,   # têmporas
                       max(1 - sm_((c - (ec + Vector((0, 0.004, er * 1.5)))).length, er * 0.4, er * 1.0) for ec in eye_c) if c.z > 0.55 else 0.0)  # sobrancelhas
            grain = sm_(n, 0.55, 0.7)
            w = max(w, age * 0.6 * zone)
        ca.data[v.index].color = (w, w, w, 1.0)

    # ---- UV do pelo e das roupas ---------------------------------------------
    for o in (body, shirt, vest, pants):
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.01); bpy.ops.object.mode_set(mode='OBJECT')

    # ---- Esqueleto (mesmos nomes do v1) --------------------------------------
    arm = bpy.data.objects.new("Armature", bpy.data.armatures.new("RatArmature")); bpy.context.scene.collection.objects.link(arm)
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT'); eb = arm.data.edit_bones
    def bone(n, h, t, p=None, con=False):
        b = eb.new(n); b.head = h; b.tail = t
        if p: b.parent = eb[p]; b.use_connect = con
    bone("root", (0, 0, 0), (0, 0.08, 0))
    bone("pelvis", (0, 0.006, 0.3), (0, 0.006, 0.38), "root")
    bone("spine", (0, 0.006, 0.38), (0, 0.004, 0.455), "pelvis", True)
    bone("chest", (0, 0.004, 0.455), (0, hy * 0.5, 0.525), "spine", True)
    bone("head", (0, hy * 0.5, 0.525), (0, hy, hz + 0.075), "chest", True)
    for s, n in ((1, "l"), (-1, "r")):
        bone("ear_" + n, (s * 0.05, hy + 0.004, hz + 0.05), (s * 0.095, hy + 0.004, hz + 0.15), "head")
        bone("upperarm_" + n, (s * 0.074, 0.004, 0.495), (s * 0.104, -0.035, 0.427), "chest")
        bone("lowerarm_" + n, (s * 0.104, -0.035, 0.427), (s * 0.07, -0.122, 0.401), "upperarm_" + n, True)
        bone("hand_" + n, (s * 0.07, -0.122, 0.401), (s * 0.068, -0.165, 0.392), "lowerarm_" + n, True)
        bone("thigh_" + n, (s * 0.05, 0.008, 0.3), (s * 0.052, 0.006, 0.15), "pelvis")
        bone("calf_" + n, (s * 0.052, 0.006, 0.15), (s * 0.052, 0.018, 0.03), "thigh_" + n, True)
        bone("foot_" + n, (s * 0.052, 0.018, 0.03), (s * 0.052, -0.075, 0.008), "calf_" + n, True)
    tp = [(0, 0.07, 0.3), (0, 0.15, 0.19), (0.005, 0.22, 0.08), (0.03, 0.33, 0.02), (0.09, 0.43, 0.02), (0.16, 0.44, 0.09)]
    prev = "pelvis"
    for i in range(5):
        n = "tail_%02d" % (i + 1); bone(n, tp[i], tp[i + 1], prev, i > 0); prev = n
    bpy.ops.object.mode_set(mode='OBJECT')

    deform = [body, shirt, vest, pants, tail]
    for o in deform:
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    # malhas em que o bone-heat falhou (sem pesos) herdam do corpo/camisa mais próximo
    for o in (shirt, vest, pants):
        if not any(v.groups for v in o.data.vertices[:50]):
            transfer_weights(shirt if o is not shirt else body, o)
    # limpa vazamentos do bone-heat: orelhas só nas orelhas (peças rígidas), cauda só na cauda,
    # mãos/pés não puxam roupa; renormaliza o resto.
    banned = {body: ("ear_l", "ear_r", "tail_01", "tail_02", "tail_03", "tail_04", "tail_05"),
              shirt: ("ear_l", "ear_r", "head", "tail_01", "tail_02", "tail_03", "tail_04", "tail_05", "thigh_l", "thigh_r", "hand_l", "hand_r"),
              vest: ("ear_l", "ear_r", "head", "tail_01", "tail_02", "tail_03", "tail_04", "tail_05", "hand_l", "hand_r", "lowerarm_l", "lowerarm_r"),
              pants: ("ear_l", "ear_r", "head", "chest", "tail_02", "tail_03", "tail_04", "tail_05", "hand_l", "hand_r", "lowerarm_l", "lowerarm_r", "foot_l", "foot_r"),
              tail: ("ear_l", "ear_r", "head", "chest", "thigh_l", "thigh_r", "calf_l", "calf_r", "foot_l", "foot_r", "hand_l", "hand_r")}
    for o, bad in banned.items():
        for n in bad:
            g = o.vertex_groups.get(n)
            if g:
                o.vertex_groups.remove(g)
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
        bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        for v in o.data.vertices:          # vértice que ficou sem peso: vai para o osso-tronco mais perto
            if not v.groups:
                gname = "head" if v.co.z > 0.53 else ("chest" if v.co.z > 0.45 else ("spine" if v.co.z > 0.38 else "pelvis"))
                gg = o.vertex_groups.get(gname) or o.vertex_groups.new(name=gname)
                gg.add([v.index], 1.0, 'REPLACE')

    # ---- Pelo curto penteado (cartões) ---------------------------------------
    excl = [(tuple(ec), er * 1.35) for ec in eye_c] + [((0, hy - 0.1, hz - 0.04), 0.022)]
    fur = add_fur_cards_v2(body, hy, hz, count=2600 + int(800 * V["age"]), exclude=excl, age=V["age"])
    fur.data.materials.append(_mat("M_RatFurCard", V["fur"], 0.9))
    transfer_weights(body, fur)

    rigid = face + ears + paws + cloth_rigid + [fur]
    body = _join([body] + rigid + [tail, shirt, vest, pants], "SK_Rat_" + variant)
    body.data.name = body.name
    names = {g.index: g.name for g in body.vertex_groups}
    for gl, gr in (("ear_l", "ear_r"), ("hand_l", "hand_r"), ("foot_l", "foot_r"), ("lowerarm_l", "lowerarm_r"), ("calf_l", "calf_r")):
        if gl not in body.vertex_groups or gr not in body.vertex_groups:
            continue
        L, R = body.vertex_groups[gl], body.vertex_groups[gr]
        to_l, to_r = [], []
        for v in body.data.vertices:
            w = {names[g.group]: g.weight for g in v.groups}
            if w.get(gl, 0) > 0.99 or w.get(gr, 0) > 0.99:
                (to_l if v.co.x > 0 else to_r).append(v.index)
        L.remove(to_l + to_r); R.remove(to_l + to_r)
        L.add(to_l, 1.0, 'REPLACE'); R.add(to_r, 1.0, 'REPLACE')
    return body


def add_fur_cards_v2(body, hy, hz, count=2600, seed=11, exclude=(), age=0.0):
    """Mechas curtas e finas (pelo de pelúcia baixa), tufos nas bochechas e no topo."""
    rnd = random.Random(seed)
    me = body.data; me.calc_loop_triangles(); tris = list(me.loop_triangles)
    import bisect
    cum = []; acc = 0.0
    for t in tris:
        acc += t.area; cum.append(acc)
    col = me.color_attributes.get("Col")
    vs, fs, uvs, cols = [], [], [], []
    up = Vector((0, 0, 1)); back = Vector((0, 1, 0))
    made = 0; guard = 0
    while made < count and guard < count * 20:
        guard += 1
        t = tris[min(bisect.bisect_left(cum, rnd.random() * acc), len(tris) - 1)]
        a, b, c = (me.vertices[i].co for i in t.vertices)
        u, v = rnd.random(), rnd.random()
        if u + v > 1: u, v = 1 - u, 1 - v
        p = a + (b - a) * u + (c - a) * v; n = t.normal.copy()
        if any((p - Vector(ec)).length < r for ec, r in exclude):
            continue
        head = p.z > 0.5
        if not head and rnd.random() < 0.6:
            continue                                   # braços/canelas: menos mechas
        snout = head and p.y < hy - 0.07
        top = head and p.z > hz + 0.045
        cheek = head and abs(p.x) > 0.055 and p.z < hz - 0.005
        L = 0.008
        if snout: L = 0.0035
        elif cheek: L = 0.017
        elif top: L = 0.011
        elif not head: L = 0.006
        L *= rnd.uniform(0.7, 1.25) * (1 + 0.12 * age)
        comb = (-up * 0.6 + back * 0.8) if not cheek else (Vector((p.x, 0, 0)).normalized() * 0.8 - up * 0.4 + back * 0.2)
        if top: comb = back * 0.9 + up * 0.3
        f = comb - n * comb.dot(n)
        if f.length < 1e-4: f = back - n * back.dot(n)
        f.normalize()
        lift = 0.22 if cheek else 0.14
        d = (f * (1 - lift) + n * lift).normalized(); side = n.cross(d).normalized()
        white = age > 0 and rnd.random() < 0.22 * age
        w = L * rnd.uniform(0.5, 0.7) * (0.35 if white else 1.0); base = p - n * 0.0008
        tip = base + d * L + f * rnd.uniform(-0.2, 0.2) * L
        k = len(vs); vs += [base - side * w * 0.5, base + side * w * 0.5, tip + side * w * 0.1, tip - side * w * 0.1]
        fs.append((k, k + 1, k + 2, k + 3)); uvs.append(((0, 0), (1, 0), (0.6, 1), (0.4, 1)))
        if col:   # cor interpolada no ponto (evita mechas escuras na borda das manchas claras)
            ca_, cb_, cc_ = (Vector(col.data[i].color[:3]) for i in t.vertices)
            m_ = ca_ + (cb_ - ca_) * u + (cc_ - ca_) * v
            cc = (m_.x, m_.y, m_.z, 1.0)
        else:
            cc = (0, 0, 0, 1)
        if white:
            g = rnd.uniform(0.45, 0.8); cc = (max(cc[0], g),) * 3 + (1,)       # fios brancos espalhados
        cols.append(cc); made += 1
    fm = bpy.data.meshes.new("FurCards"); fm.from_pydata([tuple(x) for x in vs], [], fs)
    uvl = fm.uv_layers.new(name="UVMap")
    ca = fm.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
    for fi, poly in enumerate(fm.polygons):
        for j, li in enumerate(poly.loop_indices):
            uvl.data[li].uv = uvs[fi][j]
        for vi in poly.vertices:
            ca.data[vi].color = cols[fi]
    fo = bpy.data.objects.new("FurCards", fm); bpy.context.scene.collection.objects.link(fo)
    return fo


def preview_materials_v2(variant):
    """Avaliação no Blender: pelo = mistura fur/light pela cor de vértice; mechas com alpha; colete com acolchoado."""
    V = VARIANTS_V2[variant]
    card_img = os.path.join(ROOT, "Textures", "T_FurCard.png")
    for name, alpha in (("M_RatFur", False), ("M_RatFurCard", True)):
        m = bpy.data.materials.get(name)
        if not m: continue
        nt = m.node_tree
        for nd in [x for x in nt.nodes if x.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL')]:
            nt.nodes.remove(nd)
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
        mix.inputs[6].default_value = (*V["fur"], 1); mix.inputs[7].default_value = (*V["light"], 1)
        nt.links.new(vc.outputs["Color"], mix.inputs[0]); nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        if alpha:
            tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(card_img, check_existing=True)
            nt.links.new(tx.outputs["Alpha"], bsdf.inputs["Alpha"])
            try: m.surface_render_method = 'DITHERED'
            except Exception: pass
        bsdf.inputs["Roughness"].default_value = 0.8
        if "Sheen Weight" in bsdf.inputs: bsdf.inputs["Sheen Weight"].default_value = 0.05
        m.use_backface_culling = False
    # acolchoado em losango no colete (só preview; na Unreal vira textura normal)
    m = bpy.data.materials.get("M_RatVest")
    if m:
        nt = m.node_tree; bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, math.radians(45), 0); mp.inputs["Scale"].default_value = (70, 70, 70)
        wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'
        wv2 = nt.nodes.new("ShaderNodeTexWave"); wv2.wave_type = 'BANDS'; wv2.bands_direction = 'Z'
        for w in (wv, wv2): w.inputs["Scale"].default_value = 1.0; w.wave_profile = 'SAW'
        mx = nt.nodes.new("ShaderNodeMath"); mx.operation = 'MINIMUM'
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35; bump.inputs["Distance"].default_value = 0.002
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        for w in (wv, wv2): nt.links.new(mp.outputs["Vector"], w.inputs["Vector"])
        nt.links.new(wv.outputs["Fac"], mx.inputs[0]); nt.links.new(wv2.outputs["Fac"], mx.inputs[1])
        nt.links.new(mx.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    m = bpy.data.materials.get("M_RatSkin")
    if m:
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        if "Subsurface Weight" in b.inputs: b.inputs["Subsurface Weight"].default_value = 0.3
    studio(0.4)                                   # luz de estúdio calibrada: cores do material aparecem fiéis
    vs = bpy.context.scene.view_settings; vs.exposure = -1.0
    try: vs.look = "AgX - Punchy"
    except TypeError: pass
