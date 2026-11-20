"""RATAZANA — ratos finais (gerados no Tripo a partir dos originais, sem roupa) prontos para o jogo.

Rodar sem janela:  blender -b -P Tools/Blender/rat_tripo.py -- <etapa> [ratos...]
  prep    : importa SourceArt/Tripo/Tripo_<A|B|C>.glb, escala para 0,75 m, reduz para ~42k triângulos (UV mantida),
            texturas 4K -> 2K, salva SourceArt/Blender/Characters/RatHQ/<Nome>_prep.blend + prévia
  rig     : esqueleto do jogo (mesmos nomes de ossos), pesos e FBX SK_RatHQ_<Nome>.fbx
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
SRC = os.path.join(ROOT, "Tripo")
OUT = os.path.join(ROOT, "Blender", "Characters", "RatHQ")
TEX = os.path.join(ROOT, "Textures", "Characters", "RatHQ")
FBX = os.path.join(ROOT, "Export", "FBX", "Characters", "RatHQ")
PREV = os.path.join(ROOT, "Concept", "RatHQ_previews")
FILES = {"Pedrinho": "Tripo_A.glb", "Nina": "Tripo_B.glb", "Juno": "Tripo_C.glb"}
HEIGHT = 0.75
TRIS = 42000


def log(*a):
    print("[RatHQ]", *a, flush=True)


def prep(name):
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, FILES[name]))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    ob = meshes[0]; ob.name = name; ob.data.name = name; ob.parent = None
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    co = np.empty(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    mn, mx = co.min(0), co.max(0)
    s = HEIGHT / (mx[2] - mn[2])
    ob.location = (-(mn[0] + mx[0]) / 2 * s, -(mn[1] + mx[1]) / 2 * s, -mn[2] * s); ob.scale = (s, s, s)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    hi = ob; hi.name = name + "_HI"
    # o glTF separa os vértices nas costuras da UV: solda (a malha leve ganha UV nova depois)
    bm = bmesh.new(); bm.from_mesh(hi.data); n0 = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(hi.data); log(name, "solda:", n0, "->", len(bm.verts)); bm.free()
    if name in CENTER:                                   # centro do corpo (meio dos pés / do tronco)
        cx, cy = CENTER[name]
        for v in hi.data.vertices:
            v.co.x -= cx; v.co.y -= cy
    lo = hi.copy(); lo.data = hi.data.copy(); bpy.context.scene.collection.objects.link(lo); lo.name = name; lo.data.name = name
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = lo; lo.select_set(True)
    d = lo.modifiers.new("D", "DECIMATE"); d.ratio = TRIS / len(lo.data.polygons); d.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="D")
    for p in lo.data.polygons:
        p.use_smooth = True
    log(name, "verts", len(lo.data.vertices), "tris", len(lo.data.polygons))
    # UV nova com margem
    while lo.data.uv_layers:
        lo.data.uv_layers.remove(lo.data.uv_layers[0])
    lo.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    bake_from_hi(name, hi, lo)
    bpy.data.objects.remove(hi, do_unlink=True)
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + "_prep.blend"))
    preview(name, "prep")


def bake_from_hi(name, hi, lo, size=2048):
    """Cor, normal e rugosidade do modelo de 1M de polígonos para o leve (2K, com margem nas costuras)."""
    os.makedirs(TEX, exist_ok=True)
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 4
    bk = sc.render.bake; bk.use_selected_to_active = True; bk.cage_extrusion = 0.006; bk.max_ray_distance = 0.02
    bk.margin = 12; bk.target = "IMAGE_TEXTURES"
    hm = hi.data.materials[0]; ht = hm.node_tree
    hb = next(n for n in ht.nodes if n.type == "BSDF_PRINCIPLED"); ho = next(n for n in ht.nodes if n.type == "OUTPUT_MATERIAL")
    base = hb.inputs["Base Color"].links[0].from_socket
    rough = hb.inputs["Roughness"].links[0].from_socket if hb.inputs["Roughness"].links else None
    em = ht.nodes.new("ShaderNodeEmission")
    lm = bpy.data.materials.new("M_RatHQ_" + name); lm.use_nodes = True; lt = lm.node_tree
    img = lt.nodes.new("ShaderNodeTexImage")
    lo.data.materials.clear(); lo.data.materials.append(lm)

    def out(sock):
        for l in list(ho.inputs["Surface"].links):
            ht.links.remove(l)
        ht.links.new(sock, ho.inputs["Surface"])
    ims = {}
    for kind, btype, data in (("D", "EMIT", False), ("N", "NORMAL", True), ("R", "EMIT", True)):
        im = bpy.data.images.new("T_RatHQ_%s_%s" % (name, kind), size, size, alpha=False, float_buffer=data)
        if data:
            im.colorspace_settings.name = "Non-Color"
        img.image = im; lt.nodes.active = img
        if kind == "D":
            ht.links.new(base, em.inputs["Color"]); out(em.outputs[0])
        elif kind == "N":
            out(hb.outputs[0])
        else:
            if rough is None:
                em.inputs["Color"].default_value = (0.7, 0.7, 0.7, 1)
                for l in list(em.inputs["Color"].links):
                    ht.links.remove(l)
            else:
                ht.links.new(rough, em.inputs["Color"])
            out(em.outputs[0])
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        hi.select_set(True); lo.select_set(True); bpy.context.view_layer.objects.active = lo
        bpy.ops.object.bake(type=btype)
        ims[kind] = im
    # RM no formato do jogo: R = 1, G = rugosidade, B = 0
    R = np.asarray(ims["R"].pixels[:], np.float32).reshape(size, size, 4)
    rm = bpy.data.images.new("T_RatHQ_%s_RM" % name, size, size, alpha=False, float_buffer=True); rm.colorspace_settings.name = "Non-Color"
    A = np.zeros_like(R); A[..., 0] = 1.0; A[..., 1] = R[..., 0]; A[..., 3] = 1.0
    rm.pixels.foreach_set(A.ravel()); bpy.data.images.remove(ims.pop("R")); ims["RM"] = rm
    for kind, im in ims.items():
        p = os.path.join(TEX, "T_RatHQ_%s_%s.png" % (name, kind)); im.filepath_raw = p; im.file_format = "PNG"; im.save()
        im.pack()
    lt.nodes.remove(img)
    pb = next(n for n in lt.nodes if n.type == "BSDF_PRINCIPLED")
    td = lt.nodes.new("ShaderNodeTexImage"); td.image = ims["D"]; lt.links.new(td.outputs["Color"], pb.inputs["Base Color"])
    tn = lt.nodes.new("ShaderNodeTexImage"); tn.image = ims["N"]
    nm = lt.nodes.new("ShaderNodeNormalMap"); lt.links.new(tn.outputs["Color"], nm.inputs["Color"]); lt.links.new(nm.outputs["Normal"], pb.inputs["Normal"])
    tr = lt.nodes.new("ShaderNodeTexImage"); tr.image = ims["RM"]
    sp = lt.nodes.new("ShaderNodeSeparateColor"); lt.links.new(tr.outputs["Color"], sp.inputs["Color"]); lt.links.new(sp.outputs[1], pb.inputs["Roughness"])
    log("  texturas 2K:", ", ".join(ims))


def preview(name, tag):
    os.makedirs(PREV, exist_ok=True)
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    # 1000 px = 0,85 m; centro da imagem em z = 0,375 (para medir juntas: x = (px-500)*0.00085)
    sc.render.resolution_x, sc.render.resolution_y = 1000, 1000; sc.view_settings.view_transform = "Standard"
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.6, 0.6, 0.62, 1)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = 0.85
    for v, loc, rot in (("front", (0, -3, 0.375), (math.pi / 2, 0, 0)), ("side", (3, 0, 0.375), (math.pi / 2, 0, math.pi / 2))):
        cam.location = loc; cam.rotation_euler = rot
        sc.render.filepath = os.path.join(PREV, "%s_%s_%s.png" % (name, tag, v)); bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)


def _clusters(vals, gap=0.012):
    """Agrupa valores 1D em faixas contínuas (separadas por buracos > gap)."""
    v = np.sort(vals)
    if len(v) == 0:
        return []
    cuts = np.where(np.diff(v) > gap)[0]
    starts = np.r_[0, cuts + 1]; ends = np.r_[cuts, len(v) - 1]
    return [(v[s], v[e], e - s + 1) for s, e in zip(starts, ends)]


def measure(name):
    """Perfis por altura: faixas em x (tronco no meio, braços dos lados) e y, para achar as juntas."""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, name + "_prep.blend"))
    ob = bpy.data.objects[name]
    co = np.empty(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    log(name, "bbox", co.min(0).round(3), co.max(0).round(3))
    for z in np.arange(0.0, 0.75, 0.02):
        s = co[(co[:, 2] >= z) & (co[:, 2] < z + 0.02)]
        cx = [(round(a, 3), round(b, 3), n) for a, b, n in _clusters(s[:, 0]) if n > 15]
        cy = [(round(a, 3), round(b, 3), n) for a, b, n in _clusters(s[:, 1]) if n > 15]
        log("  z=%.2f x:%s y:%s" % (z, cx, cy))


# centro do corpo (meio dos pés em x, meio do tronco em y a 0,36 m) medido no "measure"
CENTER = {"Pedrinho": (-0.05, -0.07), "Nina": (-0.025, -0.125), "Juno": (-0.066, -0.066)}


def center(name):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, name + "_prep.blend"))
    ob = bpy.data.objects[name]; cx, cy = CENTER[name]
    for v in ob.data.vertices:
        v.co.x -= cx; v.co.y -= cy
    ob.data.update()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + "_prep.blend"))
    preview(name, "center")


# juntas medidas nas vistas de frente/lado (lado +x; o lado -x é espelhado). y < 0 = frente.
J = {
    "Pedrinho": dict(neck=(0.0, 0.425), head_top=0.72, chest=0.33, spine=0.25, pelvis=0.15,
                     shoulder=(0.075, 0.008, 0.392), elbow=(0.14, 0.0, 0.307), wrist=(0.17, -0.02, 0.256), hand_tip=(0.172, -0.03, 0.18),
                     hip=(0.055, 0.0, 0.17), knee=(0.075, -0.008, 0.086), ankle=(0.08, -0.015, 0.043), toe=(0.085, -0.1, 0.018),
                     ear=((0.12, 0.03, 0.6), (0.21, 0.05, 0.64))),
    "Nina": dict(neck=(0.0, 0.455), head_top=0.72, chest=0.36, spine=0.28, pelvis=0.2,
                 shoulder=(0.055, 0.013, 0.4175), elbow=(0.11, 0.0, 0.341), wrist=(0.145, -0.025, 0.294), hand_tip=(0.15, -0.035, 0.243),
                 hip=(0.05, 0.005, 0.215), knee=(0.05, -0.008, 0.111), ankle=(0.06, -0.01, 0.052), toe=(0.065, -0.064, 0.016),
                 ear=((0.095, 0.05, 0.63), (0.18, 0.075, 0.64))),
    "Juno": dict(neck=(0.0, 0.44), head_top=0.72, chest=0.33, spine=0.25, pelvis=0.15,
                 shoulder=(0.081, 0.017, 0.4005), elbow=(0.153, -0.017, 0.3155), wrist=(0.183, -0.045, 0.269), hand_tip=(0.185, -0.068, 0.18),
                 hip=(0.06, 0.0, 0.17), knee=(0.07, -0.01, 0.086), ankle=(0.08, -0.015, 0.052), toe=(0.085, -0.098, 0.012),
                 ear=((0.11, 0.04, 0.6), (0.195, 0.068, 0.62))),
}
PARENT = {"pelvis": "root", "spine": "pelvis", "chest": "spine", "head": "chest",
          "ear_l": "head", "ear_r": "head", "upperarm_l": "chest", "upperarm_r": "chest",
          "lowerarm_l": "upperarm_l", "lowerarm_r": "upperarm_r", "hand_l": "lowerarm_l", "hand_r": "lowerarm_r",
          "thigh_l": "pelvis", "thigh_r": "pelvis", "calf_l": "thigh_l", "calf_r": "thigh_r", "foot_l": "calf_l", "foot_r": "calf_r",
          "tail_01": "pelvis", "tail_02": "tail_01", "tail_03": "tail_02", "tail_04": "tail_03", "tail_05": "tail_04"}
CONNECT = {"spine", "chest", "head", "lowerarm_l", "lowerarm_r", "hand_l", "hand_r", "calf_l", "calf_r", "foot_l", "foot_r",
           "tail_02", "tail_03", "tail_04", "tail_05"}


def tail_curve(ob):
    """Linha central do rabo: ponta = vértice mais longe em +x abaixo das orelhas; distância geodésica
    (pelas arestas) até a ponta; o rabo acaba onde a seção fica grossa (corpo)."""
    me = ob.data; n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    ev = np.empty(len(me.edges) * 2, int); me.edges.foreach_get("vertices", ev); ev = ev.reshape(-1, 2)
    import heapq
    adj = [[] for _ in range(n)]
    for a, b in ev:
        d = float(np.linalg.norm(co[a] - co[b])); adj[a].append((b, d)); adj[b].append((a, d))
    # só a peça principal (pedacinhos soltos não contam)
    comp = np.full(n, -1); sizes = []
    for s in range(n):
        if comp[s] >= 0:
            continue
        k = len(sizes); comp[s] = k; st = [s]; c = 0
        while st:
            v = st.pop(); c += 1
            for w, _ in adj[v]:
                if comp[w] < 0:
                    comp[w] = k; st.append(w)
        sizes.append(c)
    main = int(np.argmax(sizes))
    cand = np.where((co[:, 2] < 0.48) & (comp == main))[0]; tip = cand[np.argmax(co[cand, 0])]
    dist = np.full(n, np.inf); dist[tip] = 0.0; pq = [(0.0, tip)]
    while pq:
        d, v = heapq.heappop(pq)
        if d > dist[v] or d > 0.8:
            continue
        for w, l in adj[v]:
            nd = d + l
            if nd < dist[w]:
                dist[w] = nd; heapq.heappush(pq, (nd, w))
    pts = []
    for b in np.arange(0.0, 0.8, 0.01):
        sel = (dist >= b) & (dist < b + 0.01)
        if sel.sum() < 3:
            if b < 0.05:
                continue                                      # ponta fina tem poucos vértices
            break
        c = co[sel].mean(0); r = np.linalg.norm(co[sel] - c, axis=1).mean()
        if r > 0.03 and b > 0.05:
            break
        pts.append(c)
    pts = np.array(pts[::-1])                                 # raiz -> ponta
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    out = [tuple(pts[np.searchsorted(L, t * L[-1]).clip(0, len(pts) - 1)]) for t in np.linspace(0, 1, 6)]
    log("  rabo: %d pontos, comprimento %.3f m, raiz %s" % (len(pts), L[-1], np.round(out[0], 3)))
    return out, dist


def joints(name, tail_pts):
    j = J[name]; nz = j["neck"][1]
    B = {"root": ((0, 0, 0), (0, 0.08, 0)),
         "pelvis": ((0, 0, j["pelvis"]), (0, 0, j["spine"])),
         "spine": ((0, 0, j["spine"]), (0, 0, j["chest"])),
         "chest": ((0, 0, j["chest"]), (0, 0, nz)),
         "head": ((0, 0, nz), (0, 0, j["head_top"]))}
    for s, sd in (("l", 1), ("r", -1)):
        M = lambda p: (p[0] * sd, p[1], p[2])
        B["ear_" + s] = (M(j["ear"][0]), M(j["ear"][1]))
        B["upperarm_" + s] = (M(j["shoulder"]), M(j["elbow"]))
        B["lowerarm_" + s] = (M(j["elbow"]), M(j["wrist"]))
        B["hand_" + s] = (M(j["wrist"]), M(j["hand_tip"]))
        B["thigh_" + s] = (M(j["hip"]), M(j["knee"]))
        B["calf_" + s] = (M(j["knee"]), M(j["ankle"]))
        B["foot_" + s] = (M(j["ankle"]), M(j["toe"]))
    for i in range(5):
        B["tail_%02d" % (i + 1)] = (tail_pts[i], tail_pts[i + 1])
    return B


def rig(name):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, name + "_prep.blend"))
    ob = bpy.data.objects[name]
    tp, _ = tail_curve(ob)
    B = joints(name, tp)
    arm = bpy.data.objects.new("Armature", bpy.data.armatures.new(name + "_Arm")); bpy.context.scene.collection.objects.link(arm)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm; arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    for n in ["root", "pelvis", "spine", "chest", "head"] + [k for k in B if k not in ("root", "pelvis", "spine", "chest", "head")]:
        b = eb.new(n); b.head = Vector(B[n][0]); b.tail = Vector(B[n][1])
    for n, p in PARENT.items():
        eb[n].parent = eb[p]; eb[n].use_connect = n in CONNECT and (eb[n].head - eb[p].tail).length < 1e-4
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.data.bones["root"].use_deform = False
    # pesos automáticos (calor) direto na malha; se falhar, numa cópia fechada por voxel e transfere
    ob.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    unweighted = sum(1 for v in ob.data.vertices if not v.groups)
    log("  vértices sem peso:", unweighted, "de", len(ob.data.vertices))
    if unweighted > len(ob.data.vertices) * 0.02:
        proxy_weights(ob, arm)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + ".blend"))
    export(name, ob, arm)
    pose_test(name, ob, arm)


def proxy_weights(ob, arm):
    px = ob.copy(); px.data = ob.data.copy(); bpy.context.scene.collection.objects.link(px); px.name = ob.name + "_proxy"
    px.vertex_groups.clear(); px.modifiers.clear(); px.parent = None
    rm = px.modifiers.new("R", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.003
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = px; px.select_set(True)
    bpy.ops.object.modifier_apply(modifier="R")
    px.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    ob.vertex_groups.clear()
    for g in px.vertex_groups:
        ob.vertex_groups.new(name=g.name)
    dt = ob.modifiers.new("DT", "DATA_TRANSFER"); dt.object = px; dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}; dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.select_all(action="DESELECT"); bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.modifier_move_to_index(modifier="DT", index=0)
    bpy.ops.object.modifier_apply(modifier="DT")
    bpy.data.objects.remove(px, do_unlink=True)
    log("  pesos transferidos da cópia por voxel; sem peso agora:", sum(1 for v in ob.data.vertices if not v.groups))


def export(name, ob, arm):
    os.makedirs(FBX, exist_ok=True)
    ob.name = "SK_RatHQ_" + name
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    p = os.path.join(FBX, "SK_RatHQ_%s.fbx" % name)
    bpy.ops.export_scene.fbx(filepath=p, use_selection=True, object_types={"ARMATURE", "MESH"}, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_UNITS", add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE",
                             primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y",
                             path_mode="AUTO", embed_textures=False)
    ob.name = name
    log("  FBX:", p)


def pose_test(name, ob, arm):
    """Prévia de pose (correndo e segurando arma) para conferir os pesos."""
    pb = arm.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"
    pb["thigh_l"].rotation_euler.x = math.radians(-40); pb["calf_l"].rotation_euler.x = math.radians(50)
    pb["thigh_r"].rotation_euler.x = math.radians(35); pb["calf_r"].rotation_euler.x = math.radians(25)
    pb["upperarm_r"].rotation_euler = (math.radians(-60), 0, math.radians(20)); pb["lowerarm_r"].rotation_euler.x = math.radians(-50)
    pb["upperarm_l"].rotation_euler = (math.radians(-70), 0, math.radians(-30)); pb["lowerarm_l"].rotation_euler.x = math.radians(-40)
    pb["head"].rotation_euler.z = math.radians(15); pb["tail_02"].rotation_euler.x = math.radians(20)
    pb["ear_l"].rotation_euler.y = math.radians(15)
    bpy.context.view_layer.update()
    preview(name, "pose")
    for b in pb:
        b.rotation_euler = (0, 0, 0)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    step = argv[0] if argv else "prep"
    names = argv[1:] or list(FILES)
    for n in names:
        if step == "prep":
            prep(n)
        elif step == "measure":
            measure(n)
        elif step == "center":
            center(n)
        elif step == "rig":
            rig(n)
