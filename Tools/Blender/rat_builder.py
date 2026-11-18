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
    # Folha de referência "RAT WAR": Jovem (castanho, bandana vermelha), Rata (creme, lenço roxo/rosa, laço),
    # Veterano (cinza mesclado, lenço verde, goggles). Mesma anatomia/esqueleto; muda cor e acessórios.
    "Pip":  dict(fur=(0.2, 0.11, 0.06), belly=(0.72, 0.55, 0.4), skin=(0.98, 0.58, 0.55), gear=(0.36, 0.22, 0.12),
                 strap=(0.2, 0.12, 0.07), scarf=(0.82, 0.12, 0.1), iris=(0.38, 0.2, 0.07),
                 head=1.14, ears=1.12, eyes=1.12, belly_k=1.0, hunch=0.3),
    "Neve": dict(fur=(0.86, 0.76, 0.64), belly=(0.98, 0.93, 0.86), skin=(1.0, 0.6, 0.62), gear=(0.42, 0.24, 0.45),
                 strap=(0.3, 0.16, 0.12), scarf=(0.62, 0.3, 0.62), iris=(0.32, 0.18, 0.08),
                 head=1.14, ears=1.12, eyes=1.2, belly_k=0.95, hunch=0.3),
    "Vovo": dict(fur=(0.5, 0.47, 0.44), belly=(0.86, 0.84, 0.8), skin=(0.95, 0.6, 0.56), gear=(0.38, 0.25, 0.14),
                 strap=(0.22, 0.14, 0.08), scarf=(0.35, 0.42, 0.2), iris=(0.3, 0.18, 0.08),
                 head=1.12, ears=1.08, eyes=1.0, belly_k=1.12, hunch=0.7),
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
    # location=False: a origem fica no centro da peça, então rotações posteriores giram em torno dela
    # (antes giravam em torno da origem do mundo e jogavam sobrancelhas/pálpebras/orelhas para longe).
    o = _act(); o.scale = s; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); bpy.ops.object.shade_smooth(); return o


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
def add_fur_cards(body, hy, hz, H, count=4200, seed=7, exclude=()):
    """Cartões de pelo penteados sobre a superfície do corpo (técnica de jogo para pelo estilizado).

    Cada mecha é um quad afinado com textura de fios (T_FurCard, alpha). Direção = pente
    (para baixo e para trás), levantada da pele; comprimento varia por região: topete,
    bochechas e peito mais longos; focinho e patas curtos. Cor de vértice copiada do corpo
    (barriga/focinho claros). Pesos do esqueleto vêm depois por Data Transfer.
    """
    import random
    rnd = random.Random(seed)
    me = body.data
    me.calc_loop_triangles()
    tris = list(me.loop_triangles)
    areas = [t.area for t in tris]
    total = sum(areas)
    col_layer = me.color_attributes.get("Col")
    verts_out, faces_out, uvs, cols = [], [], [], []
    up = Vector((0, 0, 1)); back = Vector((0, 1, 0))
    acc = 0.0; cum = []
    for a in areas:
        acc += a; cum.append(acc)
    import bisect
    made = 0
    while made < count:
        r = rnd.random() * total
        ti = min(bisect.bisect_left(cum, r), len(tris) - 1)
        t = tris[ti]
        a, b, c = (me.vertices[i].co for i in t.vertices)
        u, v = rnd.random(), rnd.random()
        if u + v > 1:
            u, v = 1 - u, 1 - v
        p = a + (b - a) * u + (c - a) * v
        n = t.normal.copy()
        if any((p - Vector(ec)).length < er_ for ec, er_ in exclude):
            continue   # sem mechas em cima dos olhos/boca (rosto limpo e expressivo)
        # região -> comprimento da mecha (cm convertidos para m)
        on_head = p.z > hz - 0.09
        snout = on_head and (p.y < hy - 0.1)
        top = on_head and p.z > hz + 0.06
        cheek = on_head and abs(p.x) > 0.07 * H and p.z < hz - 0.01
        chest = (not on_head) and p.y < -0.03 and 0.28 < p.z < 0.4
        L = 0.016
        if snout: L = 0.006
        elif top: L = 0.038
        elif cheek: L = 0.03
        elif chest: L = 0.024
        elif p.z < 0.12: L = 0.01        # pernas/canela: pelo curto
        L *= rnd.uniform(0.75, 1.2)
        # pente: para baixo e para trás, no plano tangente; topete aponta para cima/trás
        comb = (-up * 0.8 + back * 0.6) if not top else (up * 0.7 + back * 0.6)
        if cheek:
            comb = Vector((p.x, 0, 0)).normalized() * 0.8 - up * 0.3
        f = comb - n * comb.dot(n)
        if f.length < 1e-4:
            f = back - n * back.dot(n)
        f.normalize()
        lift = 0.3 if top else (0.12 if snout else 0.18)   # pelo deitado (macio), topete mais levantado
        d = (f * (1 - lift) + n * lift).normalized()
        side = n.cross(d).normalized()
        w = L * rnd.uniform(0.45, 0.65)
        base = p - n * 0.0015
        q0 = base - side * w * 0.5
        q1 = base + side * w * 0.5
        tip = base + d * L + f * rnd.uniform(-0.2, 0.2) * L
        q2 = tip + side * w * 0.12
        q3 = tip - side * w * 0.12
        k = len(verts_out)
        verts_out += [q0, q1, q2, q3]
        faces_out.append((k, k + 1, k + 2, k + 3))
        uvs.append(((0, 0), (1, 0), (0.62, 1), (0.38, 1)))
        cc = (1, 1, 1, 1)
        if col_layer:
            cc = tuple(col_layer.data[t.vertices[0]].color)
        cols.append(cc)
        made += 1
    fm = bpy.data.meshes.new("FurCards")
    fm.from_pydata([tuple(v) for v in verts_out], [], faces_out)
    uvl = fm.uv_layers.new(name="UVMap")
    for fi, poly in enumerate(fm.polygons):
        for j, li in enumerate(poly.loop_indices):
            uvl.data[li].uv = uvs[fi][j]
    ca = fm.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
    for fi, poly in enumerate(fm.polygons):
        for vi in poly.vertices:
            ca.data[vi].color = cols[fi]
    fo = bpy.data.objects.new("FurCards", fm)
    bpy.context.scene.collection.objects.link(fo)
    return fo


