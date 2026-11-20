"""RATAZANA — ratos novos modelados do zero (limpos, simétricos, sem roupa).

Corpo: metaballs (junções macias como escultura) -> malha -> remesh por voxel -> alisado.
Partes separadas e limpas: orelhas (concha), olhos (esclera + íris + brilho), nariz, dentes, bigodes, rabo.
Pose de referência em "A" (braços afastados do corpo): roupas não atravessam e o esqueleto fica fácil.
Escala: 1 unidade = 1 m, ~0,75 m de altura com as orelhas, pés em z = 0, frente para -Y.

Uso (MCP do Blender):  exec(open(r".../rat_model.py").read()); build_all(); preview(...)
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
OUT = os.path.join(ROOT, "Blender", "Characters", "RatNew")
RATS = ("Pedrinho", "Nina", "Juno")

# proporções por personagem (multiplicadores sobre o rato base)
STYLE = {
    "Pedrinho": dict(head=1.0, belly=1.0, muzzle=1.0, ears=1.0, eye=1.0, x=-0.9),
    "Nina":     dict(head=1.03, belly=0.9, muzzle=0.92, ears=1.06, eye=1.08, x=0.0),
    "Juno":     dict(head=0.98, belly=1.12, muzzle=1.08, ears=0.96, eye=0.9, x=0.9),
}


def _ctx():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    return dict(window=win, area=area, region=next(r for r in area.regions if r.type == "WINDOW"), screen=win.screen)


def _apply_all(ob):
    with bpy.context.temp_override(**_ctx(), object=ob, active_object=ob, selected_objects=[ob]):
        for m in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)


def _body_metaball(name, st):
    """Elementos do corpo (bolas e elipsoides que se fundem). Coordenadas para x >= 0 são espelhadas."""
    mb = bpy.data.metaballs.new(name + "_MB")
    mb.resolution = 0.006; mb.render_resolution = 0.006; mb.threshold = 0.6
    ob = bpy.data.objects.new(name + "_MB", mb); bpy.context.scene.collection.objects.link(ob)
    H, B, M = st["head"], st["belly"], st["muzzle"]

    # a superfície do metaball fica a ~60% do raio: compensa (corpo x1,55; membros x1,4)
    def el(co, r, s=(1, 1, 1), stiff=2.0, mirror=False, k=1.55):
        r = r * k
        for sx in ((1, -1) if mirror and abs(co[0]) > 1e-4 else (1,)):
            e = mb.elements.new(type="ELLIPSOID")
            e.co = (co[0] * sx, co[1], co[2]); e.radius = r; e.stiffness = stiff
            e.size_x, e.size_y, e.size_z = s

    def limb(a, b, r0, r1, n=6, stiff=2.0):
        for i in range(n + 1):
            t = i / n
            p = [a[k] + (b[k] - a[k]) * t for k in range(3)]
            el(p, r0 + (r1 - r0) * t, stiff=stiff, mirror=True, k=1.4)

    # cabeça grande e redonda, bochechas, focinho curto
    el((0, -0.005, 0.53), 0.135 * H, (1.12, 1.0, 0.98), 2.2)
    el((0.068 * H, -0.07 * H, 0.47), 0.07 * H, (1, 1, 0.9), 2.0, mirror=True)       # bochechas
    el((0, -0.135 * H, 0.475), 0.06 * M, (1.05, 1.25, 0.85), 2.4)                    # focinho
    el((0, -0.19 * H * M, 0.478), 0.034 * M, (1.1, 1.0, 0.95), 2.6)                  # ponta do focinho
    el((0, -0.11 * H, 0.43), 0.045 * M, (1.2, 1.0, 0.7), 2.2)                        # queixo
    # pescoço, peito, barriga em pera, quadril
    el((0, 0.0, 0.4), 0.082, (1.15, 1.0, 0.95), 2.0)
    el((0, 0.0, 0.33), 0.095 * B, (1.1, 0.95, 1.0), 2.0)
    el((0, -0.01, 0.245), 0.115 * B, (1.08, 0.95, 1.0), 2.0)
    el((0, 0.015, 0.175), 0.105 * B, (1.12, 1.0, 0.85), 2.0)
    # coxas fortes de roedor, canela, pés grandes
    el((0.072, 0.012, 0.15), 0.07, (0.95, 1.15, 1.05), 2.0, mirror=True)
    limb((0.08, 0.0, 0.1), (0.085, 0.01, 0.045), 0.033, 0.028)
    el((0.088, -0.045, 0.022), 0.034, (1.05, 2.3, 0.62), 2.6, mirror=True)           # pé
    for dx in (-0.016, 0.0, 0.016):                                                   # dedinhos
        el((0.088 + dx, -0.118, 0.016), 0.012, (1, 1.2, 0.8), 3.0, mirror=True)
    # braços em "A", mãozinhas com 3 dedos
    limb((0.085, -0.005, 0.35), (0.15, -0.01, 0.27), 0.03, 0.025)                    # braço
    limb((0.15, -0.01, 0.27), (0.168, -0.04, 0.2), 0.024, 0.021)                     # antebraço
    el((0.17, -0.048, 0.178), 0.026, (0.9, 1.0, 1.1), 2.6, mirror=True)               # mão
    for dx, dz in ((-0.012, -0.022), (0.0, -0.027), (0.012, -0.022)):
        el((0.17 + dx, -0.055, 0.178 + dz), 0.009, (1, 1, 1.4), 3.0, mirror=True)    # dedos
    return ob


def _to_mesh(ob, name, voxel=0.0042, smooth=6):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    body = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(body)
    bpy.data.objects.remove(ob, do_unlink=True)
    rm = body.modifiers.new("Remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = voxel
    sm = body.modifiers.new("Smooth", "CORRECTIVE_SMOOTH"); sm.iterations = smooth; sm.use_only_smooth = True
    _apply_all(body)
    dec = body.modifiers.new("Dec", "DECIMATE"); dec.ratio = min(1.0, 26000 / max(1, len(body.data.polygons)))
    _apply_all(body)
    for p in body.data.polygons:
        p.use_smooth = True
    return body


def _ear(name, side, st):
    """Orelha grande em concha: disco achatado, com a frente afundada."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    E = st["ears"]
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.1 * E, v.co.y * 0.022, v.co.z * 0.105 * E))
        r2 = (v.co.x / (0.1 * E)) ** 2 + (v.co.z / (0.105 * E)) ** 2
        if v.co.y < 0:                       # concha: a frente afunda no meio
            v.co.y += 0.03 * max(0.0, 1.0 - r2)
        v.co.y -= 0.012 * max(0.0, 1.0 - r2)   # borda grossa e um pouco curvada
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.radians(-10), math.radians(-24 * side), math.radians(-8 * side))   # concha virada para a frente
    ob.location = (0.118 * side * st["head"], 0.02, 0.655 * st["head"] + (st["head"] - 1) * 0.2)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def _sphere(name, co, r, seg=32):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob.location = co
    for p in me.polygons:
        p.use_smooth = True
    return ob


