"""RATAZANA — gato novo (Tripo, veio em pé) refeito de quatro patas.

blender -b -P Tools/Blender/cat_quad.py -- <etapa>
  prep   : importa, solda, reduz (40k), UV + bake 2K na pose original, salva Cat_prep.blend + vistas para medir juntas
  rig    : esqueleto bípede nas juntas medidas, pesos, poses de quadrúpede (Stand/Walk/Sit/Sleep/Pounce) -> prévias
  export : FBX das poses (SM_Cat_<Pose>) e das partes articuladas (SM_CatRig_*) + CatRig_pivots.json
"""
import bpy, bmesh, math, os, sys, json
import numpy as np
from mathutils import Vector, Matrix, Euler

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
GLB = os.path.join(ROOT, "Tripo", "Kitchen", "eaf9fa6d-6d57-4ce6-93f5-14c87e939a44.glb")
BLEND = os.path.join(ROOT, "Blender", "Characters", "CatQuad")
PREV = os.path.join(ROOT, "Concept", "Cat_previews")
TEX = os.path.join(ROOT, "Textures", "Ratazana", "Cat")
FBX = os.path.join(ROOT, "Export", "FBX", "Ratazana", "Cat")

_g = {"__name__": "kp"}
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kitchen_props.py"), encoding="utf-8").read().split("if __name__")[0], _g)


def log(*a):
    print("[CAT]", *a, flush=True)


