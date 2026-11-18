"""
Ratucho — construtor de personagens rato (Blender 5.3).

Gera SK_Rat_<Variante> com o MESMO esqueleto (nomes de ossos usados pela
animação procedural em C++): root, pelvis, spine, chest, head, ear_l/r,
upperarm_l/r, lowerarm_l/r, hand_l/r, thigh_l/r, calf_l/r, foot_l/r, tail_01..05.

Estilo-alvo: rato de animação 3D (cabeça grande, orelhas enormes em concha,
olhos grandes brilhantes, bochechas, focinho curto e rosado, pelo felpudo).
Unidades em metros. Frente = -Y. Pés em Z=0. Altura ~0,62 m (+orelhas).

Uso (Blender MCP):
    exec(open(r".../rat_builder.py", encoding="utf-8").read())
    build_rat("Pip"); export_rat("Pip")
"""
import bpy, bmesh, math, os
from mathutils import Vector

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"

VARIANTS = {
    # fur: pelo; belly: barriga/focinho; skin: orelha interna/patas/cauda; gear: mochila; strap: alças
    "Pip":  dict(fur=(0.42, 0.27, 0.17), belly=(0.86, 0.72, 0.58), skin=(0.95, 0.6, 0.6), gear=(0.33, 0.42, 0.22),
                 strap=(0.25, 0.16, 0.09), head=1.14, ears=1.06, eyes=1.2, belly_k=1.0, hunch=0.0),
    "Neve": dict(fur=(0.95, 0.94, 0.92), belly=(1.0, 0.98, 0.96), skin=(1.0, 0.66, 0.72), gear=(0.85, 0.45, 0.6),
                 strap=(0.62, 0.28, 0.4), head=1.17, ears=1.12, eyes=1.32, belly_k=0.9, hunch=0.0),
    "Vovo": dict(fur=(0.55, 0.55, 0.56), belly=(0.85, 0.84, 0.82), skin=(0.88, 0.6, 0.58), gear=(0.45, 0.32, 0.2),
                 strap=(0.3, 0.2, 0.12), head=1.08, ears=1.0, eyes=1.0, belly_k=1.18, hunch=1.0),
}


# ---------------------------------------------------------------------------
def _mat(name, rgb, rough=0.6, metal=0.0, spec=0.5, emis=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emis:
        b.inputs["Emission Color"].default_value = (*rgb, 1); b.inputs["Emission Strength"].default_value = emis
    return m


def _act():
    return bpy.context.view_layer.objects.active


def _ell(parts, co, s, seg=40):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1.0, location=co)
    o = _act(); o.scale = s; bpy.ops.object.transform_apply(scale=True); parts.append(o); return o


def _cap(parts, a, b, r, r2=None):
    a, b = Vector(a), Vector(b); d = b - a
    r2 = r if r2 is None else r2
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r, radius2=r2, depth=d.length, location=(a + b) / 2)
    c = _act(); c.rotation_mode = 'QUATERNION'; c.rotation_quaternion = d.to_track_quat('Z', 'Y')
    bpy.ops.object.transform_apply(rotation=True); parts.append(c)
    _ell(parts, a, (r, r, r), 24); _ell(parts, b, (r2, r2, r2), 24)


def _part(name, mat, grp, objs):
    for o in objs:
        o.data.materials.clear(); o.data.materials.append(mat)
        vg = o.vertex_groups.new(name=grp); vg.add(list(range(len(o.data.vertices))), 1.0, 'REPLACE')
        o["rigid"] = True
    return objs


def _sphere(co, s, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1.0, location=co)
    o = _act(); o.scale = s; bpy.ops.object.transform_apply(scale=True); bpy.ops.object.shade_smooth(); return o


def _cup_ear(o, depth):
    """Encurva o disco da orelha (concha), empurrando o centro para trás (+Y local)."""
    me = o.data; bm = bmesh.new(); bm.from_mesh(me)
    c = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    rmax = max((Vector((v.co.x - c.x, 0, v.co.z - c.z)).length for v in bm.verts))
    for v in bm.verts:
        r = Vector((v.co.x - c.x, 0, v.co.z - c.z)).length / rmax
        v.co.y += depth * (1.0 - r * r)
    bm.to_mesh(me); bm.free()