def _tail(name, st):
    """Rabo comprido e fino, em S, saindo de trás do quadril."""
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    sp = cu.splines.new("BEZIER"); pts = [(0, 0.1, 0.13), (0, 0.24, 0.07), (0.06, 0.38, 0.05), (0.02, 0.5, 0.12), (-0.05, 0.56, 0.2)]
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"
    cu.bevel_depth = 0.016; cu.bevel_resolution = 4; cu.resolution_u = 16
    sp.bezier_points[0].radius = 1.3
    for i, bp in enumerate(sp.bezier_points):
        bp.radius = 1.3 * (1.0 - i / len(pts)) + 0.15
    ob = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); bpy.data.objects.remove(ob, do_unlink=True)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def _whiskers(name, st, side):
    bm = bmesh.new()
    for k, (dz, ang) in enumerate(((0.012, 12), (0.0, 0), (-0.012, -12))):
        start = Vector((0.03 * side, -0.185 * st["muzzle"], 0.468 + dz))
        d = Vector((math.cos(math.radians(ang)) * side, 0.15, math.sin(math.radians(ang)))).normalized()
        prev = None
        for i in range(9):
            t = i / 8
            c = start + d * (0.13 * t) + Vector((0, 0, -0.012 * t * t))
            ring = []
            for j in range(4):
                a = j * math.pi / 2
                r = 0.0016 * (1 - 0.8 * t)
                ring.append(bm.verts.new(c + Vector((0, math.cos(a) * r, math.sin(a) * r))))
            if prev:
                for j in range(4):
                    bm.faces.new((prev[j], prev[(j + 1) % 4], ring[(j + 1) % 4], ring[j]))
            prev = ring
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def build_rat(name):
    st = STYLE[name]
    parts = {}
    body = _to_mesh(_body_metaball(name, st), name + "_Body")
    parts["body"] = body
    parts["ears"] = [_ear(name + "_Ear_L", 1, st), _ear(name + "_Ear_R", -1, st)]
    H, M, EY = st["head"], st["muzzle"], st["eye"]
    eye_r = 0.042 * EY
    parts["eyes"] = [_sphere(name + "_Eye_" + s, (0.062 * sd * H, -0.112 * H, 0.548), eye_r) for s, sd in (("L", 1), ("R", -1))]
    parts["nose"] = _sphere(name + "_Nose", (0, -0.222 * H * M, 0.49), 0.02, 24)
    parts["nose"].scale = (1.2, 0.9, 0.85)
    parts["teeth"] = []
    for sd in (1, -1):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector((v.co.x * 0.012, v.co.y * 0.006, v.co.z * 0.016))
        me = bpy.data.meshes.new(name + "_Tooth"); bm.to_mesh(me); bm.free()
        t = bpy.data.objects.new(name + "_Tooth", me); bpy.context.scene.collection.objects.link(t)
        t.location = (0.0065 * sd, -0.188 * H * M, 0.442)
        bv = t.modifiers.new("b", "BEVEL"); bv.width = 0.002; bv.segments = 2
        parts["teeth"].append(t)
    parts["whiskers"] = [_whiskers(name + "_Whisk_" + s, st, sd) for s, sd in (("L", 1), ("R", -1))]
    parts["tail"] = _tail(name + "_Tail", st)
    return parts


