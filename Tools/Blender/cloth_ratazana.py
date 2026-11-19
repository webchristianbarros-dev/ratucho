"""RATAZANA — roupas de corpo (camisetas/moletons/coletes e bermudas/calças) como "segunda pele".

Cada roupa vira uma cópia da pele do próprio rato (tronco para as de cima; quadril+pernas para as de baixo),
inflada alguns milímetros, com os MESMOS pesos do esqueleto (deforma junto com a animação procedural) e com a
roupa da folha Roupas_Acessorios projetada de frente e de costas (máscara = silhueta da roupa).

Etapas (uma chamada cada, porque abrir arquivo invalida o contexto):
  exec(...); open_file(ROUPAS)  ->  exec(...); render_garments()      # imagens frente/costas + ícones do menu
  exec(...); open_file(RIGGED)  ->  exec(...); build_shells()         # SK_Cloth_<Item>_<Rato>.fbx + Cloth_Shells.blend
  exec(...); render_layers()                                          # camadas do menu (pose do retrato)
"""
import bpy, bmesh, os, json, math
import numpy as np
from mathutils import Vector, Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
ENV = os.path.join(ROOT, "Blender", "Environment")
CHAR = os.path.join(ROOT, "Blender", "Characters")
ROUPAS = os.path.join(ENV, "Roupas_Split.blend")
RIGGED = os.path.join(CHAR, "Ratazana_Rigged.blend")
BASE = os.path.join(CHAR, "Ratazana_Base.blend")
FBX = os.path.join(ROOT, "Export", "FBX", "Ratazana", "Clothes")
TEX = os.path.join(ROOT, "Textures", "Ratazana", "Clothes")
UI = os.path.join(ROOT, "Textures", "UI")
WORKIMG = os.path.join(TEX, "_work")
RATS = ("Pedrinho", "Nina", "Juno")

# peça da folha -> roupas da esquerda para a direita
PIECES = {
    "P06": ["HoodieBlack", "HoodiePink"],
    "P07": ["DenimVest", "PlaidShirt", "LabCoat"],
    "P08": ["SafetyVest", "SkullTee"],
    "P10": ["JeanShorts"],
    "P11": ["CamoShorts"],
    "P12": ["CargoPants", "PlaidSkirt", "SportShorts", "StripedPants"],
    "P13": ["Sweatpants"],
    "P14": ["Jeans"],
}
TOPS = ["HoodieBlack", "HoodiePink", "DenimVest", "PlaidShirt", "LabCoat", "SafetyVest", "SkullTee"]
BOTTOMS = ["JeanShorts", "CamoShorts", "CargoPants", "PlaidSkirt", "SportShorts", "StripedPants", "Sweatpants", "Jeans"]
LONG = {"CargoPants", "StripedPants", "Sweatpants", "Jeans"}          # cobrem a canela
TORSO_FRAC = 0.64        # nas de cima, a parte central da roupa (sem mangas) cobre o tronco
# mangas: curtas (braço) ou compridas (braço + antebraço); a cor vem das laterais da própria roupa
SLEEVES = {"HoodieBlack": "long", "HoodiePink": "long", "DenimVest": "short", "PlaidShirt": "long", "LabCoat": "long",
           "SafetyVest": "short", "SkullTee": "short"}
SLEEVE_COLOR = {}
INFLATE = 0.009          # m (o rato tem 0,75 m)
SMOOTH_ITERS = 12


def open_file(path):
    bpy.ops.wm.open_mainfile(filepath=path)


def _ctx():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    return dict(window=win, area=area, region=next(r for r in area.regions if r.type == "WINDOW"), screen=win.screen)