def transfer_weights(src, dst):
    """Copia os pesos do esqueleto do corpo para dst (vizinho mais próximo)."""
    for g in src.vertex_groups:
        if g.name not in dst.vertex_groups:
            dst.vertex_groups.new(name=g.name)
    bpy.ops.object.select_all(action='DESELECT'); dst.select_set(True); bpy.context.view_layer.objects.active = dst
    dt = dst.modifiers.new("DT", 'DATA_TRANSFER')
    dt.object = src; dt.use_vert_data = True; dt.data_types_verts = {'VGROUP_WEIGHTS'}; dt.vert_mapping = 'POLYINTERP_NEAREST'
    dt.layers_vgroup_select_src = 'ALL'; dt.layers_vgroup_select_dst = 'NAME'
    bpy.ops.object.modifier_apply(modifier=dt.name)


def build_rat(variant="Pip"):
    V = VARIANTS[variant]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.curves):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)

    H = V["head"]; E = V["ears"]; EY = V["eyes"]; BK = V["belly_k"]; HU = V["hunch"]
    SN = V.get("snout", 0.15)                # alcance do focinho a partir do centro do crânio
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
    _ell(parts, (0, hy, hz), (0.112 * H, 0.112 * H, 0.106 * H))            # crânio grande
    _ell(parts, (0, hy + 0.01, hz + 0.045), (0.09 * H, 0.09 * H, 0.07 * H)) # testa alta
    _ell(parts, (0.062 * H, hy - 0.065, hz - 0.05), (0.062, 0.062, 0.052))  # bochecha E (fofa, baixa)
    _ell(parts, (-0.062 * H, hy - 0.065, hz - 0.05), (0.062, 0.062, 0.052)) # bochecha D
    # focinho de RATO: projetado para frente e levemente para baixo, afinando
    # (curto: a ponta fica ~SN à frente do crânio; antes era longo demais = "cara para frente")
    _ell(parts, (0, hy - 0.085, hz - 0.04), (0.064, 0.066, 0.054))
    _ell(parts, (0, hy - SN + 0.03, hz - 0.045), (0.046, 0.05, 0.04))
    _ell(parts, (0, hy - SN + 0.005, hz - 0.046), (0.03, 0.032, 0.028))
    _ell(parts, (0, hy - 0.11, hz - 0.08), (0.034, 0.042, 0.02))            # queixo/maxilar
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
    # ---- Olhos de personagem: esclera + íris castanha + pupila + 2 brilhos ----
    M["iris"] = _mat("M_RatIris", V.get("iris", (0.36, 0.2, 0.08)), 0.1)
    M["brow"] = _mat("M_RatBrow", tuple(c * 0.62 for c in V["fur"]), 0.85)
    ex = 0.052 * H; ey = hy - 0.083 * H; ez = hz + 0.008
    er = 0.032 * EY
    face = []
    for s in (1, -1):
        d = Vector((s * 0.16, -1.0, 0.03)).normalized()          # olhar para a frente (antes divergia = olhar "doidão")
        c = Vector((s * ex, ey, ez))
        face += _part("Sclera", M["white"], "head", [_sphere(tuple(c), (er, er * 0.85, er * 1.12), 32)])
        # íris e pupila como cúpulas que atravessam a frente da esclera (sem rotação)
        face += _part("Iris", M["iris"], "head", [_sphere(tuple(c + d * er * 0.42), (er * 0.68, er * 0.68, er * 0.74), 32)])
        face += _part("Pupil", M["eye"], "head", [_sphere(tuple(c + d * er * 0.62), (er * 0.4, er * 0.4, er * 0.44), 24)])
        face += _part("EyeHi", M["white"], "head", [_sphere(tuple(c + d * er * 1.0 + Vector((-s * er * 0.18, 0, er * 0.3))), (er * 0.17, er * 0.1, er * 0.17), 16)])
        face += _part("EyeHi2", M["white"], "head", [_sphere(tuple(c + d * er * 1.0 + Vector((s * er * 0.16, 0, -er * 0.26))), (er * 0.08, er * 0.05, er * 0.08), 12)])
        # pálpebra superior: cobre o topo do olho (olhar confiante/atrevido)
        lid = _sphere(tuple(c + Vector((0, 0.004, er * 0.7))), (er * 1.12, er * 0.95, er * 0.42), 24)
        lid.rotation_euler = (math.radians(12), math.radians(s * 12), 0); bpy.ops.object.select_all(action='DESELECT'); lid.select_set(True)
        bpy.context.view_layer.objects.active = lid; bpy.ops.object.transform_apply(rotation=True)
        face += _part("Lid", M["fur"], "head", [lid])
        # sobrancelha marcada, inclinada para dentro (expressão destemida)
        brow = _sphere(tuple(c + Vector((s * er * 0.05, -0.014, er * 1.12))), (er * 0.95, er * 0.36, er * 0.24), 20)
        # ponta interna mais baixa que a externa = olhar destemido/atrevido (não triste)
        brow.rotation_euler = (0, math.radians(-s * 16), 0); bpy.ops.object.select_all(action='DESELECT'); brow.select_set(True)
        bpy.context.view_layer.objects.active = brow; bpy.ops.object.transform_apply(rotation=True)
        face += _part("Brow", M["brow"], "head", [brow])
        # bigodes finos e longos saindo do focinho
        for i, (dz, ang) in enumerate(((0.01, 16), (0.0, 4), (-0.01, -8), (-0.018, -18))):
            bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.0013, radius2=0.0003, depth=0.16, location=(s * 0.085, hy - SN + 0.02, hz - 0.05 + dz))
            w = _act(); w.rotation_euler = (0, math.radians(s * 90), math.radians(s * (-20 + ang))); bpy.ops.object.transform_apply(rotation=True)
            face += _part("Whisker", M["whisker"], "head", [w])
        # tufos de pelo nas bochechas
        for k in range(3):
            bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.014, radius2=0.0, depth=0.04, location=(s * (0.105 * H), hy - 0.055 + k * 0.012, hz - 0.055 - k * 0.012))
            tf = _act(); tf.rotation_euler = (0, math.radians(s * 90), math.radians(s * (k - 1) * 18)); bpy.ops.object.transform_apply(rotation=True)
            face += _part("CheekTuft", M["fur"], "head", [tf])
    # topete de pelo no alto da cabeça (marca do personagem jovem)
    for k, (dx, dy, tilt) in enumerate(((0.0, 0.0, -20), (0.02, 0.012, -35), (-0.02, 0.012, -5), (0.008, 0.03, -45), (-0.012, -0.012, 10))):
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.016, radius2=0.0, depth=0.055, location=(dx, hy + dy + 0.01, hz + 0.115 * H))
        tf = _act(); tf.rotation_euler = (math.radians(tilt), math.radians(dx * 600), 0); bpy.ops.object.transform_apply(rotation=True)
        face += _part("HeadTuft", M["brow"], "head", [tf])
    face += _part("Nose", M["nose"], "head", [_sphere((0, hy - SN - 0.028, hz - 0.04), (0.022, 0.017, 0.017), 20)])
    # boca de canto (sorriso atrevido, assimétrico)
    mz = hz - 0.073
    bpy.ops.mesh.primitive_torus_add(major_radius=0.02, minor_radius=0.0024, location=(0.004, hy - SN + 0.002, mz))
    mouth = _act(); mouth.rotation_euler = (math.radians(90), 0, math.radians(-8)); bpy.ops.object.transform_apply(rotation=True)
    me = mouth.data; bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > mz - 0.002], context='VERTS'); bm.to_mesh(me); bm.free()
    face += _part("Mouth", M["eye"], "head", [mouth])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, hy - SN - 0.006, mz - 0.012))
    t = _act(); t.scale = (0.016, 0.005, 0.014); bpy.ops.object.transform_apply(scale=True)
    face += _part("Teeth", M["white"], "head", [t])

    # ---- Orelhas enormes em concha ------------------------------------------
    ears = []
    for s, side in ((1, "l"), (-1, "r")):
        R = 0.098 * E
        cx, cy, cz = s * (0.135 * H), hy + 0.02, hz + 0.085 * H   # bem afastadas, nas laterais do alto da cabeça
        outer = _sphere((cx, cy, cz), (R, 0.02, R * 1.02), 40)
        _cup_ear(outer, 0.014)
        inner = _sphere((cx, cy - 0.013, cz - 0.004), (R * 0.8, 0.01, R * 0.82), 40)
        _cup_ear(inner, 0.013)
        for o in (outer, inner):
            o.rotation_euler = (math.radians(-5), math.radians(s * -32), math.radians(s * -22)); bpy.ops.object.select_all(action='DESELECT')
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
        # alças descendo pela frente do peito até o cinto (como na referência)
        gear += gbox((s * 0.05, -0.068, 0.3), (0.016, 0.008, 0.11), M["strap"], 0.003)
        gear += gbox((s * 0.05, -0.073, 0.33), (0.022, 0.006, 0.016), M["metal"], 0.002)
        # faixa de couro no pulso
        bpy.ops.mesh.primitive_torus_add(major_radius=0.02, minor_radius=0.006, major_segments=24, location=(s * 0.074, -0.105, 0.282))
        wr = _act(); wr.rotation_euler = (math.radians(90), 0, math.radians(s * -20)); bpy.ops.object.transform_apply(rotation=True)
        gear += _part("Wrap", M["strap"], "lowerarm_" + ("l" if s > 0 else "r"), [wr])
    bpy.ops.mesh.primitive_torus_add(major_radius=0.1 * BK, minor_radius=0.011, major_segments=48, location=(0, -0.0, 0.2))
    belt = _act(); belt.scale = (1.0, 0.92, 1.0); bpy.ops.object.transform_apply(scale=True); gear += _part("Belt", M["strap"], "pelvis", [belt])
    # fivela em forma de QUEIJO (símbolo do jogo)
    M["cheese"] = _mat("M_RatCheeseBuckle", (1.0, 0.72, 0.12), 0.35, 0.2)
    bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=0.022, depth=0.012, location=(0, -0.098 * BK, 0.2))
    bk = _act(); bk.rotation_euler = (math.radians(90), 0, math.radians(90)); bpy.ops.object.transform_apply(rotation=True)
    gear += _part("CheeseBuckle", M["cheese"], "pelvis", [bk])
    for s in (1, -1):
        gear += gbox((s * 0.082, -0.04, 0.185), (0.032, 0.032, 0.04), M["gear"], 0.006, "pelvis")    # bolsinhos do cinto
        gear += gbox((s * 0.082, -0.058, 0.2), (0.034, 0.006, 0.018), M["strap"], 0.003, "pelvis")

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
            extra += _part("Stache", M["white"], "head", [_sphere((s * 0.022, hy - SN + 0.005, hz - 0.052), (0.026, 0.012, 0.01), 16)])
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.0022, depth=ex * 0.6, location=(0, ey - er * 0.95, ez))
        br = _act(); br.rotation_euler = (0, math.radians(90), 0); bpy.ops.object.transform_apply(rotation=True)
        extra += _part("Bridge", glass, "head", [br])
        # boina
        extra += _part("Beret", M["gear"], "head", [_sphere((0, hy + 0.01, hz + 0.1), (0.1, 0.095, 0.03), 32)])
    # bandana/lenço no pescoço + triângulo caído sobre o peito (cor por personagem)
    bmat = _mat("M_RatBandana", V.get("scarf", (0.85, 0.15, 0.12)), 0.75)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.08, minor_radius=0.024, major_segments=40, location=(0, -0.012, 0.372))
    bd = _act(); bd.scale = (1.1, 1.12, 0.8); bpy.ops.object.transform_apply(scale=True); extra += _part("Bandana", bmat, "chest", [bd])
    # triângulo do lenço caído sobre o peito, visível de frente (ponta para baixo)
    bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.07, radius2=0.0, depth=0.012, location=(0, -0.112, 0.33))
    tri = _act(); tri.rotation_euler = (math.radians(82), 0, math.radians(-30)); tri.scale = (1.0, 1.0, 1.0)
    bpy.ops.object.transform_apply(rotation=True)
    # bevel (não subsurf: Catmull-Clark num triângulo de 3 vértices encolhe para uma bolinha)
    sm2 = tri.modifiers.new("Bev", 'BEVEL'); sm2.width = 0.004; sm2.segments = 3; bpy.ops.object.modifier_apply(modifier=sm2.name)
    bpy.ops.object.shade_smooth(); extra += _part("BandanaTri", bmat, "chest", [tri])
    for k in (-1, 1):   # nó
        extra += _part("BandanaKnot", bmat, "chest", [_sphere((k * 0.012, -0.095, 0.37), (0.016, 0.011, 0.014), 12)])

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
        # barriga: faixa central do peito/ventre; focinho: só a ponta e o queixo (cabeça fica da cor do pelo)
        belly = sm_(-c.y, 0.03, 0.075) * sm_(c.z, 0.1, 0.15) * (1 - sm_(c.z, 0.33, 0.38)) * (1 - sm_(abs(c.x), 0.045, 0.08))
        muzzle = sm_(-(c.y - hy), 0.095, 0.135) * (1 - sm_(abs(c.z - (hz - 0.05)), 0.03, 0.055)) * (1 - sm_(abs(c.x), 0.05, 0.075))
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
        bone("ear_" + n, (s * 0.09 * H, hy + 0.02, hz + 0.05), (s * 0.15 * H, hy + 0.02, hz + 0.15 * E), "head")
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
    for k, (off, mname) in enumerate(((0.003, "M_RatFurShell1"),)):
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

    # ---- Pelo: cartões penteados com pesos do corpo ----------------------------
    excl = [((s * ex, ey, ez), er * 1.9) for s in (1, -1)] + [((0, hy - SN, hz - 0.065), 0.035)]
    fur = add_fur_cards(body, hy, hz, H, count=V.get("fur_cards", 4200), exclude=excl)
    fur.data.materials.append(_mat("M_RatFurCard", V["fur"], 0.9))
    transfer_weights(body, fur)
    rigid = face + ears + paws + gear + extra + shells + [fur]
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


