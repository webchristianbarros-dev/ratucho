"""
Ratucho — prepara um personagem rato gerado no Tripo (GLB com esqueleto Mixamo) para o jogo.

O que faz:
  1. Importa o GLB, separa a malha da hierarquia do glTF e aplica escala/posição (altura alvo, corpo na origem,
     frente = -Y, pés em Z=0).
  2. Cria o NOSSO esqueleto (nomes usados pela animação procedural em C++: root, pelvis, spine, chest, head,
     ear_l/r, upperarm/lowerarm/hand, thigh/calf/foot, tail_01..05) nas posições dos ossos Mixamo.
  3. Remapeia os pesos Mixamo -> nossos ossos (somando grupos) e cria pesos novos para ORELHAS e CAUDA
     (o Mixamo não tem esses ossos).
  4. Leva os braços da T-pose para a pose de repouso do jogo (segurando a arma à frente) e aplica como repouso.
  5. Exporta texturas (cor limitada a 2K, normal, rugosidade/metal) e o FBX.

Uso (Blender MCP):
    exec(open(r".../rat_from_tripo.py", encoding="utf-8").read())
    body, arm = prepare_tripo(r".../Rat_Jovem_Tripo.glb", "Pip")
    export_tripo_rat("Pip")
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
TARGET_H = 0.75            # altura total (com orelhas) em metros — mesma escala do rato anterior

# Mixamo -> nosso esqueleto: {grupo_mixamo: [(nosso_osso, fração)]}
def _map(side_mx, side):
    s = side
    return {
        side_mx + "Shoulder": [("chest", 0.55), ("upperarm_" + s, 0.45)],
        side_mx + "Arm": [("upperarm_" + s, 1.0)],
        side_mx + "ForeArm": [("lowerarm_" + s, 1.0)],
        side_mx + "Hand": [("hand_" + s, 1.0)],
        side_mx + "UpLeg": [("thigh_" + s, 1.0)],
        side_mx + "Leg": [("calf_" + s, 1.0)],
        side_mx + "Foot": [("foot_" + s, 1.0)],
        side_mx + "ToeBase": [("foot_" + s, 1.0)],
        side_mx + "Toe_End": [("foot_" + s, 1.0)],
    }

BONE_MAP = {"Hips": [("pelvis", 1.0)], "Spine": [("spine", 1.0)], "Spine1": [("spine", 0.5), ("chest", 0.5)],
            "Spine2": [("chest", 1.0)], "Neck": [("head", 0.6), ("chest", 0.4)], "Head": [("head", 1.0)],
            "HeadTop_End": [("head", 1.0)]}
BONE_MAP.update(_map("Left", "l")); BONE_MAP.update(_map("Right", "r"))


def _sm(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)


def _dist_seg(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length, t


def prepare_tripo(glb, variant="Pip", target_h=TARGET_H, ear_cfg=None, tail_pts=None):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.images, bpy.data.curves):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)
    bpy.ops.import_scene.gltf(filepath=glb)
    arm0 = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    src = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    bpy.context.view_layer.update()

    # ---- posições dos ossos Mixamo (mundo) e malha em espaço de mundo -----------------
    mxb = {b.name.split(":")[-1]: (arm0.matrix_world @ b.head_local, arm0.matrix_world @ b.tail_local) for b in arm0.data.bones}
    W = [src.matrix_world @ v.co for v in src.data.vertices]
    zmin = min(p.z for p in W); zmax = max(p.z for p in W)
    k = target_h / (zmax - zmin)
    hips = mxb["Hips"][0]; spine = mxb["Spine"][0]
    off = Vector((hips.x, spine.y, zmin))
    T = lambda p: (Vector(p) - off) * k

    body = src.copy(); body.data = src.data.copy(); body.name = "SK_Rat_" + variant; body.data.name = body.name
    bpy.context.scene.collection.objects.link(body)
    body.parent = None; body.matrix_world = Matrix.Identity(4)
    for m in list(body.modifiers):
        body.modifiers.remove(m)
    for v, p in zip(body.data.vertices, W):
        v.co = T(p)
    body.data.update()
    # remove o resto da importação (empties, armature Mixamo, icosfera auxiliar)
    for o in list(bpy.data.objects):
        if o is not body:
            bpy.data.objects.remove(o, do_unlink=True)

    # ---- nosso esqueleto ----------------------------------------------------------------
    B = {n: (T(h), T(t)) for n, (h, t) in mxb.items()}
    head_top = B["Head"][0] + Vector((0, 0, 0.11 * k / 0.755))
    ear = ear_cfg or {"base": (0.067, -0.07, 0.885), "tip": (0.16, -0.07, 0.975)}   # coordenadas do GLB (mundo)
    eb_ = T(Vector(ear["base"]) * Vector((1, 1, 1))); et_ = T(Vector(ear["tip"]))
    tp = [T(p) for p in (tail_pts or [(0.005, 0.03, 0.37), (0.0, 0.06, 0.3), (0.0, 0.1, 0.2), (0.04, 0.15, 0.1), (0.17, 0.2, 0.07), (0.255, 0.25, 0.15)])]

    arm = bpy.data.objects.new("Armature", bpy.data.armatures.new("RatArmature")); bpy.context.scene.collection.objects.link(arm)
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT'); eb = arm.data.edit_bones
    def bone(n, h, t, p=None, con=False):
        b = eb.new(n); b.head = h; b.tail = t
        if p: b.parent = eb[p]; b.use_connect = con
    bone("root", (0, 0, 0), (0, 0.08, 0))
    bone("pelvis", B["Hips"][0], B["Spine"][0], "root")
    bone("spine", B["Spine"][0], B["Spine2"][0], "pelvis", True)
    bone("chest", B["Spine2"][0], B["Neck"][0], "spine", True)
    bone("head", B["Neck"][0], head_top, "chest", True)
    for side_mx, s, sg in (("Left", "l", 1), ("Right", "r", -1)):
        bone("ear_" + s, Vector((eb_.x * sg, eb_.y, eb_.z)), Vector((et_.x * sg, et_.y, et_.z)), "head")
        bone("upperarm_" + s, B[side_mx + "Arm"][0], B[side_mx + "ForeArm"][0], "chest")
        bone("lowerarm_" + s, B[side_mx + "ForeArm"][0], B[side_mx + "Hand"][0], "upperarm_" + s, True)
        bone("hand_" + s, B[side_mx + "Hand"][0], B[side_mx + "HandMiddle3"][1], "lowerarm_" + s, True)
        bone("thigh_" + s, B[side_mx + "UpLeg"][0], B[side_mx + "Leg"][0], "pelvis")
        bone("calf_" + s, B[side_mx + "Leg"][0], B[side_mx + "Foot"][0], "thigh_" + s, True)
        bone("foot_" + s, B[side_mx + "Foot"][0], B[side_mx + "ToeBase"][1], "calf_" + s, True)
    prev = "pelvis"
    for i in range(5):
        n = "tail_%02d" % (i + 1); bone(n, tp[i], tp[i + 1], prev, i > 0); prev = n
    bpy.ops.object.mode_set(mode='OBJECT')

    # ---- pesos: remapeia Mixamo -> nossos ossos --------------------------------------------
    old = {g.index: g.name.split(":")[-1] for g in body.vertex_groups}
    acc = [dict() for _ in body.data.vertices]
    for v in body.data.vertices:
        for g in v.groups:
            mx = old.get(g.group, "")
            if mx.startswith("LeftHand") or mx.startswith("RightHand"):
                tgt = [("hand_" + ("l" if mx.startswith("Left") else "r"), 1.0)]
            else:
                tgt = BONE_MAP.get(mx)
            if not tgt:
                continue
            for n, f in tgt:
                acc[v.index][n] = acc[v.index].get(n, 0.0) + g.weight * f

    # orelhas: fora da elipse do crânio, acima dos olhos (critério no espaço do GLB, convertido)
    skull_c = T(Vector((0.0, -0.09, 0.805))); rx, rz = 0.095 * k, 0.11 * k
    tail_set = []
    for v in body.data.vertices:
        p = v.co
        if p.z > skull_c.z - 0.005:
            e = (p.x / rx) ** 2 + ((p.z - skull_c.z) / rz) ** 2
            w = _sm(e, 1.0, 1.35) * _sm(abs(p.x), 0.05 * k, 0.075 * k)    # só nas laterais (topete do alto fica na cabeça)
            if w > 0:
                side = "ear_l" if p.x > 0 else "ear_r"
                a = acc[v.index]
                for n in list(a.keys()):
                    a[n] *= (1 - w)
                a[side] = a.get(side, 0.0) + w
        # cauda: atrás do corpo, abaixo da cintura
        if p.y > T(Vector((0, 0.026, 0))).y and p.z < tp[0].z + 0.02:
            tail_set.append(v.index)
    for vi in tail_set:
        p = body.data.vertices[vi].co
        ws = []
        for i in range(5):
            d, t = _dist_seg(p, tp[i], tp[i + 1])
            ws.append((1.0 / max(d, 0.002) ** 6, "tail_%02d" % (i + 1)))
        ws.sort(reverse=True); ws = ws[:2]; tot = sum(w for w, _ in ws)
        base = _sm((p - tp[0]).length, 0.0, 0.03)          # raiz da cauda ainda presa à pelve
        a = {"pelvis": 1 - base}
        for w, n in ws:
            a[n] = a.get(n, 0.0) + base * w / tot
        acc[vi] = a

    body.vertex_groups.clear()
    groups = {}
    for b in arm.data.bones:
        groups[b.name] = body.vertex_groups.new(name=b.name)
    buckets = {}
    for vi, a in enumerate(acc):
        tot = sum(a.values())
        if tot <= 1e-6:
            a = {"pelvis": 1.0}; tot = 1.0
        for n, w in a.items():
            w = round(w / tot, 3)
            if w > 0.005:
                buckets.setdefault((n, w), []).append(vi)
    for (n, w), idx in buckets.items():
        groups[n].add(idx, w, 'REPLACE')

    mod = body.modifiers.new("Armature", 'ARMATURE'); mod.object = arm
    body.parent = arm
    body.data.materials[0].name = "M_RatTripo_" + variant

    # ---- pose de jogo: braços da T-pose para "segurando a arma" e aplica como repouso --------
    set_game_rest(arm, body)
    return body, arm


GAME_ARM_DIRS = {"upperarm": (0.5, -0.33, -0.8), "lowerarm": (-0.3, -0.94, -0.18), "hand": (-0.08, -0.97, -0.2)}


def set_game_rest(arm, body):
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0)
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
    bpy.ops.object.mode_set(mode='OBJECT')
    # aplica a pose na malha e depois como repouso do esqueleto
    bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier="Armature")
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE'); bpy.ops.pose.armature_apply(selected=False); bpy.ops.object.mode_set(mode='OBJECT')
    mod = body.modifiers.new("Armature", 'ARMATURE'); mod.object = arm


def export_tripo_rat(variant="Pip", tex_max=2048):
    """Salva .blend, texturas (cor ≤2K, normal, rugosidade/metal) e o FBX SK_Rat_<variante>."""
    body = bpy.data.objects["SK_Rat_" + variant]; arm = bpy.data.objects["Armature"]
    tdir = os.path.join(ROOT, "Textures", "Characters", "Rat"); os.makedirs(tdir, exist_ok=True)
    mat = body.data.materials[0]
    names = {}
    for n in mat.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            im = n.image; nm = im.name.lower()
            suf = "N" if "normal" in nm else ("RM" if "_rm" in nm or "rough" in nm else "D")
            out = os.path.join(tdir, "T_Rat%s_%s.png" % (variant, suf))
            cp = im.copy(); cp.name = "T_Rat%s_%s" % (variant, suf)
            if max(cp.size) > tex_max:
                cp.scale(tex_max, tex_max)
            cp.filepath_raw = out; cp.file_format = 'PNG'; cp.save()
            n.image = cp; names[suf] = out
    os.makedirs(os.path.join(ROOT, "Blender", "Characters"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "Blender", "Characters", "Rat_%s_Tripo.blend" % variant))
    bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    fbx = os.path.join(ROOT, "Export", "FBX", "SK_Rat_%s.fbx" % variant)
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={'ARMATURE', 'MESH'}, apply_unit_scale=True,
                             apply_scale_options='FBX_SCALE_UNITS', add_leaf_bones=False, bake_anim=False, mesh_smooth_type='FACE',
                             primary_bone_axis='Y', secondary_bone_axis='X', axis_forward='-Z', axis_up='Y', path_mode='COPY', embed_textures=False)
    return fbx, names