def _split_x(ob, bins=240):
    """Separa uma peça com várias roupas lado a lado pelos vãos vazios no eixo X."""
    xs = np.array([v.co.x for v in ob.data.vertices])
    h, edges = np.histogram(xs, bins=bins)
    groups, cur = [], None
    for i, c in enumerate(h):
        if c > 0 and cur is None:
            cur = edges[i]
        if c == 0 and cur is not None:
            groups.append((cur, edges[i])); cur = None
    if cur is not None:
        groups.append((cur, edges[-1]))
    # junta vãos pequenos (furos dentro da mesma roupa)
    merged = []
    span = xs.max() - xs.min()
    for g in groups:
        if merged and g[0] - merged[-1][1] < span * 0.02:
            merged[-1] = (merged[-1][0], g[1])
        else:
            merged.append(g)
    big = [g for g in merged if g[1] - g[0] > span * 0.08]
    return big


def _split_valleys(ob, n, bins=300):
    """Roupas encostadas: corta nos n-1 vales de menor densidade de vértices no eixo X."""
    xs = np.array([v.co.x for v in ob.data.vertices])
    h, edges = np.histogram(xs, bins=bins)
    k = np.ones(7) / 7.0
    hs = np.convolve(h, k, mode="same")
    span = bins / (n + 1)
    cuts = []
    order = np.argsort(hs)
    for i in order:
        if i < bins * 0.08 or i > bins * 0.92:
            continue
        if all(abs(i - c) > span * 0.7 for c in cuts):
            cuts.append(i)
        if len(cuts) == n - 1:
            break
    cuts = sorted(cuts)
    b = [xs.min()] + [edges[c] for c in cuts] + [xs.max() + 1e-6]
    return [(b[i], b[i + 1]) for i in range(n)]


def _albedo_material(src_mat):
    """Cópia do material da folha que só emite a cor base (render sem luz nem brilho: a luz vem do jogo)."""
    nm = "M_Albedo_" + src_mat.name
    if bpy.data.materials.get(nm):
        return bpy.data.materials[nm]
    mat = src_mat.copy(); mat.name = nm
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    em = nt.nodes.new("ShaderNodeEmission")
    if bsdf.inputs["Base Color"].links:
        nt.links.new(bsdf.inputs["Base Color"].links[0].from_socket, em.inputs["Color"])
    else:
        em.inputs["Color"].default_value = bsdf.inputs["Base Color"].default_value
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def render_garments(res=512):
    os.makedirs(WORKIMG, exist_ok=True)
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.film_transparent = True; sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.8, 0.8, 0.8, 1); bg.inputs[1].default_value = 1.0
    cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam; cd.type = "ORTHO"
    for nm, rot, en in (("K", (0.6, 0.0, 0.3), 1.6), ("B", (2.5, 0.0, 3.0), 1.2)):
        d = bpy.data.lights.new(nm, "SUN"); d.energy = en
        lo = bpy.data.objects.new(nm, d); sc.collection.objects.link(lo); lo.rotation_euler = rot
    info = {}
    for pid, names in PIECES.items():
        src = bpy.data.objects[pid]
        ranges = _split_x(src)
        if len(ranges) != len(names):
            ranges = _split_valleys(src, len(names))
        if len(ranges) != len(names):
            info[pid] = "esperava %d roupas, achei %d" % (len(names), len(ranges))
            continue
        for name, (x0, x1) in zip(names, ranges):
            bm = bmesh.new(); bm.from_mesh(src.data)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if not (x0 <= f.calc_center_median().x <= x1)], context="FACES")
            me = bpy.data.meshes.new("G_" + name); bm.to_mesh(me); bm.free()
            for m in src.data.materials:
                me.materials.append(m)
            ob = bpy.data.objects.new("G_" + name, me); sc.collection.objects.link(ob)
            me.materials.clear(); me.materials.append(_albedo_material(src.data.materials[0]))
            vs = [v.co for v in me.vertices]
            mn = Vector([min(v[i] for v in vs) for i in range(3)]); mx = Vector([max(v[i] for v in vs) for i in range(3)])
            c = (mn + mx) / 2; W = mx.x - mn.x; H = mx.z - mn.z
            for o in sc.objects:
                if o.type == "MESH":
                    o.hide_render = o is not ob
            sc.render.resolution_x = res; sc.render.resolution_y = max(64, int(res * H / W))
            cd.ortho_scale = max(W, H) * 1.0
            for view, loc, rot in (("F", c + Vector((0, -3, 0)), (math.pi / 2, 0, 0)), ("B", c + Vector((0, 3, 0)), (math.pi / 2, 0, math.pi))):
                cam.location = loc; cam.rotation_euler = rot
                sc.render.filepath = os.path.join(WORKIMG, "%s_%s.png" % (name, view))
                bpy.ops.render.render(write_still=True)
            info[name] = [round(W, 4), round(H, 4)]
            # ícone do menu (frente, quadrado com margem)
            sc.render.resolution_x = 256; sc.render.resolution_y = 256; cd.ortho_scale = max(W, H) * 1.12
            cam.location = c + Vector((0, -3, 0)); cam.rotation_euler = (math.pi / 2, 0, 0)
            sc.render.filepath = os.path.join(UI, "T_M_Item_%s.png" % name)
            bpy.ops.render.render(write_still=True)
    with open(os.path.join(WORKIMG, "garments.json"), "w") as f:
        json.dump(info, f, indent=1)
    return info


