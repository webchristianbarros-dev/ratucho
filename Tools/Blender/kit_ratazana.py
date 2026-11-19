"""RATAZANA — separa as folhas de cenário (Kit_Cozinha, Cozinha_Casca) em peças de jogo.

1. split_sheet(glb, tag): projeta as faces na vista de frente (X,Z), rotula regiões conectadas numa grade
   e cria uma peça por região (alta resolução). Salva SourceArt/Blender/Environment/<tag>_Split.blend e uma
   folha numerada para identificar as peças.
2. finish_piece(...): reduz, faz bake de cor/normal (textura própria), escala e exporta o FBX.
"""
import bpy, bmesh, os, math, json
from collections import deque
from mathutils import Vector, Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
IMP = os.path.join(ROOT, "Import", "Ratazana")
ENV = os.path.join(ROOT, "Blender", "Environment")
FBX = os.path.join(ROOT, "Export", "FBX", "Ratazana", "Kitchen")
TEX = os.path.join(ROOT, "Textures", "Ratazana", "Kitchen")
SCRATCH = r"C:\Users\Chris\AppData\Local\Temp\claude\3e78451e6917650a\f0c71ead-9fae-4fe7-bd66-91c1e65d6195\scratchpad\inv"


def _ctx():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    return dict(window=win, area=area, region=next(r for r in area.regions if r.type == "WINDOW"), screen=win.screen)


def _select_only(objs, active):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


def _apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = new
    new.name = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)


def _import(glb):
    bpy.ops.wm.read_homefile(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.import_scene.gltf(filepath=glb)
    src = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    src.data.transform(src.matrix_world); src.parent = None; src.matrix_world = Matrix.Identity(4)
    for o in list(bpy.context.scene.objects):
        if o is not src:
            bpy.data.objects.remove(o, do_unlink=True)
    src.name = "Sheet"
    return src


def split_sheet(glb, tag, cell=0.0025, dilate=1, min_faces=200):
    src = _import(glb)
    me = src.data
    vs = me.vertices
    xs = [v.co.x for v in vs]; zs = [v.co.z for v in vs]
    x0, z0 = min(xs), min(zs)
    W = int((max(xs) - x0) / cell) + 2; H = int((max(zs) - z0) / cell) + 2
    occ = bytearray(W * H)
    cen = []
    for p in me.polygons:
        c = p.center
        i = int((c.x - x0) / cell); j = int((c.z - z0) / cell)
        cen.append((i, j))
        # marca a face inteira (bbox dos vértices) para não deixar buracos
        pi = [int((vs[k].co.x - x0) / cell) for k in p.vertices]; pj = [int((vs[k].co.z - z0) / cell) for k in p.vertices]
        for a in range(min(pi), max(pi) + 1):
            for b in range(min(pj), max(pj) + 1):
                occ[b * W + a] = 1
    if dilate:
        d = bytearray(occ)
        for b in range(H):
            for a in range(W):
                if occ[b * W + a]:
                    for da in range(-dilate, dilate + 1):
                        for db in range(-dilate, dilate + 1):
                            aa, bb = a + da, b + db
                            if 0 <= aa < W and 0 <= bb < H:
                                d[bb * W + aa] = 1
        occ = d
    lab = [0] * (W * H)
    n = 0
    for s in range(W * H):
        if occ[s] and not lab[s]:
            n += 1
            q = deque([s]); lab[s] = n
            while q:
                t = q.popleft(); a, b = t % W, t // W
                for aa, bb in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                    if 0 <= aa < W and 0 <= bb < H:
                        u = bb * W + aa
                        if occ[u] and not lab[u]:
                            lab[u] = n; q.append(u)
    face_lab = [lab[j * W + i] for (i, j) in cen]
    groups = {}
    for fi, l in enumerate(face_lab):
        groups.setdefault(l, []).append(fi)
    groups = {l: f for l, f in groups.items() if len(f) >= min_faces}
    # ordem de leitura: linhas de cima para baixo, esquerda para a direita
    info = []
    for l, faces in groups.items():
        mnx = min(me.polygons[f].center.x for f in faces); mxz = max(me.polygons[f].center.z for f in faces)
        info.append((l, faces, mnx, mxz))
    info.sort(key=lambda t: (-round(t[3] / 0.05), t[2]))
    pieces = []
    bm_all = bmesh.new(); bm_all.from_mesh(me); bm_all.faces.ensure_lookup_table()
    for idx, (l, faces, _, _) in enumerate(info):
        keep = set(faces)
        bm = bm_all.copy(); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
        m = bpy.data.meshes.new("P%02d" % idx); bm.to_mesh(m); bm.free()
        for mt in me.materials:
            m.materials.append(mt)
        ob = bpy.data.objects.new("P%02d" % idx, m); bpy.context.scene.collection.objects.link(ob)
        mn = Vector((min(v.co.x for v in m.vertices), min(v.co.y for v in m.vertices), min(v.co.z for v in m.vertices)))
        mx = Vector((max(v.co.x for v in m.vertices), max(v.co.y for v in m.vertices), max(v.co.z for v in m.vertices)))
        pieces.append({"id": idx, "faces": len(faces), "min": [round(v, 4) for v in mn], "max": [round(v, 4) for v in mx]})
    bm_all.free()
    bpy.data.objects.remove(src, do_unlink=True)
    os.makedirs(ENV, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ENV, tag + "_Split.blend"))
    with open(os.path.join(ENV, tag + "_pieces.json"), "w") as f:
        json.dump(pieces, f, indent=1)
    return pieces