def preview_materials(variant):
    """Só para avaliar no Blender: mistura pelo/barriga pela cor de vértice; mechas com alpha."""
    V = VARIANTS[variant]
    card_img = os.path.join(ROOT, "Textures", "T_FurCard.png")
    def setup(name, alpha_tex=False, shell_cut=None):
        m = bpy.data.materials.get(name)
        if not m:
            return
        m.use_nodes = True; nt = m.node_tree
        for nd in [x for x in nt.nodes if x.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL')]:
            nt.nodes.remove(nd)
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        ca = nt.nodes.new("ShaderNodeVertexColor"); ca.layer_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
        mix.inputs[6].default_value = (*V["fur"], 1); mix.inputs[7].default_value = (*V["belly"], 1)
        nt.links.new(ca.outputs["Color"], mix.inputs[0]); nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        if alpha_tex:
            tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(card_img, check_existing=True)
            nt.links.new(tx.outputs["Alpha"], bsdf.inputs["Alpha"])
        if shell_cut is not None:
            tex = nt.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value = 1100.0
            ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = shell_cut; ramp.color_ramp.elements[1].position = shell_cut + 0.02
            nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], bsdf.inputs["Alpha"])
        bsdf.inputs["Roughness"].default_value = 0.75
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = 0.15
        try: m.surface_render_method = 'DITHERED'
        except Exception: pass
        m.use_backface_culling = False
    setup("M_RatFur"); setup("M_RatFurShell1", shell_cut=0.5); setup("M_RatFurCard", alpha_tex=True)
    # orelha interna: um pouco de translucidez (subsurface)
    m = bpy.data.materials.get("M_RatSkin")
    if m:
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        if "Subsurface Weight" in b.inputs:
            b.inputs["Subsurface Weight"].default_value = 0.35