def _load_px(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)   # linha 0 = baixo
    bpy.data.images.remove(im)
    return px


def _resize(px, w, h):
    """Redimensiona por vizinho mais próximo (suficiente para textura de roupa)."""
    H0, W0 = px.shape[:2]
    yi = (np.arange(h) * H0 / h).astype(int); xi = (np.arange(w) * W0 / w).astype(int)
    return px[yi][:, xi]


def garment_texture(name, size=1024):
    """Textura 2:1 — metade esquerda = frente, direita = costas (já recortada para o tronco nas de cima)."""
    out = os.path.join(TEX, "T_Cloth_%s_D.png" % name)
    F = _load_px(os.path.join(WORKIMG, name + "_F.png")); B = _load_px(os.path.join(WORKIMG, name + "_B.png"))
    if name in TOPS:
        W0 = F.shape[1]; a = int(W0 * (1 - TORSO_FRAC) / 2); b = W0 - a
        top = int(F.shape[0] * 0.86)            # sem capuz/gola (a cabeça do rato fica de fora)
        F = F[:top, a:b]; B = B[:top, a:b]
    half = size // 2
    tex = np.zeros((half, size, 4), dtype=np.float32)
    tex[:, :half] = _resize(F, half, half)
    tex[:, half:] = _resize(B, half, half)
    # sangra a cor para fora da silhueta (evita borda clara no filtro), mantendo o alfa original
    rgb = tex[..., :3]; al = tex[..., 3:4]
    mean = (rgb * al).sum(axis=(0, 1)) / max(al.sum(), 1e-3)
    tex[..., :3] = np.where(al > 0.05, rgb / np.maximum(al, 1e-3), mean)
    tex[..., :3] = np.clip(tex[..., :3], 0, 1)
    im = bpy.data.images.new("T_Cloth_%s_D" % name, size, half, alpha=True)
    im.pixels = tex.ravel()
    im.filepath_raw = out; im.file_format = "PNG"; im.save()
    return im


def _dominant(ob):
    names = {g.index: g.name for g in ob.vertex_groups}
    dom = []
    for v in ob.data.vertices:
        best, bw = None, 0.0
        for g in v.groups:
            if g.weight > bw:
                best, bw = names.get(g.group), g.weight
        dom.append(best)
    return dom


