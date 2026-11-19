"""Retratos do HUD: renderiza o rosto do rato Tripo (Pip, Neve, Vovô) e recorta em círculo com alfa.

Uso (Blender com o MCP): exec(open(<este arquivo>).read()); render_portraits()
Saída: SourceArt/Textures/UI/T_Portrait_<Var>.png (512x512, fundo transparente fora do rato e fora do círculo).
"""
import os
import bpy
import numpy as np
from mathutils import Vector

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho"
BLEND = os.path.join(ROOT, "SourceArt", "Blender", "Characters", "Rat_Pip_Tripo.blend")
TEX = os.path.join(ROOT, "SourceArt", "Textures", "Characters", "Rat")
OUT = os.path.join(ROOT, "SourceArt", "Textures", "UI")
VARIANTS = ("Pip", "Neve", "Vovo")


def _base_image_nodes():
    """Nós de imagem ligados à Base Color dos materiais do rato."""
    out = []
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                link = n.inputs["Base Color"].links
                if link and link[0].from_node.type == "TEX_IMAGE":
                    out.append(link[0].from_node)
    return out


def _setup_scene(res):
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    if sc.world is None:
        sc.world = bpy.data.worlds.new("PortraitWorld")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.55, 0.55, 0.6, 1)
    bg.inputs[1].default_value = 0.6
    return sc


def _head_point():
    arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    if arm and "head" in arm.data.bones:
        b = arm.data.bones["head"]
        return arm.matrix_world @ b.head_local.lerp(b.tail_local, 0.35)
    mesh = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    zs = [ (mesh.matrix_world @ v.co).z for v in mesh.data.vertices ]
    return Vector((0, 0, max(zs) * 0.85))


def _light(name, kind, loc, energy, color, size=0.3):
    d = bpy.data.lights.new(name, kind)
    d.energy = energy
    d.color = color
    if kind == "AREA":
        d.size = size
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    return o


def _aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def render_portraits(res=512):
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    os.makedirs(OUT, exist_ok=True)
    sc = _setup_scene(res)
    head = _head_point()
    # câmera 3/4 frente (frente do rato = -Y), levemente acima, lente longa (retrato)
    cam_d = bpy.data.cameras.new("PortraitCam")
    cam_d.lens = 85
    cam = bpy.data.objects.new("PortraitCam", cam_d)
    sc.collection.objects.link(cam)
    target = head + Vector((0, 0, 0.025))
    cam.location = target + Vector((0.2, -0.8, 0.09))
    _aim(cam, target)
    sc.camera = cam
    cam_d.dof.use_dof = False
    # luz de estúdio: chave quente, recorte frio, preenchimento
    _light("PKey", "AREA", target + Vector((0.45, -0.5, 0.45)), 42, (1.0, 0.92, 0.82), 0.5)
    _light("PFill", "AREA", target + Vector((-0.55, -0.35, 0.1)), 22, (0.85, 0.9, 1.0), 0.6)
    _light("PRim", "AREA", target + Vector((-0.2, 0.55, 0.35)), 70, (0.8, 0.88, 1.0), 0.4)
    for o in list(bpy.data.objects):
        if o.type == "LIGHT" and o.name not in ("PKey", "PFill", "PRim"):
            o.hide_render = True

    nodes = _base_image_nodes()
    orig = {n.name: n.image for n in nodes}
    paths = []
    for v in VARIANTS:
        img_path = os.path.join(TEX, "T_Rat%s_D.png" % v)
        img = bpy.data.images.load(img_path, check_existing=True)
        img.reload()
        for n in nodes:
            if orig.get(n.name) and "Rat" in (orig[n.name].name or ""):
                n.image = img
            elif orig.get(n.name) is not None:
                n.image = img if len(nodes) == 1 else n.image
        raw = os.path.join(OUT, "_raw_%s.png" % v)
        sc.render.filepath = raw
        bpy.ops.render.render(write_still=True)
        paths.append(_circle_crop(raw, os.path.join(OUT, "T_Portrait_%s.png" % v)))
        os.remove(raw)
    return paths


def _circle_crop(src, dst):
    im = bpy.data.images.load(src)
    w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt((xx - w / 2 + 0.5) ** 2 + (yy - h / 2 + 0.5) ** 2) / (w / 2)
    mask = np.clip((0.985 - r) / 0.02, 0, 1)
    px[..., 3] *= mask
    out = bpy.data.images.new("portrait_out", w, h, alpha=True)
    out.pixels = px.ravel()
    out.filepath_raw = dst
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(im)
    bpy.data.images.remove(out)
    return dst