def numbered_sheet(tag, res=1600):
    """Render de frente com o número de cada peça (para nomear)."""
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    objs = [o for o in sc.objects if o.type == "MESH"]
    mn = Vector((9, 9, 9)); mx = Vector((-9, -9, -9))
    for o in objs:
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c); mn = Vector(map(min, mn, p)); mx = Vector(map(max, mx, p))
    c = (mn + mx) / 2
    W = mx.x - mn.x; H = mx.z - mn.z
    sc.render.resolution_x = res; sc.render.resolution_y = int(res * H / W) + 20
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.3, 0.31, 0.34, 1); bg.inputs[1].default_value = 1.3
    cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam
    cd.type = "ORTHO"; cd.ortho_scale = W * 1.02; cam.location = c + Vector((0, -5, 0)); cam.rotation_euler = (1.5708, 0, 0)
    ld = bpy.data.lights.new("S", "SUN"); ld.energy = 2.2; lo = bpy.data.objects.new("S", ld); sc.collection.objects.link(lo); lo.rotation_euler = (1.0, 0.2, -0.4)
    p = os.path.join(SCRATCH, tag + "_numbered.png")
    sc.render.filepath = p; bpy.ops.render.render(write_still=True)
    # posições em pixels do centro de cada peça (para escrever os números por fora)
    marks = []
    for o in objs:
        bb = [o.matrix_world @ Vector(cc) for cc in o.bound_box]
        cx = sum(v.x for v in bb) / 8; cz = max(v.z for v in bb)
        px = (cx - (c.x - cd.ortho_scale / 2)) / cd.ortho_scale * sc.render.resolution_x
        py = (c.z + cd.ortho_scale * sc.render.resolution_y / sc.render.resolution_x / 2 - cz) / cd.ortho_scale * sc.render.resolution_x
        marks.append((o.name[1:], round(px), round(py)))
    with open(os.path.join(SCRATCH, tag + "_marks.json"), "w") as f:
        json.dump(marks, f)
    return p