# ---------------------------------------------------------------------------
def build_rat(variant="Pip"):
    V = VARIANTS[variant]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.curves):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)

    H = V["head"]; E = V["ears"]; EY = V["eyes"]; BK = V["belly_k"]; HU = V["hunch"]
    M = {
        "fur": _mat("M_RatFur", V["fur"], 0.85),
        "skin": _mat("M_RatSkin", V["skin"], 0.5),
        "eye": _mat("M_RatEye", (0.02, 0.012, 0.01), 0.04),
        "white": _mat("M_RatWhite", (0.98, 0.97, 0.94), 0.2),
        "nose": _mat("M_RatNose", (0.92, 0.42, 0.48), 0.25),
        "gear": _mat("M_RatGear", V["gear"], 0.7),
        "strap": _mat("M_RatGearDark", V["strap"], 0.55),
        "metal": _mat("M_RatMetal", (0.86, 0.7, 0.32), 0.25, 1.0),
        "whisker": _mat("M_RatWhisker", (0.92, 0.9, 0.86), 0.4),
    }

    # ---- Corpo orgânico (volumes fundidos por voxel remesh) ----------------
    parts = []
    hz = 0.47 + 0.03 * (H - 1)               # altura do centro da cabeça
    hy = -0.02 - 0.02 * HU                   # vovô: cabeça um pouco à frente (corcunda)
    _ell(parts, (0, 0.005, 0.24), (0.102 * BK, 0.09 * BK, 0.108))          # tronco/barriga
    _ell(parts, (0, -0.02, 0.22), (0.09 * BK, 0.078 * BK, 0.088))           # barriga frontal
    _ell(parts, (0, 0.0 + 0.01 * HU, 0.33), (0.082, 0.075, 0.072))         # peito
    _ell(parts, (0, hy * 0.5, 0.39), (0.055, 0.055, 0.05))                 # pescoço
    _ell(parts, (0, hy, hz), (0.118 * H, 0.112 * H, 0.108 * H))            # cabeça grande
    _ell(parts, (0.058 * H, hy - 0.07, hz - 0.035), (0.058, 0.055, 0.05))  # bochecha E
    _ell(parts, (-0.058 * H, hy - 0.07, hz - 0.035), (0.058, 0.055, 0.05)) # bochecha D
    _ell(parts, (0, hy - 0.11, hz - 0.03), (0.05, 0.055, 0.042))           # focinho
    _ell(parts, (0, hy - 0.15, hz - 0.028), (0.03, 0.028, 0.026))          # ponta do focinho
    for s in (1, -1):
        # braços finos (pose segurando a arma à frente)
        _cap(parts, (s * 0.07, 0.0, 0.355), (s * 0.095, -0.04, 0.29), 0.024, 0.021)
        _cap(parts, (s * 0.095, -0.04, 0.29), (s * 0.065, -0.125, 0.28), 0.021, 0.018)
        # coxa grande de rato + canela + calcanhar
        _ell(parts, (s * 0.064, 0.025, 0.145), (0.056, 0.07, 0.074))
        _cap(parts, (s * 0.068, 0.01, 0.095), (s * 0.068, 0.02, 0.04), 0.033, 0.025)
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    body = _act(); body.name = "RatBody"
    rem = body.modifiers.new("Remesh", 'REMESH'); rem.mode = 'VOXEL'; rem.voxel_size = 0.0062
    bpy.ops.object.modifier_apply(modifier=rem.name)
    sm = body.modifiers.new("Smooth", 'CORRECTIVE_SMOOTH'); sm.iterations = 10; sm.factor = 0.5
    bpy.ops.object.modifier_apply(modifier=sm.name)
    dec = body.modifiers.new("Dec", 'DECIMATE'); dec.ratio = 0.3
    bpy.ops.object.modifier_apply(modifier=dec.name)
    bpy.ops.object.shade_smooth()
    body.data.materials.append(M["fur"])

    # ---- Rosto: olhos grandes com brilho, pálpebras, nariz, boca, bigodes ---
    ex = 0.047 * H; ey = hy - 0.092 * H; ez = hz + 0.012
    er = 0.034 * EY
    face = []
    for s in (1, -1):
        e = _sphere((s * ex, ey, ez), (er, er * 0.75, er * 1.08), 32); face += _part("Eye", M["eye"], "head", [e])
        face += _part("EyeHi", M["white"], "head", [_sphere((s * ex - s * er * 0.25, ey - er * 0.62, ez + er * 0.38), (er * 0.3, er * 0.12, er * 0.3), 16)])
        face += _part("EyeHi2", M["white"], "head", [_sphere((s * ex + s * er * 0.2, ey - er * 0.68, ez - er * 0.3), (er * 0.13, er * 0.06, er * 0.13), 12)])
        # pálpebra superior fina (olho bem aberto e alegre, como na referência)
        lid = _sphere((s * ex, ey + 0.006, ez + er * 0.86), (er * 1.06, er * 0.62, er * 0.28), 24)
        face += _part("Lid", M["fur"], "head", [lid])
        # bigodes longos e claros
        for i, (dz, ang) in enumerate(((0.012, 14), (0.0, 2), (-0.012, -10))):
            bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0011, depth=0.13, location=(s * 0.08, hy - 0.14, hz - 0.03 + dz))
            w = _act(); w.rotation_euler = (0, math.radians(90), math.radians(s * (-22 + ang))); bpy.ops.object.transform_apply(rotation=True)
            face += _part("Whisker", M["whisker"], "head", [w])
    face += _part("Nose", M["nose"], "head", [_sphere((0, hy - 0.178, hz - 0.022), (0.02, 0.016, 0.016), 20)])
    bpy.ops.mesh.primitive_torus_add(major_radius=0.016, minor_radius=0.0022, location=(0, hy - 0.163, hz - 0.058))
    mouth = _act(); mouth.rotation_euler = (math.radians(90), 0, 0); bpy.ops.object.transform_apply(rotation=True)
    me = mouth.data; bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > hz - 0.058 + 0.002], context='VERTS'); bm.to_mesh(me); bm.free()
    face += _part("Mouth", M["eye"], "head", [mouth])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, hy - 0.158, hz - 0.075))
    t = _act(); t.scale = (0.018, 0.005, 0.016); bpy.ops.object.transform_apply(scale=True)
    face += _part("Teeth", M["white"], "head", [t])

    # ---- Orelhas enormes em concha ------------------------------------------
    ears = []
    for s, side in ((1, "l"), (-1, "r")):
        R = 0.098 * E
        cx, cy, cz = s * (0.1 * H), hy + 0.015, hz + 0.115 * H
        outer = _sphere((cx, cy, cz), (R, 0.018, R * 1.02), 40)
        _cup_ear(outer, 0.03)
        inner = _sphere((cx, cy - 0.012, cz - 0.004), (R * 0.78, 0.01, R * 0.8), 40)
        _cup_ear(inner, 0.028)
        for o in (outer, inner):
            o.rotation_euler = (math.radians(-6), math.radians(s * -22), math.radians(s * -16)); bpy.ops.object.select_all(action='DESELECT')
            o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.transform_apply(rotation=True)
        ears += _part("Ear", M["fur"], "ear_" + side, [outer]) + _part("EarIn", M["skin"], "ear_" + side, [inner])

    # ---- Mãos e pés rosados com dedinhos ------------------------------------
    paws = []
    for s, side in ((1, "l"), (-1, "r")):
        paws += _part("Hand", M["skin"], "hand_" + side, [_sphere((s * 0.065, -0.135, 0.28), (0.024, 0.022, 0.02))])
        for k in range(3):
            paws += _part("Finger", M["skin"], "hand_" + side, [_sphere((s * (0.055 + k * 0.009), -0.155, 0.275), (0.007, 0.012, 0.007), 12)])
        paws += _part("Foot", M["skin"], "foot_" + side, [_sphere((s * 0.068, -0.04, 0.016), (0.03, 0.068, 0.016))])
        for k in range(4):
            paws += _part("Toe", M["skin"], "foot_" + side, [_sphere((s * (0.052 + k * 0.011), -0.105, 0.012), (0.007, 0.012, 0.007), 12)])

    # ---- Cauda longa afinando -----------------------------------------------
    cu = bpy.data.curves.new("TailCurve", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.016; cu.bevel_resolution = 4; cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER'); pts = [(0, 0.085, 0.16), (0, 0.22, 0.06), (0, 0.4, 0.07), (0.04, 0.55, 0.15), (0.08, 0.62, 0.26)]
    sp.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = sp.bezier_points[i]; bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'; bp.radius = 1.0 - i * 0.21
    tail = bpy.data.objects.new("Tail", cu); bpy.context.scene.collection.objects.link(tail)
    bpy.ops.object.select_all(action='DESELECT'); tail.select_set(True); bpy.context.view_layer.objects.active = tail
    bpy.ops.object.convert(target='MESH'); tail = _act(); tail.data.materials.clear(); tail.data.materials.append(M["skin"])

    # ---- Equipamento tático (mochila com bolsos, alças, cinto, fivela) ------
    gear = []
    def gbox(c, s, m, bev=0.008, grp="chest"):
        bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = _act(); o.scale = s; bpy.ops.object.transform_apply(scale=True)
        b = o.modifiers.new("B", 'BEVEL'); b.width = bev; b.segments = 3; bpy.ops.object.modifier_apply(modifier="B")
        return _part("Gear", m, grp, [o])
    gear += gbox((0, 0.098 + 0.01 * HU, 0.31), (0.13, 0.065, 0.13), M["gear"], 0.02)
    gear += gbox((0, 0.135 + 0.01 * HU, 0.285), (0.09, 0.025, 0.06), M["strap"], 0.008)
    gear += gbox((0.07, 0.11, 0.3), (0.025, 0.05, 0.08), M["gear"], 0.008)
    gear += gbox((-0.07, 0.11, 0.3), (0.025, 0.05, 0.08), M["gear"], 0.008)
    gear += gbox((0, 0.1, 0.38), (0.11, 0.05, 0.02), M["strap"], 0.006)
    for s in (1, -1):
        # alças sobem pelos ombros (só aparecem atrás e no topo; frente limpa para o rosto/barriga)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.07, minor_radius=0.0065, major_segments=40, location=(s * 0.048, 0.04, 0.33))
        st = _act(); st.rotation_euler = (0, math.radians(90), 0); st.scale = (0.9, 0.75, 1.0)
        bpy.ops.object.transform_apply(rotation=True, scale=True); gear += _part("Strap", M["strap"], "chest", [st])
    bpy.ops.mesh.primitive_torus_add(major_radius=0.098 * BK, minor_radius=0.01, major_segments=48, location=(0, -0.0, 0.2))
    belt = _act(); belt.scale = (1.0, 0.92, 1.0); bpy.ops.object.transform_apply(scale=True); gear += _part("Belt", M["strap"], "pelvis", [belt])
    gear += gbox((0, -0.096 * BK, 0.2), (0.03, 0.01, 0.026), M["metal"], 0.003, "pelvis")
    gear += gbox((0.075, -0.05, 0.19), (0.03, 0.03, 0.035), M["gear"], 0.006, "pelvis")

    # ---- Acessórios por personagem ------------------------------------------
    extra = []
    if variant == "Neve":
        # laço na orelha esquerda + cílios
        for dx in (-0.018, 0.018):
            extra += _part("Bow", M["gear"], "ear_l", [_sphere((0.1 * H + dx, hy - 0.01, hz + 0.19 * E), (0.02, 0.01, 0.014), 16)])
        extra += _part("BowKnot", M["strap"], "ear_l", [_sphere((0.1 * H, hy - 0.012, hz + 0.19 * E), (0.008, 0.008, 0.008), 12)])
        for s in (1, -1):
            for k in range(3):
                bpy.ops.mesh.primitive_cylinder_add(vertices=5, radius=0.0012, depth=0.012, location=(s * (ex + (k - 1) * 0.012), ey - 0.01, ez + er * 1.05))
                l = _act(); l.rotation_euler = (math.radians(-35), math.radians(s * (k - 1) * 20), 0); bpy.ops.object.transform_apply(rotation=True)
                extra += _part("Lash", M["eye"], "head", [l])
    if variant == "Vovo":
        # óculos redondos, sobrancelhas fartas e bigodão branco
        glass = _mat("M_RatGlasses", (0.8, 0.65, 0.3), 0.3, 1.0)
        for s in (1, -1):
            bpy.ops.mesh.primitive_torus_add(major_radius=er * 1.25, minor_radius=0.0025, location=(s * ex, ey - er * 0.95, ez))
            g = _act(); g.rotation_euler = (math.radians(90), 0, 0); bpy.ops.object.transform_apply(rotation=True)
            extra += _part("Glasses", glass, "head", [g])
            extra += _part("Brow", M["white"], "head", [_sphere((s * ex, ey - 0.004, ez + er * 1.15), (er * 0.9, er * 0.35, er * 0.32), 16)])
            extra += _part("Stache", M["white"], "head", [_sphere((s * 0.022, hy - 0.168, hz - 0.045), (0.026, 0.012, 0.01), 16)])
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.0022, depth=ex * 0.6, location=(0, ey - er * 0.95, ez))
        br = _act(); br.rotation_euler = (0, math.radians(90), 0); bpy.ops.object.transform_apply(rotation=True)
        extra += _part("Bridge", glass, "head", [br])
        # boina
        extra += _part("Beret", M["gear"], "head", [_sphere((0, hy + 0.01, hz + 0.1), (0.1, 0.095, 0.03), 32)])
    if variant == "Pip":
        # bandana no pescoço
        bpy.ops.mesh.primitive_torus_add(major_radius=0.058, minor_radius=0.012, major_segments=40, location=(0, -0.005, 0.385))
        bd = _act(); extra += _part("Bandana", _mat("M_RatBandana", (0.85, 0.2, 0.15), 0.7), "chest", [bd])

    # ---- UV (pelo) + cor de vértice (barriga/focinho claros) ----------------
    bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.01)
    bpy.ops.object.mode_set(mode='OBJECT')
    me = body.data
    ca = me.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
    def sm_(x, a, b):
        t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
    for v in me.vertices:
        c = v.co
        belly = sm_(-c.y, 0.015, 0.07) * sm_(c.z, 0.1, 0.15) * (1 - sm_(c.z, 0.33, 0.4))
        muzzle = sm_(-(c.y - hy), 0.07, 0.13) * (1 - sm_(abs(c.z - (hz - 0.03)), 0.04, 0.07))
        inner_leg = 0.0
        w = max(belly, muzzle, inner_leg)
        ca.data[v.index].color = (w, w, w, 1.0)

    # ---- Esqueleto -----------------------------------------------------------
    arm = bpy.data.objects.new("Armature", bpy.data.armatures.new("RatArmature")); bpy.context.scene.collection.objects.link(arm)
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT'); eb = arm.data.edit_bones
    def bone(n, h, t, p=None, con=False):
        b = eb.new(n); b.head = h; b.tail = t
        if p: b.parent = eb[p]; b.use_connect = con
    bone("root", (0, 0, 0), (0, 0.08, 0))
    bone("pelvis", (0, 0.005, 0.17), (0, 0.005, 0.27), "root")
    bone("spine", (0, 0.005, 0.27), (0, 0.0, 0.34), "pelvis", True)
    bone("chest", (0, 0.0, 0.34), (0, hy * 0.5, 0.39), "spine", True)
    bone("head", (0, hy * 0.5, 0.39), (0, hy, hz + 0.1), "chest", True)
    for s, n in ((1, "l"), (-1, "r")):
        bone("ear_" + n, (s * 0.07 * H, hy + 0.01, hz + 0.07), (s * 0.12 * H, hy + 0.015, hz + 0.18 * E), "head")
        bone("upperarm_" + n, (s * 0.07, 0.0, 0.355), (s * 0.095, -0.04, 0.29), "chest")
        bone("lowerarm_" + n, (s * 0.095, -0.04, 0.29), (s * 0.065, -0.125, 0.28), "upperarm_" + n, True)
        bone("hand_" + n, (s * 0.065, -0.125, 0.28), (s * 0.065, -0.165, 0.28), "lowerarm_" + n, True)
        bone("thigh_" + n, (s * 0.062, 0.02, 0.17), (s * 0.066, 0.01, 0.10), "pelvis")
        bone("calf_" + n, (s * 0.066, 0.01, 0.10), (s * 0.066, 0.02, 0.035), "thigh_" + n, True)
        bone("foot_" + n, (s * 0.066, 0.02, 0.035), (s * 0.068, -0.1, 0.012), "calf_" + n, True)
    tp = [(0, 0.085, 0.16), (0, 0.19, 0.08), (0, 0.31, 0.06), (0, 0.43, 0.08), (0.03, 0.54, 0.14), (0.08, 0.62, 0.26)]
    prev = "pelvis"
    for i in range(5):
        n = "tail_%02d" % (i + 1); bone(n, tp[i], tp[i + 1], prev, i > 0); prev = n
    bpy.ops.object.mode_set(mode='OBJECT')

    # ---- Camadas de pelo (shells): cópias infladas do corpo com material recortado por ruído ----
    shells = []
    for k, (off, mname) in enumerate(((0.0035, "M_RatFurShell1"), (0.007, "M_RatFurShell2"))):
        sh = body.copy(); sh.data = body.data.copy(); bpy.context.scene.collection.objects.link(sh)
        sh.name = "FurShell%d" % k
        bpy.ops.object.select_all(action='DESELECT'); sh.select_set(True); bpy.context.view_layer.objects.active = sh
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.transform.shrink_fatten(value=off); bpy.ops.object.mode_set(mode='OBJECT')
        sh.data.materials.clear(); sh.data.materials.append(_mat(mname, V["fur"], 0.9))
        shells.append(sh)

    for o in [body, tail] + shells:
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    rigid = face + ears + paws + gear + extra + shells
    bpy.ops.object.select_all(action='DESELECT')
    for o in rigid + [tail]:
        o.select_set(True)
    body.select_set(True); bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = "SK_Rat_" + variant; body.data.name = body.name
    # Garante que partes rígidas de lado (_l/_r) fiquem no osso do lado certo (o join já trocou lados antes).
    names = {g.index: g.name for g in body.vertex_groups}
    pairs = [("ear_l", "ear_r"), ("hand_l", "hand_r"), ("foot_l", "foot_r")]
    for gl, gr in pairs:
        L, R = body.vertex_groups[gl], body.vertex_groups[gr]
        to_l, to_r = [], []
        for v in body.data.vertices:
            w = {names[g.group]: g.weight for g in v.groups}
            if w.get(gl, 0) > 0.99 or w.get(gr, 0) > 0.99:
                (to_l if v.co.x > 0 else to_r).append(v.index)
        L.remove(to_l + to_r); R.remove(to_l + to_r)
        L.add(to_l, 1.0, 'REPLACE'); R.add(to_r, 1.0, 'REPLACE')
    return body


def export_rat(variant):
    body = bpy.data.objects["SK_Rat_" + variant]; arm = bpy.data.objects["Armature"]
    for b in arm.pose.bones:
        b.rotation_mode = 'XYZ'; b.rotation_euler = (0, 0, 0); b.location = (0, 0, 0)
    os.makedirs(ROOT + r"\Blender\Characters", exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=ROOT + r"\Blender\Characters\Rat_%s.blend" % variant)
    bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=ROOT + r"\Export\FBX\SK_Rat_%s.fbx" % variant, use_selection=True, object_types={'ARMATURE', 'MESH'},
        apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', add_leaf_bones=False, bake_anim=False, mesh_smooth_type='FACE',
        primary_bone_axis='Y', secondary_bone_axis='X', colors_type='SRGB', axis_forward='-Z', axis_up='Y')
    return ROOT + r"\Export\FBX\SK_Rat_%s.fbx" % variant