# ---------------------------------------------------------------------------- cores e textura

PALETTE = {
    #            pelo                  barriga/focinho       pele rosa            íris                 bigode
    "Pedrinho": ((0.50, 0.32, 0.19), (0.95, 0.84, 0.68), (0.96, 0.62, 0.60), (0.36, 0.20, 0.08), (0.12, 0.08, 0.05)),
    "Nina":     ((0.90, 0.80, 0.66), (1.00, 0.96, 0.90), (0.98, 0.66, 0.66), (0.20, 0.42, 0.75), (0.30, 0.24, 0.20)),
    "Juno":     ((0.52, 0.50, 0.49), (0.86, 0.85, 0.83), (0.90, 0.62, 0.62), (0.62, 0.42, 0.10), (0.92, 0.92, 0.90)),
}


def _smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-6)))
    return t * t * (3 - 2 * t)


def _lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _lin(c):
    """Paleta em sRGB -> linear (o bake grava em sRGB; sem isso tudo ficava claro demais)."""
    return tuple(((k + 0.055) / 1.055) ** 2.4 if k > 0.04045 else k / 12.92 for k in c)


def _set_colors(ob, fn):
    """Cor por canto de face: fn(posição no mundo, normal) -> (r, g, b, fur) onde fur = 1 no pelo."""
    me = ob.data
    col = me.color_attributes.get("Col") or me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    fur = me.color_attributes.get("Fur") or me.color_attributes.new("Fur", "FLOAT_COLOR", "CORNER")
    mw = ob.matrix_world; nm = mw.to_3x3().inverted().transposed()
    vals, furv = [], []
    for p in me.polygons:
        n = (nm @ p.normal).normalized()
        for li in p.loop_indices:
            v = mw @ me.vertices[me.loops[li].vertex_index].co
            r, g, b, f = fn(v, n)
            r, g, b = _lin((r, g, b))
            vals += [r, g, b, 1.0]; furv += [f, f, f, 1.0]
    col.data.foreach_set("color", vals); fur.data.foreach_set("color", furv)
    me.color_attributes.active_color = col