def studio(bright=1.0):
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (0.32, 0.3, 0.29, 1); bg.inputs[1].default_value = 1.0 * bright
    for name, loc, rot, en, col, size in (("Key", (0.7, -1.0, 1.1), (55, 0, 35), 220, (1.0, 0.9, 0.78), 0.7),
                                           ("Rim", (-0.6, 0.9, 1.0), (-50, 0, 210), 160, (1.0, 0.75, 0.55), 0.5),
                                           ("Fill", (-1.0, -0.7, 0.5), (70, 0, -60), 60, (0.85, 0.9, 1.0), 0.9)):
        ld = bpy.data.lights.get(name) or bpy.data.lights.new(name, 'AREA'); ld.energy = en * bright; ld.color = col; ld.size = size
        o = bpy.data.objects.get(name) or bpy.data.objects.new(name, ld)
        if o.name not in sc.collection.objects:
            sc.collection.objects.link(o)
        o.location = loc; o.rotation_euler = tuple(math.radians(a) for a in rot)


PREVIEW_VIEWS = {"front": (0.0, -1, 0.12), "side": (1, 0, 0.1), "q34": (0.7, -1, 0.25), "back": (-0.5, 1, 0.3),
                 "face": (0.25, -1, 0.1), "facefront": (0.0, -1, 0.05)}


def render_views(out_dir, views=("front", "q34", "back"), res=(640, 720), full=((0, -0.03, 0.36), 2.0), face_t=((0, -0.08, 0.46), 1.0)):
    """Renderiza vistas de avaliação (EEVEE) para PNG em out_dir. 'face' é um close do rosto."""
    sc = bpy.context.scene
    cam = bpy.data.objects.get("PrevCam") or bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam"))
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    sc.camera = cam; sc.render.resolution_x, sc.render.resolution_y = res
    try: sc.render.engine = 'BLENDER_EEVEE'
    except TypeError: pass
    sc.eevee.taa_render_samples = 32
    files = []
    for name in views:
        v = Vector(PREVIEW_VIEWS[name]).normalized()
        tgt, dist, lens = (Vector(face_t[0]), face_t[1], 70) if name.startswith("face") else (Vector(full[0]), full[1], 70)
        cam.data.lens = lens; cam.location = tgt + v * dist
        cam.rotation_euler = (-v).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(out_dir, "rat_%s.png" % name); bpy.ops.render.render(write_still=True)
        files.append(sc.render.filepath)
    return files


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