def split_sheet3d(glb, tag, cell=0.004, min_faces=300):
    """Separa a folha em peças por conectividade 3D (voxels ocupados pelos vértices, 26-vizinhos)."""
    src = _import(glb)
    me = src.data
    co = [v.co.copy() for v in me.vertices]
    mn = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
    key = lambda c: (int((c.x - mn.x) / cell), int((c.y - mn.y) / cell), int((c.z - mn.z) / cell))
    occ = {}
    for c in co:
        occ[key(c)] = 0
    for p in me.polygons:
        occ.setdefault(key(p.center), 0)
    n = 0
    nb = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) != (0, 0, 0)]
    for k0 in list(occ.keys()):
        if occ[k0]:
            continue
        n += 1
        occ[k0] = n
        q = deque([k0])
        while q:
            x, y, z = q.popleft()
            for a, b, c in nb:
                kk = (x + a, y + b, z + c)
                if kk in occ and not occ[kk]:
                    occ[kk] = n
                    q.append(kk)
    groups = {}
    for p in me.polygons:
        groups.setdefault(occ[key(p.center)], []).append(p.index)
    small = [l for l, f in groups.items() if len(f) < min_faces]
    groups = {l: f for l, f in groups.items() if len(f) >= min_faces}
    info = []
    for l, faces in groups.items():
        mnx = min(me.polygons[f].center.x for f in faces); mxz = max(me.polygons[f].center.z for f in faces)
        info.append((l, faces, mnx, mxz))
    info.sort(key=lambda t: (-round(t[3] / 0.06), t[2]))
    pieces = []
    bm_all = bmesh.new(); bm_all.from_mesh(me); bm_all.faces.ensure_lookup_table()
    for idx, (l, faces, _, _) in enumerate(info):
        keep = set(faces)
        bm = bm_all.copy(); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
        m = bpy.data.meshes.new("P%02d" % idx); bm.to_mesh(m); bm.free()
        for mt in me.materials:
            m.materials.append(mt)
        ob = bpy.data.objects.new("P%02d" % idx, m); bpy.context.scene.collection.objects.link(ob)
        vmn = Vector((min(v.co.x for v in m.vertices), min(v.co.y for v in m.vertices), min(v.co.z for v in m.vertices)))
        vmx = Vector((max(v.co.x for v in m.vertices), max(v.co.y for v in m.vertices), max(v.co.z for v in m.vertices)))
        pieces.append({"id": idx, "faces": len(faces), "min": [round(v, 4) for v in vmn], "max": [round(v, 4) for v in vmx]})
    bm_all.free()
    bpy.data.objects.remove(src, do_unlink=True)
    os.makedirs(ENV, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ENV, tag + "_Split.blend"))
    with open(os.path.join(ENV, tag + "_pieces.json"), "w") as f:
        json.dump(pieces, f, indent=1)
    return {"pieces": len(pieces), "dropped_small": len(small)}


KIT_NAMES = {
    "P00": ("Fridge", 2048, 16000), "P01": ("Hood", 1024, 6000), "P02": ("WallCabinet", 2048, 16000), "P03": ("WallShelf", 1024, 9000),
    "P04": ("PanRail", 1024, 8000), "P05": ("Stove", 2048, 14000), "P06": ("SinkCounter", 2048, 18000), "P07": ("Island", 2048, 12000),
    "P08": ("DiningSet", 2048, 22000), "P09": ("Cart", 1024, 10000), "P10": ("Stool", 1024, 4000), "P11": ("TrashCan", 1024, 6000),
    "P12": ("StoolSmall", 1024, 4000), "P13": ("Crate", 1024, 3000), "P14": ("BarrelCrate", 1024, 8000), "P15": ("Toaster", 1024, 5000),
    "P16": ("Blender", 1024, 5000), "P17": ("Microwave", 1024, 5000), "P18": ("PlantPot", 1024, 6000), "P19": ("LowShelf", 2048, 10000),
    "P20": ("PaperBag", 1024, 5000), "P21": ("PetBowl", 512, 2500),
}
KIT_K = 51.35      # unidade da folha -> metros do jogo (fogão = 7,6 m; o mundo é 8x o real)