def _region(rat, arm, kind, long_pants, sleeves=None):
    """Faces do rato cobertas pela roupa, pelo osso dominante de cada vértice."""
    dom = _dominant(rat)
    pel = arm.data.bones["pelvis"].head_local.z
    spine = arm.data.bones["spine"].head_local.z
    waist = pel + (spine - pel) * 0.55
    if kind == "top":
        ok_bones = {"spine", "chest", "pelvis"}
        if sleeves:
            ok_bones |= {"upperarm_l", "upperarm_r"} | ({"lowerarm_l", "lowerarm_r"} if sleeves == "long" else set())
    else:
        ok_bones = {"pelvis", "thigh_l", "thigh_r"} | ({"calf_l", "calf_r"} if long_pants else set())
    head = arm.data.bones["head"].head_local.z
    cand = []
    for p in rat.data.polygons:
        vs = p.vertices
        if sum(1 for i in vs if dom[i] in ok_bones) * 3 < len(vs) * 2:      # maioria dos vértices no osso certo
            continue
        z = p.center.z
        if kind == "top" and (z < waist - 0.01 or z > head - 0.02):     # nada no queixo/focinho
            continue
        if kind == "bottom" and z > waist + 0.02:
            continue
        cand.append(p)
    # tira o que sai muito do corpo (mochila, bolsas do cinto): distância ao eixo da fatia > 1,3x a mediana
    faces = []
    bins = {}
    for p in cand:
        bins.setdefault(int(p.center.z / 0.02), []).append(p)
    for ps in bins.values():
        xs = sorted(p.center.x for p in ps); ys = sorted(p.center.y for p in ps)
        if kind == "bottom":
            faces += [p.index for p in ps]        # pernas: sem filtro (é onde a calça fica)
            continue
        # tronco: a frente fica toda; nas costas, só até a profundidade do corpo (a mochila fica de fora)
        body = [p for p in ps if dom[p.vertices[0]] in ("spine", "chest", "pelvis")]
        if not body:
            faces += [p.index for p in ps]
            continue
        ys = sorted(p.center.y for p in body); xs_ = sorted(p.center.x for p in body)
        y_front = ys[int(len(ys) * 0.05)]
        width = xs_[int(len(xs_) * 0.95)] - xs_[int(len(xs_) * 0.05)]
        y_back_max = y_front + width * 0.78
        faces += [p.index for p in ps if p.center.y <= y_back_max or p.normal.y < 0.2]
    return faces, waist


def _make_shell(rat, arm, item, kind):
    faces, waist = _region(rat, arm, kind, item in LONG)
    keep = set(faces)
    me = rat.data.copy(); me.name = "SK_Cloth_%s_%s" % (item, rat.name)
    ob = rat.copy(); ob.data = me; ob.name = me.name
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # alisa as saliências da roupa original do rato (cinto, bolsos, colete) para a peça nova ficar lisa
    bm.normal_update()
    orig = {v.index: v.co.copy() for v in bm.verts}
    for v in bm.verts:
        v.co += v.normal * INFLATE
    for _ in range(SMOOTH_ITERS):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.6, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    # garante que nada ficou para dentro da pele original (o alisamento "afunda" as partes convexas)
    for v in bm.verts:
        o = orig[v.index]
        d = (v.co - o).dot(v.normal)
        if d < INFLATE:
            v.co += v.normal * (INFLATE - d)
    # UV de projeção: frente (normal -Y) na metade esquerda, costas na direita (espelhada como a foto de costas)
    uvl = bm.loops.layers.uv.verify()
    xs = [v.co.x for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    for f in bm.faces:
        back = f.normal.y > 0.0
        for l in f.loops:
            u = (l.vert.co.x - x0) / max(x1 - x0, 1e-6); vv = (l.vert.co.z - z0) / max(z1 - z0, 1e-6)
            l[uvl].uv = (0.5 + (1.0 - u) * 0.5 if back else u * 0.5, vv)
    # só a camada de UV de projeção
    bm.to_mesh(me); bm.free()
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[0])
    mat = bpy.data.materials.get("M_Cloth_" + item) or bpy.data.materials.new("M_Cloth_" + item)
    mat.use_nodes = True; mat.blend_method = "CLIP" if hasattr(mat, "blend_method") else mat.blend_method
    nt = mat.node_tree; bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tn = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None) or nt.nodes.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.get("T_Cloth_%s_D" % item) or bpy.data.images.load(os.path.join(TEX, "T_Cloth_%s_D.png" % item))
    nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"]); nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
    me.materials.clear(); me.materials.append(mat)
    return ob, (x0, x1, z0, z1)