# ---------------------------------------------------------------------------
# Logo "RATUCHO" (texto 3D amarelo-queijo, contorno marrom, fatia de queijo)
def _mat(name, color, emission=0.0, rough=0.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if emission > 0:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emission
    return m


def _text(body, font, extrude, offset, mat, z):
    cu = bpy.data.curves.new("T", "FONT")
    cu.body = body
    cu.font = font
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = extrude
    cu.bevel_depth = 0.02
    cu.offset = offset
    cu.space_character = 0.92
    o = bpy.data.objects.new("T", cu)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = (1.5708, 0, 0)
    o.location = (0, z, 0)
    o.data.materials.append(mat)
    return o


def render_logo(path=None, w=1024, h=340):
    path = path or os.path.join(OUT, "T_Logo_Ratucho.png")
    bpy.ops.wm.read_homefile(use_empty=True)
    sc = _setup_scene(w)
    sc.render.resolution_x, sc.render.resolution_y = w, h
    font_path = r"C:\Windows\Fonts\ariblk.ttf"
    font = bpy.data.fonts.load(font_path) if os.path.exists(font_path) else bpy.data.fonts.load("<builtin>")
    yellow = _mat("Cheese", (1.0, 0.72, 0.08), emission=0.25, rough=0.35)
    orange = _mat("CheeseEdge", (0.85, 0.36, 0.02), rough=0.5)
    brown = _mat("Outline", (0.08, 0.035, 0.01), rough=0.7)
    _text("RATUCHO", font, 0.06, 0.0, yellow, 0.0)
    side = _text("RATUCHO", font, 0.12, 0.012, orange, 0.06)
    _text("RATUCHO", font, 0.14, 0.085, brown, 0.16)
    # fatia de queijo (cunha) em cima do "R"
    import bmesh
    def _obj(name, fill, loc, rot, scale, mat):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        fill(bm)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(name, me)
        sc.collection.objects.link(o)
        o.location, o.rotation_euler, o.scale = loc, rot, scale
        me.materials.append(mat)
        for p in me.polygons:
            p.use_smooth = False
        return o
    _obj("Wedge", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=3, radius1=0.42, radius2=0.42, depth=0.22),
         (-1.62, -0.32, 0.43), (1.05, 0.25, 0.75), (0.8, 0.55, 0.75), yellow)
    for i, (dx, dz, r) in enumerate(()):
        _obj("Hole%d" % i, lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=1.0),
             (-1.62 + dx, -0.5, 0.43 + dz), (0, 0, 0), (r, r, r), orange)
    # câmera ortográfica frontal
    cam_d = bpy.data.cameras.new("LogoCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 4.35
    cam = bpy.data.objects.new("LogoCam", cam_d)
    sc.collection.objects.link(cam)
    cam.location = (0.0, -10, 0.1)
    cam.rotation_euler = (1.5708, 0, 0)
    sc.camera = cam
    _light("LKey", "AREA", (-2.5, -4, 3), 900, (1, 0.95, 0.85), 3)
    _light("LFill", "AREA", (3, -4, -1), 300, (0.9, 0.93, 1), 3)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def render_portraits_ratazana(res=512):
    """Retratos dos personagens próprios (Ratazana_Base.blend). Saída no nome do enum: Pip=Pedrinho, Neve=Nina, Vovo=Juno."""
    base = os.path.join(ROOT, "SourceArt", "Blender", "Characters", "Ratazana_Base.blend")
    bpy.ops.wm.open_mainfile(filepath=base)
    os.makedirs(OUT, exist_ok=True)
    sc = _setup_scene(res)
    cam_d = bpy.data.cameras.new("PortraitCam"); cam_d.lens = 85
    cam = bpy.data.objects.new("PortraitCam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    out = []
    for name, enum in (("Pedrinho", "Pip"), ("Nina", "Neve"), ("Juno", "Vovo")):
        o = bpy.data.objects[name]
        for m in sc.objects:
            if m.type == "MESH":
                m.hide_render = m is not o
        x = o.location.x
        target = Vector((x, -0.06, 0.585))
        cam.location = target + Vector((0.25, -1.4, 0.1))
        _aim(cam, target)
        for l in [l for l in sc.objects if l.type == "LIGHT"]:
            bpy.data.objects.remove(l, do_unlink=True)
        _light("PKey", "AREA", target + Vector((0.45, -0.5, 0.45)), 16, (1.0, 0.92, 0.82), 0.5)
        _light("PFill", "AREA", target + Vector((-0.55, -0.35, 0.1)), 9, (0.85, 0.9, 1.0), 0.6)
        _light("PRim", "AREA", target + Vector((-0.2, 0.55, 0.35)), 26, (0.8, 0.88, 1.0), 0.4)
        raw = os.path.join(OUT, "_raw_%s.png" % enum)
        sc.render.filepath = raw
        bpy.ops.render.render(write_still=True)
        out.append(_circle_crop(raw, os.path.join(OUT, "T_Portrait_%s.png" % enum)))
        os.remove(raw)
    return out