def bake_piece(hi, lo, name, size):
    """UV nova + bake de cor e normal de 'hi' para 'lo'. Retorna caminhos das texturas."""
    os.makedirs(TEX, exist_ok=True)
    with bpy.context.temp_override(**_ctx()):
        _select_only([lo], lo)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    mat = bpy.data.materials.new("M_" + name); mat.use_nodes = True
    nt = mat.node_tree; bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    imgs = {}
    for suf, cs in (("D", "sRGB"), ("N", "Non-Color")):
        im = bpy.data.images.new("T_%s_%s" % (name, suf), size, size, alpha=False); im.colorspace_settings.name = cs; imgs[suf] = im
    tD = nt.nodes.new("ShaderNodeTexImage"); tD.image = imgs["D"]
    tN = nt.nodes.new("ShaderNodeTexImage"); tN.image = imgs["N"]
    lo.data.materials.clear(); lo.data.materials.append(mat)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 1
    try:
        sc.cycles.device = "GPU"
    except Exception:
        pass
    dims = max(lo.dimensions)
    bk = sc.render.bake
    bk.use_selected_to_active = True; bk.cage_extrusion = dims * 0.012; bk.max_ray_distance = dims * 0.04; bk.margin = 6
    with bpy.context.temp_override(**_ctx()):
        _select_only([hi, lo], lo)
        nt.nodes.active = tD; bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})
        nt.nodes.active = tN; bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
    out = {}
    for suf, im in imgs.items():
        p = os.path.join(TEX, "T_%s_%s.png" % (name, suf)); im.filepath_raw = p; im.file_format = "PNG"; im.save(); out[suf] = p
    # RM liso (rugosidade 0,7)
    rm = bpy.data.images.new("T_%s_RM" % name, 32, 32, alpha=False); rm.colorspace_settings.name = "Non-Color"
    rm.pixels = [0.0, 0.7, 0.0, 1.0] * (32 * 32); p = os.path.join(TEX, "T_%s_RM.png" % name); rm.filepath_raw = p; rm.file_format = "PNG"; rm.save()
    # material de prévia ligado às texturas
    nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tD.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tN.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return out


def finish_pieces(names_map, k, prefix="SM_RZ_", only=None):
    """Para cada peça P##: baixa resolução + bake + escala k (origem no centro da base) + FBX."""
    os.makedirs(FBX, exist_ok=True)
    res = []
    for pid, (name, tex, tris) in names_map.items():
        if only and name not in only:
            continue
        hi = bpy.data.objects.get(pid)
        if not hi:
            continue
        old = bpy.data.objects.get(prefix + name)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
        for o in bpy.context.view_layer.objects:
            o.hide_render = o is not hi and o.name != pid
        if not hi.get("aligned"):
            hi["yaw"] = align_yaw(hi); hi["aligned"] = True
        lo = hi.copy(); lo.data = hi.data.copy(); lo.name = prefix + name; lo.data.name = prefix + name
        bpy.context.scene.collection.objects.link(lo)
        n0 = len(lo.data.polygons)
        if n0 > tris:
            d = lo.modifiers.new("Dec", "DECIMATE"); d.ratio = tris / n0; d.use_collapse_triangulate = True
            _apply_modifiers(lo)
        hi.hide_render = False; lo.hide_render = False
        bake_piece(hi, lo, prefix[3:] + name, tex)
        # escala e origem: centro da base
        vs = lo.data.vertices
        mn = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
        mx = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
        base = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
        lo.data.transform(Matrix.Scale(k, 4) @ Matrix.Translation(-base))
        out = os.path.join(FBX, lo.name + ".fbx")
        with bpy.context.temp_override(**_ctx()):
            _select_only([lo], lo)
            bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                                     apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE", axis_forward="-Z", axis_up="Y",
                                     path_mode="AUTO", embed_textures=False)
        d = lo.dimensions
        res.append((lo.name, hi.get("yaw"), [round(d.x, 2), round(d.y, 2), round(d.z, 2)]))
        lo.data.transform(Matrix.Translation(base) @ Matrix.Scale(1.0 / k, 4))     # volta para a folha (próximos bakes)
        lo.hide_set(True)
    return res


def align_yaw(ob, step=0.5):
    """Endireita a peça: acha o ângulo do menor retângulo envolvente (vista de cima) e gira para alinhar aos eixos,
    escolhendo a rotação mais próxima de zero (a frente continua virada para -Y, como na folha)."""
    allv = ob.data.vertices; stepv = max(1, len(allv) // 6000)
    pts = [(allv[i].co.x, allv[i].co.y) for i in range(0, len(allv), stepv)]
    best = (1e9, 0.0)
    a = 0.0
    while a < 90.0:
        r = math.radians(a); c, s = math.cos(r), math.sin(r)
        xs = [x * c + y * s for x, y in pts]; ys = [-x * s + y * c for x, y in pts]
        area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        if area < best[0]:
            best = (area, a)
        a += step
    ang = best[1]
    if ang > 45.0:
        ang -= 90.0
    cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
    M = Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.radians(-ang), 4, "Z") @ Matrix.Translation((-cx, -cy, 0))
    ob.data.transform(M)
    ob.data.update()
    return round(ang, 1)