def build_shells():
    os.makedirs(FBX, exist_ok=True)
    for it in TOPS + BOTTOMS:
        garment_texture(it)
    res = {}
    for r in RATS:
        rat = bpy.data.objects[r]; arm = bpy.data.objects[r + "_Armature"]
        off = arm.location.copy()
        for it in TOPS + BOTTOMS:
            ob, box = _make_shell(rat, arm, it, "top" if it in TOPS else "bottom")
            res["%s_%s" % (it, r)] = (len(ob.data.polygons), [round(b, 3) for b in box])
            arm.location = (0, 0, 0); ob.location = (0, 0, 0)
            bpy.context.view_layer.update()
            with bpy.context.temp_override(**_ctx()):
                for o in bpy.context.view_layer.objects:
                    o.select_set(False)
                ob.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
                bpy.ops.export_scene.fbx(filepath=os.path.join(FBX, ob.name + ".fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
                                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", add_leaf_bones=False, bake_anim=False,
                                         mesh_smooth_type="FACE", primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y",
                                         path_mode="AUTO", embed_textures=False)
            arm.location = off; ob.location = rat.location
            ob["box"] = box
            ob.hide_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(CHAR, "Cloth_Shells.blend"))
    return res


def _emit_material(item, use_alpha):
    nm = "M_ClothBake_%s_%d" % (item, use_alpha)
    mat = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.get("T_Cloth_%s_D" % item) or bpy.data.images.load(os.path.join(TEX, "T_Cloth_%s_D.png" % item))
    tx.interpolation = "Closest" if use_alpha else "Linear"
    nt.links.new(tx.outputs["Alpha" if use_alpha else "Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def bake_overlays(rats=RATS, size=1024):
    """Pinta cada roupa na textura do PRÓPRIO rato (UV dele): T_Cloth_<Item>_<Rato>.png (RGB = roupa, A = onde cobre).
    A 'segunda pele' (alisada/inflada) serve só de origem do bake; no jogo o material do rato mistura por cima do pelo."""
    os.makedirs(TEX, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 1
    try:
        sc.cycles.device = "GPU"
    except Exception:
        pass
    bk = sc.render.bake
    bk.use_selected_to_active = True; bk.cage_extrusion = 0.03; bk.max_ray_distance = 0.06; bk.margin = 8   # raio nasce 3 cm fora e entra: acha a pele inflada
    for it in TOPS + BOTTOMS:
        if not bpy.data.images.get("T_Cloth_%s_D" % it):
            garment_texture(it)
    done = []
    for r in rats:
        rat = bpy.data.objects[r]; arm = bpy.data.objects[r + "_Armature"]
        rmat = rat.data.materials[0]; nt = rmat.node_tree
        target = nt.nodes.new("ShaderNodeTexImage")
        for it in TOPS + BOTTOMS:
            shell, _ = _make_shell(rat, arm, it, "top" if it in TOPS else "bottom")
            shell.modifiers.clear()   # pose de repouso (igual ao rato sem pose)
            rgb = np.zeros((size, size, 4), dtype=np.float32)
            for use_alpha in (False, True):
                im = bpy.data.images.new("bake_%s_%s_%d" % (it, r, use_alpha), size, size, alpha=False, float_buffer=True)
                im.colorspace_settings.name = "Non-Color" if use_alpha else "sRGB"
                target.image = im; nt.nodes.active = target
                shell.data.materials.clear(); shell.data.materials.append(_emit_material(it, use_alpha))
                with bpy.context.temp_override(**_ctx()):
                    for o in bpy.context.view_layer.objects:
                        o.select_set(False)
                    shell.hide_set(False); rat.hide_set(False)
                    shell.hide_render = False; rat.hide_render = False
                    shell.select_set(True); rat.select_set(True); bpy.context.view_layer.objects.active = rat
                    bpy.ops.object.bake(type="EMIT")
                px = np.array(im.pixels[:], dtype=np.float32).reshape(size, size, 4)
                if use_alpha:
                    rgb[..., 3] = np.clip(px[..., 0], 0, 1)
                else:
                    rgb[..., :3] = np.clip(px[..., :3], 0, 1)
                bpy.data.images.remove(im)
            out = bpy.data.images.new("T_Cloth_%s_%s" % (it, r), size, size, alpha=True)
            out.pixels = rgb.ravel()
            out.filepath_raw = os.path.join(TEX, "T_Cloth_%s_%s.png" % (it, r)); out.file_format = "PNG"; out.save()
            bpy.data.objects.remove(shell, do_unlink=True)
            done.append(out.name)
        nt.nodes.remove(target)
    return done

def paint_overlays(rats=RATS, items=None, size=1024):
    """Pinta cada roupa direto na UV do rato (sem raios): para cada texel das faces cobertas, acha o ponto 3D do
    corpo, projeta de frente/costas na imagem da roupa e copia a cor. Saída: T_Cloth_<Item>_<Rato>.png (A = cobre)."""
    items = items or (TOPS + BOTTOMS)
    os.makedirs(TEX, exist_ok=True)
    garments = {}
    for it in items:
        path = os.path.join(TEX, "T_Cloth_%s_D.png" % it)
        if not os.path.exists(path):
            garment_texture(it)
        garments[it] = _load_px(path)            # (h, w, 4), linha 0 = baixo
        if it in TOPS:
            F = _load_px(os.path.join(WORKIMG, it + "_F.png"))
            w0 = F.shape[1]; band = np.concatenate([F[:, : int(w0 * 0.16)], F[:, int(w0 * 0.84):]], axis=1).reshape(-1, 4)
            band = band[band[:, 3] > 0.6]
            SLEEVE_COLOR[it] = list(np.median(band[:, :3], axis=0)) + [1.0] if len(band) else None
    done = []
    for r in rats:
        rat = bpy.data.objects[r]; arm = bpy.data.objects[r + "_Armature"]
        me = rat.data
        me.calc_loop_triangles()
        uvs = me.uv_layers.active.data
        co = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
        for it in items:
            kind = "top" if it in TOPS else "bottom"
            sl = SLEEVES.get(it) if kind == "top" else None
            faces, _ = _region(rat, arm, kind, it in LONG, sl)
            fset = set(faces)
            dom = _dominant(rat)
            arm_faces = set(f for f in faces if sum(1 for i in me.polygons[f].vertices if (dom[i] or "").startswith(("upperarm", "lowerarm"))) * 2 >= len(me.polygons[f].vertices))
            sleeve_col = SLEEVE_COLOR.get(it)
            tris = [t for t in me.loop_triangles if t.polygon_index in fset]
            if not tris:
                continue
            vid = np.array([t.vertices[:] for t in tris])
            P = co[vid]                                                   # (n, 3, 3)
            x0, x1 = P[..., 0].min(), P[..., 0].max(); z0, z1 = P[..., 2].min(), P[..., 2].max()
            G = garments[it]; gh, gw = G.shape[:2]; half = gw // 2
            out = np.zeros((size, size, 4), dtype=np.float32)
            for t in tris:
                uv = np.array([uvs[l].uv[:] for l in t.loops], dtype=np.float32) * (size - 1)
                p = co[list(t.vertices)]
                back = t.normal.y > 0.0
                ux0, uy0 = np.floor(uv.min(axis=0)).astype(int); ux1, uy1 = np.ceil(uv.max(axis=0)).astype(int)
                ux0 = max(ux0, 0); uy0 = max(uy0, 0); ux1 = min(ux1, size - 1); uy1 = min(uy1, size - 1)
                if ux1 < ux0 or uy1 < uy0 or ux1 - ux0 > 48 or uy1 - uy0 > 48:
                    continue          # triângulo com UV esticada (atravessa o atlas): ignora
                gx, gy = np.meshgrid(np.arange(ux0, ux1 + 1) + 0.5, np.arange(uy0, uy1 + 1) + 0.5)
                a, b, c = uv
                d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
                if abs(d) < 1e-9:
                    continue
                w0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
                w1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
                w2 = 1.0 - w0 - w1
                inside = (w0 >= -0.004) & (w1 >= -0.004) & (w2 >= -0.004)
                if not inside.any():
                    continue
                X = w0 * p[0, 0] + w1 * p[1, 0] + w2 * p[2, 0]
                Z = w0 * p[0, 2] + w1 * p[1, 2] + w2 * p[2, 2]
                u = np.clip((X - x0) / max(x1 - x0, 1e-6), 0, 1); v = np.clip((Z - z0) / max(z1 - z0, 1e-6), 0, 1)
                col = (half + (1.0 - u) * (half - 1)) if back else (u * (half - 1))   # costas espelhadas
                row = v * (gh - 1)
                if t.polygon_index in arm_faces and sleeve_col is not None:
                    s = np.broadcast_to(np.array(sleeve_col, dtype=np.float32), gx.shape + (4,))
                else:
                    s = G[row.astype(int), col.astype(int)]
                yy = (gy[inside] - 0.5).astype(int); xx = (gx[inside] - 0.5).astype(int)
                out[yy, xx] = s[inside]

            im = bpy.data.images.new("T_Cloth_%s_%s" % (it, r), size, size, alpha=True)
            im.pixels = out.ravel()
            im.filepath_raw = os.path.join(TEX, "T_Cloth_%s_%s.png" % (it, r)); im.file_format = "PNG"; im.save()
            bpy.data.images.remove(im)
            done.append((it, r, len(tris), round(float((out[..., 3] > 0.5).mean()), 3)))
    return done

def render_cloth_layers(rats=RATS, items=None):
    """Camadas do menu: a roupa pintada no rato da pose do retrato (mesma câmera de T_M_Rat_<Nome>); onde não há
    roupa o rato vira recorte (holdout), então braços/mãos na frente cobrem a roupa direitinho.
    Abrir antes: open_file(BASE)."""
    items = items or (TOPS + BOTTOMS)
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.6, 0.6, 0.65, 1); bg.inputs[1].default_value = 0.9
    cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam; cd.lens = 70
    sc.render.resolution_x = 768; sc.render.resolution_y = 1024
    n = 0
    for r in rats:
        rat = bpy.data.objects[r]
        for o in sc.objects:
            if o.type == "MESH":
                o.hide_render = o is not rat
        for l in [l for l in sc.objects if l.type == "LIGHT"]:
            bpy.data.objects.remove(l, do_unlink=True)
        tgt = Vector((rat.location.x, 0, 0.37))
        cam.location = tgt + Vector((0.55, -1.55, 0.18)); cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        for nm, loc, en, col, sz in (("K", (0.9, -1.0, 1.1), 60, (1, 0.93, 0.84), 1.0), ("F", (-1.0, -0.8, 0.5), 25, (0.85, 0.9, 1), 1.2), ("R", (-0.3, 1.0, 0.9), 70, (0.85, 0.9, 1), 0.8)):
            d = bpy.data.lights.new(nm, "AREA"); d.energy = en; d.color = col; d.size = sz
            lo = bpy.data.objects.new(nm, d); sc.collection.objects.link(lo); lo.location = tgt + Vector(loc)
            lo.rotation_euler = (tgt - lo.location).to_track_quat("-Z", "Y").to_euler()
        orig = rat.data.materials[0]
        for it in items:
            mat = bpy.data.materials.new("M_Layer_%s_%s" % (it, r)); mat.use_nodes = True
            nt = mat.node_tree
            for x in list(nt.nodes):
                nt.nodes.remove(x)
            out = nt.nodes.new("ShaderNodeOutputMaterial"); bs = nt.nodes.new("ShaderNodeBsdfPrincipled"); ho = nt.nodes.new("ShaderNodeHoldout")
            mx = nt.nodes.new("ShaderNodeMixShader"); tx = nt.nodes.new("ShaderNodeTexImage")
            tx.image = bpy.data.images.load(os.path.join(TEX, "T_Cloth_%s_%s.png" % (it, r)), check_existing=False)
            bs.inputs["Roughness"].default_value = 0.85
            nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
            nt.links.new(tx.outputs["Alpha"], mx.inputs["Fac"])
            nt.links.new(ho.outputs["Holdout"], mx.inputs[1]); nt.links.new(bs.outputs["BSDF"], mx.inputs[2])
            nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
            rat.data.materials[0] = mat
            sc.render.filepath = os.path.join(UI, "T_M_Layer_%s_%s.png" % (it, r))
            bpy.ops.render.render(write_still=True); n += 1
        rat.data.materials[0] = orig
    return n

def preview(rat_name, top=None, bottom=None, out_prefix=None, flatten=0.8):
    """Render de conferência (frente/costas/lado) do rato com as camadas de roupa, como o material do jogo faz:
    pelo -> calça -> blusa e o relevo (normal) do pelo suavizado onde há roupa."""
    import math
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.film_transparent = False; sc.view_settings.view_transform = "Standard"
    if not sc.world:
        sc.world = bpy.data.worlds.new("W")
    rat = bpy.data.objects[rat_name]
    base = rat.data.materials[0]
    mat = base.copy(); mat.name = "M_Preview_" + rat_name
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    cur = bsdf.inputs["Base Color"].links[0].from_socket
    nrm_link = bsdf.inputs["Normal"].links[0] if bsdf.inputs["Normal"].links else None
    alpha_sum = None
    for it in [x for x in (bottom, top) if x]:
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(os.path.join(TEX, "T_Cloth_%s_%s.png" % (it, rat_name)), check_existing=False)
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"
        nt.links.new(tx.outputs["Alpha"], mx.inputs["Factor"]); nt.links.new(cur, mx.inputs[6]); nt.links.new(tx.outputs["Color"], mx.inputs[7])
        cur = mx.outputs[2]
        if alpha_sum is None:
            alpha_sum = tx.outputs["Alpha"]
        else:
            m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MAXIMUM"
            nt.links.new(alpha_sum, m2.inputs[0]); nt.links.new(tx.outputs["Alpha"], m2.inputs[1]); alpha_sum = m2.outputs[0]
    nt.links.new(cur, bsdf.inputs["Base Color"])
    if nrm_link and alpha_sum is not None and flatten > 0:
        nm = nrm_link.from_node
        if nm.type == "NORMAL_MAP":
            inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "MULTIPLY_ADD"
            nt.links.new(alpha_sum, inv.inputs[0]); inv.inputs[1].default_value = -flatten; inv.inputs[2].default_value = 1.0
            nt.links.new(inv.outputs[0], nm.inputs["Strength"])
    rat.data.materials[0] = mat
    cam = bpy.data.objects.get("CPrev")
    if not cam:
        cd = bpy.data.cameras.new("CPrev"); cam = bpy.data.objects.new("CPrev", cd); sc.collection.objects.link(cam)
        for nm_, rot, en in (("KPrev", (0.9, 0.1, -0.4), 3.0), ("FPrev", (1.2, 0.0, 2.6), 1.2)):
            ld = bpy.data.lights.new(nm_, "SUN"); ld.energy = en
            lo = bpy.data.objects.new(nm_, ld); sc.collection.objects.link(lo); lo.rotation_euler = rot
    sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = 0.62
    sc.render.resolution_x = 520; sc.render.resolution_y = 620
    for o in sc.objects:
        if o.type == "MESH":
            o.hide_render = o is not rat
    c = rat.location + Vector((0, 0, 0.3))
    outs = []
    for v, loc, rot in (("F", c + Vector((0, -3, 0)), (math.pi / 2, 0, 0)), ("B", c + Vector((0, 3, 0)), (math.pi / 2, 0, math.pi)),
                        ("S", c + Vector((3, 0, 0)), (math.pi / 2, 0, math.pi / 2))):
        cam.location = loc; cam.rotation_euler = rot
        sc.render.filepath = "%s_%s.png" % (out_prefix, v); bpy.ops.render.render(write_still=True); outs.append(sc.render.filepath)
    rat.data.materials[0] = base
    bpy.data.materials.remove(mat)
    return outs