def views(tag, objs=None, size=1.0, cz=0.5, res=1000):
    """Frente e lado ortográficos: 1000 px = size m; x = (px-500)*size/1000, z = cz + (500-py)*size/1000."""
    os.makedirs(PREV, exist_ok=True)
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.resolution_x = sc.render.resolution_y = res; sc.view_settings.view_transform = "Standard"
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.7, 0.7, 0.72, 1)
    if not bpy.data.objects.get("Key"):
        L = bpy.data.objects.new("Key", bpy.data.lights.new("Key", "SUN")); L.data.energy = 3; sc.collection.objects.link(L); L.rotation_euler = (0.9, 0.2, -0.5)
    cam = bpy.data.objects.get("Cam") or bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = size
    out = []
    for v, loc, rot in (("front", (0, -5, cz), (math.pi / 2, 0, 0)), ("side", (5, 0, cz), (math.pi / 2, 0, math.pi / 2)),
                        ("q", None, None)):
        if loc:
            cam.location = loc; cam.rotation_euler = rot
        else:
            C = Vector((0, 0, cz)); cam.location = C + Vector((2.2, -2.6, 1.4)); cam.rotation_euler = (C - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(PREV, "%s_%s.png" % (tag, v)); bpy.ops.render.render(write_still=True); out.append(sc.render.filepath)
    return out


def prep():
    hi = _g["load_hi"](os.path.basename(GLB)) if False else None
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    hi = [o for o in bpy.data.objects if o.type == "MESH"][0]; hi.parent = None
    bpy.context.view_layer.objects.active = hi; hi.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bm = bmesh.new(); bm.from_mesh(hi.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(hi.data); bm.free()
    co = np.empty(len(hi.data.vertices) * 3); hi.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    mn, mx = co.min(0), co.max(0)
    # pés no chão, centro no meio dos pés (z < 4% da altura)
    feet = co[co[:, 2] < mn[2] + 0.04 * (mx[2] - mn[2])]
    cx, cy = (feet[:, 0].min() + feet[:, 0].max()) / 2, (feet[:, 1].min() + feet[:, 1].max()) / 2
    hi.data.transform(Matrix.Translation(Vector((-cx, -cy, -mn[2]))))
    lo = _g["make_lo"](hi, "Cat", 40000)
    _g["TEX"] = TEX
    _g["bake"](hi, lo, "CatNew", 2048)
    bpy.data.objects.remove(hi, do_unlink=True)
    os.makedirs(BLEND, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, "Cat_prep.blend"))
    log("prep ok", len(lo.data.vertices), "verts; dims", tuple(round(v, 3) for v in lo.dimensions))
    views("prep")


# juntas do gato em pé (medidas nas vistas; frente -Y, esquerda do gato = +X), em metros
JOINTS = {
    "pelvis": ((0, 0.03, 0.25), (0, 0.03, 0.38)), "spine": ((0, 0.03, 0.38), (0, 0.03, 0.5)),
    "chest": ((0, 0.03, 0.5), (0, 0.03, 0.6)), "head": ((0, 0.03, 0.6), (0, 0.03, 0.95)),
    "upperarm_l": ((0.15, 0.03, 0.55), (0.27, 0.03, 0.46)), "lowerarm_l": ((0.27, 0.03, 0.46), (0.2, 0.03, 0.35)),
    "hand_l": ((0.2, 0.03, 0.35), (0.19, -0.03, 0.3)),
    "upperarm_r": ((-0.15, 0.03, 0.55), (-0.21, 0.03, 0.46)), "lowerarm_r": ((-0.21, 0.03, 0.46), (-0.12, 0.03, 0.37)),
    "hand_r": ((-0.12, 0.03, 0.37), (-0.11, -0.03, 0.32)),
    "thigh_l": ((0.09, 0.03, 0.31), (0.13, 0.0, 0.18)), "calf_l": ((0.13, 0.0, 0.18), (0.17, 0.0, 0.1)),
    "foot_l": ((0.17, 0.0, 0.1), (0.2, -0.12, 0.03)),
    "thigh_r": ((-0.09, 0.03, 0.31), (-0.13, 0.0, 0.18)), "calf_r": ((-0.13, 0.0, 0.18), (-0.17, 0.0, 0.1)),
    "foot_r": ((-0.17, 0.0, 0.1), (-0.2, -0.12, 0.03)),
}
TAIL = [(0, 0.14, 0.30), (0, 0.22, 0.24), (0, 0.31, 0.22), (0, 0.38, 0.30), (0, 0.40, 0.45), (0, 0.40, 0.57)]
PARENT = {"spine": "pelvis", "chest": "spine", "head": "chest", "upperarm_l": "chest", "upperarm_r": "chest",
          "lowerarm_l": "upperarm_l", "lowerarm_r": "upperarm_r", "hand_l": "lowerarm_l", "hand_r": "lowerarm_r",
          "thigh_l": "pelvis", "thigh_r": "pelvis", "calf_l": "thigh_l", "calf_r": "thigh_r", "foot_l": "calf_l", "foot_r": "calf_r",
          "tail_01": "pelvis", "tail_02": "tail_01", "tail_03": "tail_02", "tail_04": "tail_03", "tail_05": "tail_04"}


def build_rig(ob):
    arm = bpy.data.objects.new("CatArm", bpy.data.armatures.new("CatArm")); bpy.context.scene.collection.objects.link(arm)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm; arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    J = dict(JOINTS)
    for i in range(5):
        J["tail_%02d" % (i + 1)] = (TAIL[i], TAIL[i + 1])
    for n, (h, t) in J.items():
        b = eb.new(n); b.head = Vector(h); b.tail = Vector(t)
    for n, p in PARENT.items():
        eb[n].parent = eb[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    unw = sum(1 for v in ob.data.vertices if not v.groups)
    log("pesos: sem peso", unw)
    if os.environ.get("CAT_FIXW") == "1":
        fix_arm_weights(ob, arm)
    return arm


def _seg_dist(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (a + ab * t - p).length


def fix_arm_weights(ob, arm):
    """Mãos na cintura: o calor espalhava o peso da mão no quadril (e vice-versa). Cada vértice fica só com os ossos
    do braço se estiver bem perto do braço, e sem eles se estiver longe."""
    bones = {b.name: (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local) for b in arm.data.bones}
    armset = {s: ["upperarm_" + s, "lowerarm_" + s, "hand_" + s] for s in ("l", "r")}
    gid = {g.name: g for g in ob.vertex_groups}
    radius = {"upperarm": 0.075, "lowerarm": 0.07, "hand": 0.065}
    for v in ob.data.vertices:
        p = ob.matrix_world @ v.co
        for s, names in armset.items():
            d = min(_seg_dist(p, *bones[n]) / radius[n.split("_")[0]] for n in names)
            if d > 1.0:
                for n in names:
                    if n in gid:
                        gid[n].remove([v.index])
            elif d < 0.75:
                # perto do braço: só os ossos do braço (o mais perto manda)
                near = min(names, key=lambda n: _seg_dist(p, *bones[n]))
                for g in ob.vertex_groups:
                    g.remove([v.index])
                gid[near].add([v.index], 1.0, "REPLACE")
    # normaliza
    for v in ob.data.vertices:
        tot = sum(g.weight for g in v.groups)
        if tot > 1e-6:
            for g in v.groups:
                g.weight /= tot


def aim(arm, name, direction, roll_up=None):
    """Gira o osso (em pose) para a direção dada (espaço do mundo), mantendo a posição da cabeça do osso."""
    pb = arm.pose.bones[name]
    bpy.context.view_layer.update()
    head = pb.head.copy()
    cur = (pb.tail - pb.head).normalized()
    q = cur.rotation_difference(Vector(direction).normalized())
    M = pb.matrix.copy()
    R = q.to_matrix().to_4x4()
    newm = Matrix.Translation(head) @ R @ Matrix.Translation(-head) @ M
    pb.matrix = newm
    bpy.context.view_layer.update()


def reset(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


_STAND = {"pelvis": (0, -0.75, 0.66), "spine": (0, -1, -0.12), "chest": (0, -1, -0.05), "head": (0, -0.35, 1),
          "upperarm_l": (0.05, -0.1, -1), "lowerarm_l": (0, -0.05, -1), "hand_l": (0, -1, -0.3),
          "upperarm_r": (-0.05, -0.1, -1), "lowerarm_r": (0, -0.05, -1), "hand_r": (0, -1, -0.3),
          "thigh_l": (0.05, 0.25, -1), "calf_l": (0, 0.05, -1), "foot_l": (0, -1, -0.1),
          "thigh_r": (-0.05, 0.25, -1), "calf_r": (0, 0.05, -1), "foot_r": (0, -1, -0.1),
          "tail_01": (0, 1, 0.15), "tail_02": (0, 1, 0.4), "tail_03": (0, 0.7, 0.75), "tail_04": (0, 0.2, 1), "tail_05": (0, -0.35, 0.9)}
POSES = {
    # direções no mundo (frente do gato = -Y). spine/chest deitam o tronco, braços viram patas da frente.
    "Stand": dict(_STAND),
    # andando: diagonal (frente-esquerda e trás-direita para a frente)
    "Walk": dict(_STAND, **{"upperarm_l": (0.05, -0.5, -1), "upperarm_r": (-0.05, 0.25, -1), "thigh_l": (0.05, 0.55, -1), "thigh_r": (-0.05, -0.2, -1),
                            "tail_02": (0, 0.9, 0.5), "tail_03": (0, 0.6, 1)}),
    # sentado: tronco em pé, patas de trás dobradas para a frente, rabo enrolado no chão
    "Sit": {"pelvis": (0, -0.35, 1), "spine": (0, -0.25, 1), "chest": (0, -0.15, 1), "head": (0, -0.1, 1),
            "upperarm_l": (0.05, -0.18, -1), "lowerarm_l": (0, -0.05, -1), "hand_l": (0, -1, -0.3),
            "upperarm_r": (-0.05, -0.18, -1), "lowerarm_r": (0, -0.05, -1), "hand_r": (0, -1, -0.3),
            "thigh_l": (0.15, -1, -0.15), "calf_l": (0, 0.7, -1), "foot_l": (0, -1, -0.05),
            "thigh_r": (-0.15, -1, -0.15), "calf_r": (0, 0.7, -1), "foot_r": (0, -1, -0.05),
            "tail_01": (0, 1, -0.6), "tail_02": (0.6, 0.6, -0.3), "tail_03": (1, -0.2, 0), "tail_04": (0.5, -1, 0), "tail_05": (0, -1, 0.05)},
    # dormindo: deitado de barriga, patas da frente esticadas, cabeça baixa, rabo enrolado em volta
    "Sleep": {"pelvis": (0, -1, 0.08), "spine": (0, -1, 0.05), "chest": (0, -1, 0.0), "head": (0, -0.55, 0.85),
              "upperarm_l": (0.1, -1, -0.15), "lowerarm_l": (0, -1, -0.05), "hand_l": (0, -1, 0),
              "upperarm_r": (-0.1, -1, -0.15), "lowerarm_r": (0, -1, -0.05), "hand_r": (0, -1, 0),
              "thigh_l": (0.4, -1, -0.25), "calf_l": (0, 1, -0.15), "foot_l": (0.2, -1, 0),
              "thigh_r": (-0.4, -1, -0.25), "calf_r": (0, 1, -0.15), "foot_r": (-0.2, -1, 0),
              "tail_01": (0, 1, -0.3), "tail_02": (0.7, 0.6, -0.1), "tail_03": (1, -0.3, 0), "tail_04": (0.5, -1, 0), "tail_05": (-0.2, -1, 0.05)},
    # bote: agachado, frente baixa, traseiro alto, cabeça esticada para a frente
    "Pounce": {"pelvis": (0, -0.85, 0.5), "spine": (0, -1, -0.3), "chest": (0, -1, -0.2), "head": (0, -0.75, 0.75),
               "upperarm_l": (0.05, -0.65, -0.8), "lowerarm_l": (0, -0.2, -1), "hand_l": (0, -1, -0.2),
               "upperarm_r": (-0.05, -0.65, -0.8), "lowerarm_r": (0, -0.2, -1), "hand_r": (0, -1, -0.2),
               "thigh_l": (0.05, -0.55, -0.85), "calf_l": (0, 0.9, -0.5), "foot_l": (0, -1, -0.05),
               "thigh_r": (-0.05, -0.55, -0.85), "calf_r": (0, 0.9, -0.5), "foot_r": (0, -1, -0.05),
               "tail_01": (0, 1, 0.15), "tail_02": (0, 1, 0.3), "tail_03": (0, 0.9, 0.5), "tail_04": (0, 0.6, 0.8), "tail_05": (0, 0.2, 1)},
}
REACH = {"Stand", "Walk", "Pounce", "Sit"}     # poses em que as patas da frente precisam tocar o chão


def pose(arm, name):
    reset(arm)
    order = ["pelvis", "spine", "chest", "head", "upperarm_l", "lowerarm_l", "hand_l", "upperarm_r", "lowerarm_r", "hand_r",
             "thigh_l", "calf_l", "foot_l", "thigh_r", "calf_r", "foot_r", "tail_01", "tail_02", "tail_03", "tail_04", "tail_05"]
    for b in order:
        if b in POSES[name]:
            aim(arm, b, POSES[name][b])


def _zmin_of(ob, groups):
    """Menor z (deformado) dos vértices dominados pelos grupos dados."""
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    gi = {g.index for g in ob.vertex_groups if g.name in groups}
    best = None
    for v, ve in zip(ob.data.vertices, ev.data.vertices):
        if v.groups and max(v.groups, key=lambda g: g.weight).group in gi:
            z = (ev.matrix_world @ ve.co).z
            best = z if best is None else min(best, z)
    return best


def reach_ground(ob, arm, name):
    """Estica o antebraço até a pata da frente encostar no chão (as patas de trás definem o chão)."""
    if name not in REACH:
        return
    for s in ("l", "r"):
        for _ in range(3):
            hind = _zmin_of(ob, {"foot_l", "foot_r", "calf_l", "calf_r"})
            front = _zmin_of(ob, {"hand_" + s, "lowerarm_" + s})
            if hind is None or front is None:
                break
            gap = front - hind
            if gap < 0.004:
                break
            pb = arm.pose.bones["lowerarm_" + s]
            L = arm.data.bones["lowerarm_" + s].length
            pb.scale.y = max(0.6, pb.scale.y * (1.0 + gap / max(L, 1e-3)))
            bpy.context.view_layer.update()


def release_belly(ob, arm):
    """A mão estava apoiada na cintura: pele da barriga longe da mão não segue a mão (sem 'membrana')."""
    bones = {b.name: (b.head_local, b.tail_local) for b in arm.data.bones}
    names = ("hand_l", "hand_r", "lowerarm_l", "lowerarm_r")
    gid = {g.name: g for g in ob.vertex_groups}
    lim = {"hand": 0.09, "lowerarm": 0.1}
    n = 0
    armall = ("upperarm_l", "upperarm_r") + names
    for v in ob.data.vertices:
        # frente do peito/barriga (meio do tronco): nunca segue os braços (a pele branca esticava até a pata)
        if abs(v.co.x) < 0.095 and v.co.y < 0.0 and 0.25 < v.co.z < 0.6:
            for nm in armall:
                if nm in gid:
                    gid[nm].remove([v.index])
        for nm in names:
            if nm in gid and _seg_dist(v.co, *bones[nm]) > lim[nm.split("_")[0]]:
                try:
                    if gid[nm].weight(v.index) > 0:
                        gid[nm].remove([v.index]); n += 1
                except RuntimeError:
                    pass
        tot = sum(g.weight for g in v.groups)
        if tot > 1e-6:
            for g in v.groups:
                g.weight /= tot
        elif not v.groups:
            gid["pelvis"].add([v.index], 1.0, "REPLACE")
    log("barriga solta de", n, "pesos de mão/antebraço")


def ground(ob):
    """Altura do ponto mais baixo da malha deformada."""
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    return min((ev.matrix_world @ v.co).z for v in ev.data.vertices)


def rig():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "Cat_prep.blend"))
    ob = bpy.data.objects["Cat"]
    arm = build_rig(ob)
    release_belly(ob, arm)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, "Cat_rig.blend"))
    only = os.environ.get("CAT_POSES", "")
    for p in POSES:
        if only and p not in only.split(","):
            continue
        pose(arm, p); reach_ground(ob, arm, p)
        z0 = ground(ob); arm.location.z = -z0; bpy.context.view_layer.update()
        views("pose_" + p, size=1.2, cz=0.4)
        arm.location.z = 0


