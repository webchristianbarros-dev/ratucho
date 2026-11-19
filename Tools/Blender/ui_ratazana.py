"""RATAZANA — renderiza as peças do kit de interface do jogo (UI_Kit_Jogo.glb) como imagens 2D com fundo transparente.
Uso: exec(open(...).read()); render_ui()   (precisa de SourceArt/Blender/Environment/UIJogo_Split.blend)"""
import bpy, os
import numpy as np
from mathutils import Vector

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
OUT = os.path.join(ROOT, "Textures", "UI")
SPLIT = os.path.join(ROOT, "Blender", "Environment", "UIJogo_Split.blend")

# nome -> (peças, recorte em z como fração da peça (de, até) ou None, largura em px)
ITEMS = {
    "T_UI_TimerWood": (["P00"], (0.5, 1.0), 1024),
    "T_UI_TimerMetal": (["P00"], (0.0, 0.5), 1024),
    "T_UI_CheesePlateWood": (["P01"], None, 1024),
    "T_UI_CheesePlateMetal": (["P04"], None, 1024),
    "T_UI_PlayersWood": (["P02"], None, 768),
    "T_UI_PlayersMetal": (["P03"], None, 768),
    "T_UI_Pin": (["P05", "P08"], None, 384),
    "T_UI_Cheese": (["P07"], None, 256),
    "T_UI_Arrow": (["P10"], None, 256),
    "T_UI_Radar": (["P06"], None, 768),
}


def _bounds(objs):
    mn = Vector((9, 9, 9)); mx = Vector((-9, -9, -9))
    for o in objs:
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            mn = Vector(map(min, mn, p)); mx = Vector(map(max, mx, p))
    return mn, mx


def render_ui():
    bpy.ops.wm.open_mainfile(filepath=SPLIT)
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.75, 0.74, 0.72, 1); bg.inputs[1].default_value = 1.1
    cd = bpy.data.cameras.new("UICam"); cam = bpy.data.objects.new("UICam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cd.type = "ORTHO"
    for nm, ty, en, rot in (("UIKey", "SUN", 2.2, (1.0, 0.15, -0.35)), ("UIFill", "SUN", 0.7, (1.3, -0.3, 0.6))):
        ld = bpy.data.lights.new(nm, ty); ld.energy = en
        lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.rotation_euler = rot
    os.makedirs(OUT, exist_ok=True)
    out = []
    for name, (pieces, zcut, width) in ITEMS.items():
        objs = [bpy.data.objects[p] for p in pieces if p in bpy.data.objects]
        for o in sc.objects:
            if o.type == "MESH":
                o.hide_render = o not in objs
        mn, mx = _bounds(objs)
        if zcut:
            z0 = mn.z + (mx.z - mn.z) * zcut[0]; z1 = mn.z + (mx.z - mn.z) * zcut[1]
            mn = Vector((mn.x, mn.y, z0)); mx = Vector((mx.x, mx.y, z1))
        W = (mx.x - mn.x) * 1.04; H = (mx.z - mn.z) * 1.04
        c = (mn + mx) / 2
        sc.render.resolution_x = width; sc.render.resolution_y = max(16, int(width * H / W))
        cd.ortho_scale = max(W, H)
        cam.location = Vector((c.x, mn.y - 2.0, c.z)); cam.rotation_euler = (1.5708, 0, 0)
        p = os.path.join(OUT, name + ".png")
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        out.append((name, sc.render.resolution_x, sc.render.resolution_y))
    return out


def radar_frame(inner=0.78):
    """Do radar, guarda só a moldura de madeira (miolo transparente) -> T_UI_MapFrame.png"""
    src = os.path.join(OUT, "T_UI_Radar.png")
    im = bpy.data.images.load(src, check_existing=False)
    w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt((xx - w / 2 + 0.5) ** 2 + (yy - h / 2 + 0.5) ** 2) / (min(w, h) / 2)
    px[..., 3] *= np.clip((r - inner) / 0.015, 0, 1)
    o = bpy.data.images.new("T_UI_MapFrame", w, h, alpha=True)
    o.pixels = px.ravel(); o.filepath_raw = os.path.join(OUT, "T_UI_MapFrame.png"); o.file_format = "PNG"; o.save()
    return o.filepath_raw


MENU_ITEMS = {
    # nome: (peças, (x0,x1) fração ou None, (z0,z1) fração ou None, largura px)
    "T_M_FramePortrait": (["P00"], None, None, 512),
    "T_M_Pedestal": (["P02"], (0.0, 0.44), (0.0, 0.62), 1024),
    "T_M_Grid": (["P02"], (0.47, 1.0), None, 1024),
    "T_M_Banner": (["P04"], None, None, 384),
    "T_M_PlankPaw": (["P05"], None, None, 768),
    "T_M_IconShirt": (["P06"], None, None, 256), "T_M_IconHat": (["P07"], None, None, 256),
    "T_M_IconGlasses": (["P08"], None, None, 256), "T_M_IconBag": (["P09"], None, None, 256),
    "T_M_IconCheese": (["P10"], None, None, 256), "T_M_IconGun": (["P11"], None, None, 256),
    "T_M_PlankInset": (["P12"], None, None, 768),
    "T_M_PlankCheese": (["P13"], None, None, 768),
    "T_M_Board": (["P15"], None, None, 1024),
    "T_M_Plank": (["P16"], None, None, 768),
    "T_M_PlankSmall": (["P17"], None, None, 384),
    "T_M_PlateInset": (["P19"], None, None, 768),
    "T_M_CheesePlate": (["P20"], None, None, 768),
    "T_M_Check": (["P21"], None, None, 256), "T_M_Cross": (["P22"], None, None, 256),
}


def render_items(split_blend, items):
    bpy.ops.wm.open_mainfile(filepath=split_blend)
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.75, 0.74, 0.72, 1); bg.inputs[1].default_value = 1.1
    cd = bpy.data.cameras.new("UICam"); cam = bpy.data.objects.new("UICam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cd.type = "ORTHO"
    for nm, en, rot in (("UIKey", 2.2, (1.0, 0.15, -0.35)), ("UIFill", 0.7, (1.3, -0.3, 0.6))):
        ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en
        lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.rotation_euler = rot
    out = []
    for name, (pieces, xcut, zcut, width) in items.items():
        objs = [bpy.data.objects[p] for p in pieces if p in bpy.data.objects]
        for o in sc.objects:
            if o.type == "MESH":
                o.hide_render = o not in objs
        mn, mx = _bounds(objs)
        if xcut:
            x0 = mn.x + (mx.x - mn.x) * xcut[0]; x1 = mn.x + (mx.x - mn.x) * xcut[1]; mn.x, mx.x = x0, x1
        if zcut:
            z0 = mn.z + (mx.z - mn.z) * zcut[0]; z1 = mn.z + (mx.z - mn.z) * zcut[1]; mn.z, mx.z = z0, z1
        W = (mx.x - mn.x) * 1.03; H = (mx.z - mn.z) * 1.03
        c = (mn + mx) / 2
        sc.render.resolution_x = width; sc.render.resolution_y = max(16, int(width * H / W))
        cd.ortho_scale = max(W, H)
        cam.location = Vector((c.x, mn.y - 2.0, c.z)); cam.rotation_euler = (1.5708, 0, 0)
        p = os.path.join(OUT, name + ".png"); sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        out.append((name, sc.render.resolution_x, sc.render.resolution_y))
    return out