def _eyelid(name, eye, r):
    """Pálpebra de cima: casca de esfera um pouco maior cobrindo o topo do olho (dá expressão)."""
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=r * 1.07)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < r * 0.62], context="VERTS")
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob.location = eye.location; ob.rotation_euler = (math.radians(-14), 0, 0)
    sol = ob.modifiers.new("s", "SOLIDIFY"); sol.thickness = 0.004; sol.offset = 1
    _apply_all(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def _tuft(name, base, direction, length, width, n=7, curl=0.0):
    """Tufo de pelo (sobrancelha, bigode, cílios): leque de mechas finas e pontudas."""
    bm = bmesh.new()
    d = Vector(direction).normalized()
    side = d.cross(Vector((0, 0, 1))).normalized() if abs(d.z) < 0.9 else Vector((1, 0, 0))
    for k in range(n):
        off = side * (width * (k / max(n - 1, 1) - 0.5))
        dd = (d + side * 0.25 * (k / max(n - 1, 1) - 0.5)).normalized()
        prev = None
        for i in range(6):
            t = i / 5
            c = Vector(base) + off + dd * length * t + Vector((0, 0, -curl * t * t))
            r = 0.0045 * (1 - 0.85 * t)
            ring = [bm.verts.new(c + side * math.cos(a) * r + Vector((0, 0, 1)) * math.sin(a) * r) for a in (0, 2.1, 4.2)]
            if prev:
                for j in range(3):
                    bm.faces.new((prev[j], prev[(j + 1) % 3], ring[(j + 1) % 3], ring[j]))
            prev = ring
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def dress_face(name, parts):
    """Pálpebras e os traços de cada um (cílios da Nina; sobrancelhas e bigodão do Juno)."""
    st = STYLE[name]
    eye_r = 0.042 * st["eye"]
    parts["lids"] = [_eyelid(name + "_Lid_" + s, e, eye_r) for s, e in zip("LR", parts["eyes"])]
    parts["tufts"] = []
    for sd, e in ((1, parts["eyes"][0]), (-1, parts["eyes"][1])):
        c = Vector(e.location)
        if name == "Nina":   # cílios curvos saindo do canto de fora
            parts["tufts"].append(_tuft(name + "_Lash", c + Vector((0.03 * sd, -0.012, 0.03)), (0.9 * sd, -0.3, 0.6), 0.03, 0.03, 4, 0.004))
        if name == "Juno":   # sobrancelhas grossas
            parts["tufts"].append(_tuft(name + "_Brow", c + Vector((0.0, -0.02, 0.05)), (0.9 * sd, -0.2, 0.25), 0.05, 0.04, 9, 0.006))
    if name == "Juno":       # bigodão branco
        for sd in (1, -1):
            parts["tufts"].append(_tuft(name + "_Stache", (0.012 * sd, -0.205 * st["muzzle"], 0.462), (0.8 * sd, -0.25, -0.35), 0.07, 0.03, 10, 0.012))
    return parts


def paint(name, parts):
    fur, light, pink, iris, whisk = PALETTE[name]
    st = STYLE[name]
    H, M = st["head"], st["muzzle"]
    ox = 0.0   # cada rato é montado na origem

    def body_fn(v, n):
        x, y, z = v.x - ox, v.y, v.z
        c = fur
        # barriga clara (frente do tronco), focinho e bochechas claros
        belly = _smooth(0.0, 1.0, 1.0 - ((x / 0.1) ** 2 + ((y + 0.07) / 0.09) ** 2 + ((z - 0.25) / 0.14) ** 2)) * _smooth(0.0, 0.3, -n.y)
        muzzle = _smooth(0.0, 1.0, 1.0 - ((x / 0.085) ** 2 + ((y + 0.16 * H) / 0.08) ** 2 + ((z - 0.455) / 0.05) ** 2))
        c = _lerp(c, light, max(belly, muzzle))
        # costas e topo da cabeça um pouco mais escuros (volume)
        c = _lerp(c, tuple(k * 0.82 for k in fur), _smooth(0.0, 0.6, n.y) * (1 - max(belly, muzzle)) * 0.6)
        # mãos e pés rosados
        skin = 0.0
        for hx, hy, hz, rr in ((0.17, -0.05, 0.17, 0.045), (0.088, -0.07, 0.02, 0.06)):
            skin = max(skin, 1.0 - _smooth(rr * 0.55, rr, math.sqrt((abs(x) - hx) ** 2 + ((y - hy) * (0.6 if hz < 0.1 else 1)) ** 2 + (z - hz) ** 2)))
        c = _lerp(c, pink, skin)
        return (*c, 1.0 - skin)

    _set_colors(parts["body"], body_fn)
    for e in parts["ears"]:
        cx = e.location.x
        inv = e.matrix_world.inverted(); E = st["ears"]
        def ear_fn(v, n, inv=inv, E=E):
            l = inv @ v                       # espaço da orelha: y < 0 é o lado de dentro (concha)
            r2 = (l.x / (0.1 * E)) ** 2 + (l.z / (0.105 * E)) ** 2
            inner = (1.0 if l.y < 0.004 else 0.0) * (1.0 - _smooth(0.55, 0.8, r2))
            return (*_lerp(fur, pink, inner * 0.95), 1.0 - inner)
        _set_colors(e, ear_fn)
    _set_colors(parts["tail"], lambda v, n: (*_lerp(pink, tuple(k * 0.85 for k in pink), 0.5 + 0.5 * math.sin(v.y * 160)), 0.0))
    _set_colors(parts["nose"], lambda v, n: (0.85, 0.42, 0.45, 0.0))
    for t in parts["teeth"]:
        _set_colors(t, lambda v, n: (0.98, 0.95, 0.86, 0.0))
    for w in parts["whiskers"]:
        _set_colors(w, lambda v, n: (*whisk, 0.0))
    for lid in parts.get("lids", []):
        _set_colors(lid, lambda v, n: (*fur, 1.0))
    for t in parts.get("tufts", []):
        tc = (0.95, 0.95, 0.93) if "Stache" in t.name or "Brow" in t.name else ((0.08, 0.05, 0.04) if "Lash" in t.name else fur)
        _set_colors(t, lambda v, n, tc=tc: (*tc, 0.6))
    for e in parts["eyes"]:
        c0 = Vector(e.location)
        _set_colors(e, lambda v, n: (0.97, 0.97, 0.98, 0.0))
        # direção de cada ponto do olho no "quadro do olhar" (olhar = -Y): a íris é desenhada por pixel no bake
        look = Vector((-0.12 if c0.x - ox > 0 else 0.12, -1.0, 0.08)).normalized()
        R = look.rotation_difference(Vector((0, -1, 0))).to_matrix()
        me = e.data; mw = e.matrix_world
        eye = me.color_attributes.get("Eye") or me.color_attributes.new("Eye", "FLOAT_COLOR", "POINT")
        vals = []
        for v in me.vertices:
            d = (R @ ((mw @ v.co) - c0)).normalized()
            vals += [d.x, d.y, d.z, 1.0]
        eye.data.foreach_set("color", vals)
        continue

        def eye_fn(v, n, c0=c0):
            d = (v - c0).normalized()
            # olha um pouquinho para dentro e para cima (simpático)
            look = Vector((-0.12 if c0.x - ox > 0 else 0.12, -1.0, 0.08)).normalized()
            a = math.degrees(math.acos(max(-1.0, min(1.0, d.dot(look)))))
            if a < 13:
                c = (0.02, 0.015, 0.015)                               # pupila
            elif a < 27:
                k = (a - 13) / 14
                c = _lerp(tuple(min(1, x * 1.6) for x in iris), iris, k)   # íris com degradê
            elif a < 29.5:
                c = (0.05, 0.04, 0.04)                                 # aro escuro
            else:
                c = (0.97, 0.97, 0.98)                                 # esclera
            # brilho (reflexo) no alto da pupila
            hl = (Vector((0.35, -0.9, 0.45)).normalized())
            if math.degrees(math.acos(max(-1.0, min(1.0, d.dot(hl))))) < 6:
                c = (1.0, 1.0, 1.0)
            return (*c, 0.0)
        _set_colors(e, eye_fn)


def assemble(name, parts):
    """Junta tudo num objeto só (um material) e desembrulha a UV."""
    objs = [parts["body"], *parts["ears"], *parts["eyes"], parts["nose"], *parts["teeth"], *parts["whiskers"], parts["tail"],
            *parts.get("lids", []), *parts.get("tufts", [])]
    for o in objs:
        for m in list(o.modifiers):
            pass
        _apply_all(o)
    with bpy.context.temp_override(**_ctx(), active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
        bpy.ops.object.join()
    ob = objs[0]; ob.name = name; ob.data.name = name
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    with bpy.context.temp_override(**_ctx()):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
        bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def bake_textures(ob, name, size=2048):
    """Cor (com fios de pelo), normal (relevo dos fios) e RM (G = rugosidade) na UV do rato."""
    tex_dir = os.path.join(ROOT, "Textures", "Characters", "RatNew")
    os.makedirs(tex_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 4
    try:
        sc.cycles.device = "GPU"
    except Exception:
        pass
    bk = sc.render.bake; bk.use_selected_to_active = False; bk.margin = 8; bk.target = "IMAGE_TEXTURES"
    mat = bpy.data.materials.new("M_Bake_" + name); mat.use_nodes = True; nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    col = nt.nodes.new("ShaderNodeAttribute"); col.attribute_name = "Col"
    furm = nt.nodes.new("ShaderNodeAttribute"); furm.attribute_name = "Fur"
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # fios de pelo: ruído esticado (mais fino na vertical do corpo)
    mapn = nt.nodes.new("ShaderNodeMapping"); mapn.inputs["Scale"].default_value = (90.0, 90.0, 14.0)
    nt.links.new(tc.outputs["Object"], mapn.inputs["Vector"])
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 6.0; noise.inputs["Detail"].default_value = 8.0
    nt.links.new(mapn.outputs["Vector"], noise.inputs["Vector"])
    # cor: base * (0,9..1,1) só no pelo
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.86; mr.inputs["To Max"].default_value = 1.12
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    sepf = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(furm.outputs["Color"], sepf.inputs["Color"])
    lerpf = nt.nodes.new("ShaderNodeMix"); lerpf.data_type = "FLOAT"; lerpf.inputs[2].default_value = 1.0
    nt.links.new(sepf.outputs[0], lerpf.inputs["Factor"]); nt.links.new(mr.outputs["Result"], lerpf.inputs[3])
    mulc = nt.nodes.new("ShaderNodeMix"); mulc.data_type = "RGBA"; mulc.blend_type = "MULTIPLY"; mulc.inputs["Factor"].default_value = 1.0
    nt.links.new(col.outputs["Color"], mulc.inputs[6])
    grey = nt.nodes.new("ShaderNodeCombineColor")
    for k in range(3):
        nt.links.new(lerpf.outputs[0], grey.inputs[k])
    nt.links.new(grey.outputs["Color"], mulc.inputs[7])
    # olhos: pupila, íris (degradê), aro escuro, esclera e brilho, calculados por pixel a partir do atributo "Eye"
    iris = _lin(PALETTE[name][3])
    eyea = nt.nodes.new("ShaderNodeAttribute"); eyea.attribute_name = "Eye"
    eyen = nt.nodes.new("ShaderNodeVectorMath"); eyen.operation = "NORMALIZE"; nt.links.new(eyea.outputs["Vector"], eyen.inputs[0])
    sepe = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(eyen.outputs["Vector"], sepe.inputs[0])
    negy = nt.nodes.new("ShaderNodeMath"); negy.operation = "MULTIPLY"; negy.inputs[1].default_value = -1.0
    nt.links.new(sepe.outputs["Y"], negy.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB"); nt.links.new(negy.outputs[0], ramp.inputs["Fac"])
    cr = ramp.color_ramp; cr.interpolation = "LINEAR"
    light_iris = tuple(min(1.0, k * 1.7 + 0.08) for k in iris)
    stops = [(0.0, (0.97, 0.97, 0.98)), (0.864, (0.97, 0.97, 0.98)), (0.868, (0.05, 0.04, 0.04)), (0.887, (0.05, 0.04, 0.04)),
             (0.891, iris), (0.958, light_iris), (0.962, (0.02, 0.015, 0.015)), (1.0, (0.02, 0.015, 0.015))]
    cr.elements[0].position = stops[0][0]; cr.elements[0].color = (*stops[0][1], 1)
    cr.elements[1].position = stops[-1][0]; cr.elements[1].color = (*stops[-1][1], 1)
    for pos, c in stops[1:-1]:
        el_ = cr.elements.new(pos); el_.color = (*c, 1)
    hl = nt.nodes.new("ShaderNodeVectorMath"); hl.operation = "DOT_PRODUCT"; hl.inputs[1].default_value = Vector((0.3, -0.88, 0.37)).normalized()
    nt.links.new(eyen.outputs["Vector"], hl.inputs[0])
    hlm = nt.nodes.new("ShaderNodeMapRange"); hlm.inputs["From Min"].default_value = 0.993; hlm.inputs["From Max"].default_value = 0.996
    nt.links.new(hl.outputs["Value"], hlm.inputs["Value"])
    eyec = nt.nodes.new("ShaderNodeMix"); eyec.data_type = "RGBA"; eyec.inputs[7].default_value = (1, 1, 1, 1)
    nt.links.new(hlm.outputs["Result"], eyec.inputs["Factor"]); nt.links.new(ramp.outputs["Color"], eyec.inputs[6])
    eyemask = nt.nodes.new("ShaderNodeMath"); eyemask.operation = "GREATER_THAN"; eyemask.inputs[1].default_value = 0.5
    nt.links.new(eyea.outputs["Alpha"], eyemask.inputs[0])
    final = nt.nodes.new("ShaderNodeMix"); final.data_type = "RGBA"
    nt.links.new(eyemask.outputs[0], final.inputs["Factor"]); nt.links.new(mulc.outputs[2], final.inputs[6]); nt.links.new(eyec.outputs[2], final.inputs[7])
    em = nt.nodes.new("ShaderNodeEmission")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35; bump.inputs["Distance"].default_value = 0.002
    mulb = nt.nodes.new("ShaderNodeMath"); mulb.operation = "MULTIPLY"
    nt.links.new(noise.outputs["Fac"], mulb.inputs[0]); nt.links.new(sepf.outputs[0], mulb.inputs[1])
    nt.links.new(mulb.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    # rugosidade: pelo 0,85, pele 0,5, olhos/nariz brilhantes
    rough = nt.nodes.new("ShaderNodeMapRange"); rough.inputs["To Min"].default_value = 0.32; rough.inputs["To Max"].default_value = 0.85
    nt.links.new(sepf.outputs[0], rough.inputs["Value"])
    img = nt.nodes.new("ShaderNodeTexImage")
    ob.data.materials.clear(); ob.data.materials.append(mat)
    outs = {}
    for kind in ("D", "N", "RM"):
        im = bpy.data.images.new("T_%s_%s" % (name, kind), size, size, alpha=False, float_buffer=(kind != "D"))
        if kind != "D":
            im.colorspace_settings.name = "Non-Color"
        img.image = im; nt.nodes.active = img
        for l in list(out.inputs["Surface"].links):
            nt.links.remove(l)
        if kind == "D":
            nt.links.new(final.outputs[2], em.inputs["Color"]); nt.links.new(em.outputs[0], out.inputs["Surface"]); btype = "EMIT"
        elif kind == "N":
            nt.links.new(bsdf.outputs[0], out.inputs["Surface"]); btype = "NORMAL"
        else:
            comb = nt.nodes.new("ShaderNodeCombineColor"); comb.inputs[0].default_value = 1.0
            nt.links.new(rough.outputs["Result"], comb.inputs[1])
            for l in list(em.inputs["Color"].links):
                nt.links.remove(l)
            nt.links.new(comb.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs[0], out.inputs["Surface"]); btype = "EMIT"
        with bpy.context.temp_override(**_ctx(), active_object=ob, object=ob, selected_objects=[ob]):
            bpy.ops.object.bake(type=btype)
        p = os.path.join(tex_dir, "T_%s_%s.png" % (name, kind))
        im.filepath_raw = p; im.file_format = "PNG"; im.save()
        outs[kind] = im
    # material de visualização com as texturas (para o render de prévia e o FBX)
    view = bpy.data.materials.new("M_" + name); view.use_nodes = True; vt = view.node_tree
    pb = next(n for n in vt.nodes if n.type == "BSDF_PRINCIPLED")
    td = vt.nodes.new("ShaderNodeTexImage"); td.image = outs["D"]; vt.links.new(td.outputs["Color"], pb.inputs["Base Color"])
    tn = vt.nodes.new("ShaderNodeTexImage"); tn.image = outs["N"]
    nmap = vt.nodes.new("ShaderNodeNormalMap"); vt.links.new(tn.outputs["Color"], nmap.inputs["Color"]); vt.links.new(nmap.outputs["Normal"], pb.inputs["Normal"])
    trm = vt.nodes.new("ShaderNodeTexImage"); trm.image = outs["RM"]
    sp = vt.nodes.new("ShaderNodeSeparateColor"); vt.links.new(trm.outputs["Color"], sp.inputs["Color"]); vt.links.new(sp.outputs[1], pb.inputs["Roughness"])
    ob.data.materials.clear(); ob.data.materials.append(view)
    return outs


def closeup(prefix, center=(0, 0, 0.37), scale=0.85, res=(480, 560)):
    """Prévia (EEVEE): frente, 3/4 e lado, câmera ortográfica."""
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "Standard"
    if not sc.world:
        sc.world = bpy.data.worlds.new("W")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.32, 0.33, 0.37, 1); bg.inputs[1].default_value = 0.7
    cam = bpy.data.objects.get("PrevCam")
    if not cam:
        cam = bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam")); sc.collection.objects.link(cam)
        for nm, rot, en in (("PK", (0.85, 0.15, -0.5), 3.0), ("PF", (1.1, 0.0, 2.4), 1.0), ("PR", (-0.6, 0.0, 3.0), 1.8)):
            ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en
            lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.rotation_euler = rot
    sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = scale
    C = Vector(center); outs = []
    for v, d in (("F", Vector((0, -3, 0))), ("Q", Vector((2.1, -2.1, 0.5))), ("S", Vector((3, 0, 0)))):
        cam.location = C + d; cam.rotation_euler = (C - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = "%s_%s.png" % (prefix, v); bpy.ops.render.render(write_still=True); outs.append(sc.render.filepath)
    return outs


TAIL_PTS = [(0, 0.1, 0.13), (0, 0.17, 0.095), (0, 0.24, 0.07), (0.06, 0.38, 0.05), (0.02, 0.5, 0.12), (-0.05, 0.56, 0.2)]


def joints(name):
    """Juntas do esqueleto (mesmos nomes do jogo), no corpo modelado acima."""
    st = STYLE[name]; H = st["head"]
    J = {
        "root": ((0, 0, 0), (0, 0.08, 0)),
        "pelvis": ((0, 0.01, 0.17), (0, 0.01, 0.25)),
        "spine": ((0, 0.01, 0.25), (0, 0.005, 0.33)),
        "chest": ((0, 0.005, 0.33), (0, 0.0, 0.42)),
        "head": ((0, 0.0, 0.42), (0, 0.0, 0.64)),
    }
    for s, sd in (("l", 1), ("r", -1)):
        M = lambda p: (p[0] * sd, p[1], p[2])
        J["ear_" + s] = (M((0.1 * H, 0.02, 0.61 * H + (H - 1) * 0.2)), M((0.135 * H, 0.02, 0.73 * H + (H - 1) * 0.2)))
        J["upperarm_" + s] = (M((0.085, -0.005, 0.35)), M((0.15, -0.01, 0.27)))
        J["lowerarm_" + s] = (M((0.15, -0.01, 0.27)), M((0.168, -0.04, 0.2)))
        J["hand_" + s] = (M((0.168, -0.04, 0.2)), M((0.172, -0.055, 0.15)))
        J["thigh_" + s] = (M((0.072, 0.012, 0.19)), M((0.08, 0.0, 0.1)))
        J["calf_" + s] = (M((0.08, 0.0, 0.1)), M((0.085, 0.01, 0.04)))
        J["foot_" + s] = (M((0.085, 0.01, 0.04)), M((0.088, -0.1, 0.015)))
    for i in range(5):
        J["tail_%02d" % (i + 1)] = (TAIL_PTS[i], TAIL_PTS[i + 1])
    return J


PARENT = {"pelvis": "root", "spine": "pelvis", "chest": "spine", "head": "chest",
          "ear_l": "head", "ear_r": "head", "upperarm_l": "chest", "upperarm_r": "chest",
          "lowerarm_l": "upperarm_l", "lowerarm_r": "upperarm_r", "hand_l": "lowerarm_l", "hand_r": "lowerarm_r",
          "thigh_l": "pelvis", "thigh_r": "pelvis", "calf_l": "thigh_l", "calf_r": "thigh_r", "foot_l": "calf_l", "foot_r": "calf_r",
          "tail_01": "pelvis", "tail_02": "tail_01", "tail_03": "tail_02", "tail_04": "tail_03", "tail_05": "tail_04"}
CONNECT = {"spine", "chest", "head", "lowerarm_l", "lowerarm_r", "hand_l", "hand_r", "calf_l", "calf_r", "foot_l", "foot_r",
           "tail_02", "tail_03", "tail_04", "tail_05"}


def build_armature(name):
    """Armadura com o nome "Armature" (o FBX não cria um osso extra de raiz)."""
    old = bpy.data.objects.get("Armature")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    arm = bpy.data.objects.new("Armature", bpy.data.armatures.new(name + "_Arm"))
    bpy.context.scene.collection.objects.link(arm)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    arm.select_set(True); bpy.context.view_layer.objects.active = arm
    J = joints(name)
    with bpy.context.temp_override(**_ctx()):
        bpy.ops.object.mode_set(mode="EDIT")
        eb = arm.data.edit_bones
        for n in ["root", "pelvis", "spine", "chest", "head"] + [k for k in J if k not in ("root", "pelvis", "spine", "chest", "head")]:
            b = eb.new(n); b.head = Vector(J[n][0]); b.tail = Vector(J[n][1])
        for n, p in PARENT.items():
            eb[n].parent = eb[p]; eb[n].use_connect = n in CONNECT
        bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def _weight_all(ob, group, w=1.0):
    g = ob.vertex_groups.get(group) or ob.vertex_groups.new(name=group)
    g.add(range(len(ob.data.vertices)), w, "REPLACE")


def _seg_dist(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (a + ab * t - p).length


def rig_parts(name, parts, arm):
    """Pesos: corpo automático (calor), orelhas e rosto presos aos ossos, rabo ao longo dos ossos do rabo."""
    body = parts["body"]
    # o corpo não usa orelhas nem rabo (são peças separadas)
    for b in arm.data.bones:
        b.use_deform = not (b.name.startswith("ear_") or b.name.startswith("tail_") or b.name == "root")
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    body.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    with bpy.context.temp_override(**_ctx()):
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for b in arm.data.bones:
        b.use_deform = b.name != "root"
    body.parent = None; body.modifiers.clear()
    for e, s in zip(parts["ears"], ("l", "r")):
        _weight_all(e, "ear_" + s)
    for o in [*parts["eyes"], parts["nose"], *parts["teeth"], *parts["whiskers"], *parts.get("lids", []), *parts.get("tufts", [])]:
        _weight_all(o, "head")
    tail = parts["tail"]; mw = tail.matrix_world
    segs = [(Vector(TAIL_PTS[i]), Vector(TAIL_PTS[i + 1]), "tail_%02d" % (i + 1)) for i in range(5)]
    groups = {n: tail.vertex_groups.new(name=n) for _, _, n in segs}
    for v in tail.data.vertices:
        p = mw @ v.co
        d = sorted(((_seg_dist(p, a, b), n) for a, b, n in segs))
        w0 = 1.0 / max(d[0][0], 1e-4); w1 = 1.0 / max(d[1][0], 1e-4)
        groups[d[0][1]].add([v.index], w0 / (w0 + w1), "REPLACE")
        groups[d[1][1]].add([v.index], w1 / (w0 + w1), "REPLACE")


def export_rat(ob, arm, name):
    fbx_dir = os.path.join(ROOT, "Export", "FBX", "Characters", "RatNew")
    os.makedirs(fbx_dir, exist_ok=True)
    ob.name = "SK_RatNew_" + name
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    path = os.path.join(fbx_dir, "SK_RatNew_%s.fbx" % name)
    with bpy.context.temp_override(**_ctx()):
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_UNITS", add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE",
                                 primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y",
                                 path_mode="AUTO", embed_textures=False)
    return path


def make_rat(name, bake=True, rig=True, export=False):
    """Tudo de um rato: corpo, rosto, cores, esqueleto e pesos, junta, UV, texturas e FBX."""
    p = build_rat(name); dress_face(name, p); paint(name, p)
    arm = build_armature(name) if rig else None
    if rig:
        rig_parts(name, p, arm)
    ob = assemble(name, p)
    if rig:
        ob.parent = arm
        am = ob.modifiers.new("Armature", "ARMATURE"); am.object = arm
    if bake:
        bake_textures(ob, name)
    if export and rig:
        export_rat(ob, arm, name)
    return ob


def build_and_export(name):
    """Cena nova -> rato completo -> FBX + .blend de origem (SourceArt/Blender/Characters/RatNew/<nome>.blend)."""
    bpy.ops.wm.read_homefile(use_empty=True)
    ob = make_rat(name, bake=True, rig=True, export=True)
    os.makedirs(OUT, exist_ok=True)
    for im in bpy.data.images:
        if im.name.startswith("T_") and not im.packed_file:
            im.pack()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + ".blend"))
    return ob.name, len(ob.data.polygons)


def clay_preview(parts_by_rat, out_prefix, res=(560, 640)):
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "Standard"
    if not sc.world:
        sc.world = bpy.data.worlds.new("W")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.35, 0.36, 0.4, 1); bg.inputs[1].default_value = 0.8
    clay = bpy.data.materials.get("Clay") or bpy.data.materials.new("Clay"); clay.use_nodes = True
    next(n for n in clay.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.75, 0.68, 0.6, 1)
    cam = bpy.data.objects.get("PrevCam")
    if not cam:
        cam = bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam")); sc.collection.objects.link(cam)
        for nm, rot, en in (("PK", (0.85, 0.15, -0.5), 3.2), ("PF", (1.1, 0.0, 2.4), 1.2), ("PR", (-0.6, 0.0, 3.0), 2.0)):
            ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en
            lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.rotation_euler = rot
    sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = 0.9
    outs = []
    for v, d, rot in (("F", Vector((0, -3, 0)), (math.pi / 2, 0, 0)), ("Q", Vector((2.1, -2.1, 0.4)), None), ("S", Vector((3, 0, 0)), (math.pi / 2, 0, math.pi / 2))):
        cam.location = Vector((0, 0, 0.37)) + d
        if rot:
            cam.rotation_euler = rot
        else:
            cam.rotation_euler = (Vector((0, 0, 0.37)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.ortho_scale = 2.9
        sc.render.filepath = "%s_%s.png" % (out_prefix, v); bpy.ops.render.render(write_still=True); outs.append(sc.render.filepath)
    return outs