# ------------------------------------------------------------------ exportação (mesma convenção do gato antigo)
CAT_H = 3.4            # altura do gato de quatro (sem o rabo), metros do mundo (o antigo tinha ~3 m)
HIP = 0.40             # pivô das patas (fração da altura do Stand)


def _baked_mesh(ob, name):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.matrix_world = ob.matrix_world.copy()
    return o


def _export_obj(o, path):
    for x in bpy.context.view_layer.objects:
        x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE", axis_forward="-Z", axis_up="Y",
                             path_mode="AUTO", embed_textures=False)


def export():
    import shutil
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "Cat_rig.blend"))
    ob = bpy.data.objects["Cat"]; arm = bpy.data.objects["CatArm"]
    os.makedirs(FBX, exist_ok=True)
    # mesma escala para todas as poses: medida no Stand (comprimento sem o rabo)
    pose(arm, "Stand"); reach_ground(ob, arm, "Stand")
    st = _baked_mesh(ob, "tmp")
    gi = {g.index for g in ob.vertex_groups if g.name.startswith("tail")}
    zs = [st.data.vertices[v.index].co.z for v in ob.data.vertices if not (v.groups and max(v.groups, key=lambda g: g.weight).group in gi)]
    K = CAT_H / (max(zs) - min(zs))
    bpy.data.objects.remove(st, do_unlink=True)
    rot = Matrix.Rotation(math.radians(90), 4, "Z")       # frente -Y -> +X (cabeça para +X, como o gato antigo)
    stand_base = None
    for p in POSES:
        pose(arm, p); reach_ground(ob, arm, p)
        o = _baked_mesh(ob, "SM_Cat_" + p)
        vs = o.data.vertices
        mn = Vector([min(v.co[i] for v in vs) for i in range(3)]); mx = Vector([max(v.co[i] for v in vs) for i in range(3)])
        base = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
        o.data.transform(Matrix.Scale(K, 4) @ rot @ Matrix.Translation(-base))
        _export_obj(o, os.path.join(FBX, "SM_Cat_%s.fbx" % p))
        log("pose", p, "dims", tuple(round(v, 2) for v in o.dimensions))
        if p == "Stand":
            stand_base = base.copy(); stand_obj = o
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    # partes articuladas do Stand: osso dominante de cada face
    pose(arm, "Stand"); reach_ground(ob, arm, "Stand")
    me = stand_obj.data
    dom = []
    names = {g.index: g.name for g in ob.vertex_groups}
    for v in ob.data.vertices:
        dom.append(names[max(v.groups, key=lambda g: g.weight).group] if v.groups else "pelvis")
    PART = {"upperarm_l": "LegFL", "lowerarm_l": "LegFL", "hand_l": "LegFL", "upperarm_r": "LegFR", "lowerarm_r": "LegFR", "hand_r": "LegFR",
            "thigh_l": "LegBL", "calf_l": "LegBL", "foot_l": "LegBL", "thigh_r": "LegBR", "calf_r": "LegBR", "foot_r": "LegBR"}
    groups = {}
    for poly in me.polygons:
        parts = [PART.get(dom[i], "Tail" if dom[i].startswith("tail") else "Body") for i in poly.vertices]
        groups.setdefault(max(set(parts), key=parts.count), []).append(poly.index)
    H = max(v.co.z for v in me.vertices)
    pivots = {}
    for part, faces in groups.items():
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
        keep = set(faces)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        m = bpy.data.meshes.new("SM_CatRig_" + part); bm.to_mesh(m); bm.free()
        for mt in me.materials:
            m.materials.append(mt)
        o = bpy.data.objects.new("SM_CatRig_" + part, m); bpy.context.scene.collection.objects.link(o)
        pv = [v.co for v in m.vertices]
        pmn = Vector([min(v[i] for v in pv) for i in range(3)]); pmx = Vector([max(v[i] for v in pv) for i in range(3)])
        JB = {"LegFL": "upperarm_l", "LegFR": "upperarm_r", "LegBL": "thigh_l", "LegBR": "thigh_r", "Tail": "tail_01"}
        if part in JB:
            pivot = Matrix.Scale(K, 4) @ rot @ Matrix.Translation(-stand_base) @ (arm.matrix_world @ arm.pose.bones[JB[part]].head)
        else:
            pivot = Vector((0, 0, 0))
        m.transform(Matrix.Translation(-pivot))
        _export_obj(o, os.path.join(FBX, "SM_CatRig_%s.fbx" % part))
        pivots[part] = [round(pivot.x * 100, 2), round(-pivot.y * 100, 2), round(pivot.z * 100, 2)]   # cm, Blender +Y -> UE -Y
    with open(os.path.join(FBX, "CatRig_pivots.json"), "w") as fh:
        json.dump(pivots, fh, indent=1)
    log("pivôs", pivots)
    # todas as poses usam a mesma textura (mesma UV): cópias com o nome que o importador espera
    for p in POSES:
        for k in ("D", "N", "RM"):
            shutil.copyfile(os.path.join(TEX, "T_K_CatNew_%s.png" % k), os.path.join(TEX, "T_Cat_%s_%s.png" % (p, k)))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, "Cat_export.blend"))

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["prep"]
    {"prep": prep, "rig": rig, "export": export}[argv[0]]()
