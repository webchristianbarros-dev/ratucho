"""RATAZANA — móveis e objetos novos da cozinha (Tripo, SourceArt/Tripo/Kitchen/*.glb) prontos para o jogo.

blender -b -P Tools/Blender/kitchen_props.py -- [Nome ...]
Para cada item: solda as costuras, reduz, UV nova, bake 2K (cor, normal, rugosidade) do modelo de 2M de polígonos,
escala para caber no espaço do móvel antigo (SM_RZ_<Nome>, mesma posição no mapa) e exporta
SourceArt/Export/FBX/Kitchen/SM_K_<Nome>.fbx (origem no centro da base, frente -Y como os antigos).
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
SRC = os.path.join(ROOT, "Tripo", "Kitchen")
OLD = os.path.join(ROOT, "Export", "FBX", "Ratazana", "Kitchen")
OUT = os.path.join(ROOT, "Export", "FBX", "Kitchen")
TEX = os.path.join(ROOT, "Textures", "Kitchen")
BLEND = os.path.join(ROOT, "Blender", "Environment", "Kitchen")
PREV = os.path.join(ROOT, "Concept", "Kitchen_previews")

# nome no jogo: (arquivo, triângulos, textura, escala por "fit" (caixa antiga) ou "height")
ITEMS = {
    "Stool":       ("banco.glb", 5000, 1024),
    "PlantPot":    ("basil plant 3d model.glb", 9000, 1024),
    "Hood":        ("copper kitchen hood 3d model.glb", 6000, 1024),
    "WallCabinet": ("kitchen cabinet 3d model.glb", 16000, 2048),
    "Island":      ("kitchen island 3d model.glb", 16000, 2048),
    "SinkCounter": ("kitchen sink 3d model.glb", 16000, 2048),
    "Cart":        ("kitchen trolley 3d model.glb", 12000, 2048),
    "PanRail":     ("kitchen utensils 3d model.glb", 10000, 1024),
    "PetBowl":     ("pet food bowl 3d model.glb", 5000, 1024),
    "DoorRed":     ("red door 3d model.glb", 6000, 1024),
    "WallShelf":   ("spice rack 3d model.glb", 10000, 1024),
    "Microwave":   ("vintage microwave 3d model.glb", 9000, 1024),
    "Fridge":      ("vintage refrigerator 3d model.glb", 14000, 2048),
    "Stove":       ("vintage stove 3d model.glb", 16000, 2048),
    "WindowRound": ("wooden window 3d model.glb", 7000, 1024),
}
CHEESE = ("cheese wedge 3d model.glb", 7000, 1024)
DINING = {"table": ("wooden stool 3d model.glb", 9000, 2048), "chair": ("cadeira.glb", 7000, 1024)}


def log(*a):
    print("[KIT]", *a, flush=True)


def _bbox_world(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))), \
        Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))


def old_dims(name, fbx=None):
    """Caixa do móvel antigo (m, frente -Y)."""
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx or os.path.join(OLD, "SM_RZ_%s.fbx" % name))
    obs = [o for o in bpy.data.objects if o.type == "MESH"]
    mn, mx = _bbox_world(obs)
    return mn, mx


def load_hi(glb):
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, glb))
    obs = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    hi = obs[0]; hi.parent = None
    bpy.context.view_layer.objects.active = hi; hi.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bm = bmesh.new(); bm.from_mesh(hi.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(hi.data); bm.free()
    # origem no centro da base
    co = np.empty(len(hi.data.vertices) * 3); hi.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    mn, mx = co.min(0), co.max(0)
    hi.data.transform(Matrix.Translation(Vector((-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]))))
    hi.data.update()
    return hi


def make_lo(hi, name, tris):
    lo = hi.copy(); lo.data = hi.data.copy(); bpy.context.scene.collection.objects.link(lo); lo.name = name; lo.data.name = name
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = lo; lo.select_set(True)
    d = lo.modifiers.new("D", "DECIMATE"); d.ratio = min(1.0, tris / len(lo.data.polygons)); d.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="D")
    for p in lo.data.polygons:
        p.use_smooth = True
    while lo.data.uv_layers:
        lo.data.uv_layers.remove(lo.data.uv_layers[0])
    lo.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    return lo


def bake(hi, lo, tag, size):
    """D (sRGB), N (normal tangente) e RM (R=1, G=rugosidade, B=metal) do modelo alto para o baixo."""
    os.makedirs(TEX, exist_ok=True)
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 4
    dim = max(lo.dimensions)
    bk = sc.render.bake; bk.use_selected_to_active = True; bk.cage_extrusion = dim * 0.006; bk.max_ray_distance = dim * 0.02
    bk.margin = 12; bk.target = "IMAGE_TEXTURES"
    hm = hi.data.materials[0]; ht = hm.node_tree
    hb = next(n for n in ht.nodes if n.type == "BSDF_PRINCIPLED"); ho = next(n for n in ht.nodes if n.type == "OUTPUT_MATERIAL")
    base = hb.inputs["Base Color"].links[0].from_socket if hb.inputs["Base Color"].links else None
    rough = hb.inputs["Roughness"].links[0].from_socket if hb.inputs["Roughness"].links else None
    metal = hb.inputs["Metallic"].links[0].from_socket if hb.inputs["Metallic"].links else None
    em = ht.nodes.new("ShaderNodeEmission")
    lm = bpy.data.materials.new("M_K_" + tag); lm.use_nodes = True; lt = lm.node_tree
    img = lt.nodes.new("ShaderNodeTexImage")
    lo.data.materials.clear(); lo.data.materials.append(lm)

    def out(sock):
        for l in list(ho.inputs["Surface"].links):
            ht.links.remove(l)
        ht.links.new(sock, ho.inputs["Surface"])

    def feed(sock, default):
        for l in list(em.inputs["Color"].links):
            ht.links.remove(l)
        if sock is None:
            em.inputs["Color"].default_value = (default, default, default, 1)
        else:
            ht.links.new(sock, em.inputs["Color"])
    ims = {}
    for kind, btype, data in (("D", "EMIT", False), ("N", "NORMAL", True), ("R", "EMIT", True), ("M", "EMIT", True)):
        im = bpy.data.images.new("T_K_%s_%s" % (tag, kind), size, size, alpha=False, float_buffer=data)
        if data:
            im.colorspace_settings.name = "Non-Color"
        img.image = im; lt.nodes.active = img
        if kind == "D":
            if base is None:
                feed(None, 0.7)
            else:
                ht.links.new(base, em.inputs["Color"])
            out(em.outputs[0])
        elif kind == "N":
            out(hb.outputs[0])
        elif kind == "R":
            feed(rough, 0.7); out(em.outputs[0])
        else:
            feed(metal, 0.0); out(em.outputs[0])
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        hi.select_set(True); lo.select_set(True); bpy.context.view_layer.objects.active = lo
        bpy.ops.object.bake(type=btype)
        ims[kind] = im
    R = np.asarray(ims["R"].pixels[:], np.float32).reshape(size, size, 4)
    M = np.asarray(ims["M"].pixels[:], np.float32).reshape(size, size, 4)
    rm = bpy.data.images.new("T_K_%s_RM" % tag, size, size, alpha=False, float_buffer=True); rm.colorspace_settings.name = "Non-Color"
    A = np.zeros_like(R); A[..., 0] = 1.0; A[..., 1] = R[..., 0]; A[..., 2] = M[..., 0]; A[..., 3] = 1.0
    rm.pixels.foreach_set(A.ravel())
    for k in ("R", "M"):
        bpy.data.images.remove(ims.pop(k))
    ims["RM"] = rm
    for kind, im in ims.items():
        p = os.path.join(TEX, "T_K_%s_%s.png" % (tag, kind)); im.filepath_raw = p; im.file_format = "PNG"; im.save(); im.pack()
    lt.nodes.remove(img)
    pb = next(n for n in lt.nodes if n.type == "BSDF_PRINCIPLED")
    td = lt.nodes.new("ShaderNodeTexImage"); td.image = ims["D"]; lt.links.new(td.outputs["Color"], pb.inputs["Base Color"])
    tn = lt.nodes.new("ShaderNodeTexImage"); tn.image = ims["N"]
    nm = lt.nodes.new("ShaderNodeNormalMap"); lt.links.new(tn.outputs["Color"], nm.inputs["Color"]); lt.links.new(nm.outputs["Normal"], pb.inputs["Normal"])
    log("  bake %s ok" % tag)


def fit_scale(lo_dims, old_mn, old_mx):
    od = old_mx - old_mn
    return min(od.x / lo_dims.x, od.y / lo_dims.y, od.z / lo_dims.z)


def export(objs, name):
    os.makedirs(OUT, exist_ok=True)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    p = os.path.join(OUT, "SM_K_%s.fbx" % name)
    bpy.ops.export_scene.fbx(filepath=p, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE", axis_forward="-Z", axis_up="Y",
                             path_mode="AUTO", embed_textures=False)
    log("  FBX", p)


def preview(objs, name):
    os.makedirs(PREV, exist_ok=True)
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    sc.render.resolution_x = sc.render.resolution_y = 512; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.7, 0.7, 0.72, 1)
    L = bpy.data.objects.new("K", bpy.data.lights.new("K", "SUN")); L.data.energy = 3; sc.collection.objects.link(L); L.rotation_euler = (0.9, 0.2, -0.5)
    for o in bpy.context.view_layer.objects:
        if o.type == "MESH":
            o.hide_render = o not in objs
    mn, mx = _bbox_world(objs); C = (mn + mx) / 2; size = max(mx - mn)
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = size * 1.5
    cam.location = C + Vector((1.0, -1.6, 0.8)).normalized() * size * 3
    cam.rotation_euler = (C - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(PREV, "game_%s.png" % name); bpy.ops.render.render(write_still=True)


def process(name):
    if name == "DiningSet":
        return dining()
    glb, tris, size = CHEESE if name == "Gorgonzola" else ITEMS[name]
    old_fbx = os.path.join(ROOT, "Export", "FBX", "Ratazana", "SM_Gorgonzola.fbx") if name == "Gorgonzola" else None
    omn, omx = old_dims(name, old_fbx)
    hi = load_hi(glb)
    lo = make_lo(hi, "SM_K_" + name, tris)
    bake(hi, lo, name, size)
    s = fit_scale(lo.dimensions, omn, omx)
    bpy.data.objects.remove(hi, do_unlink=True)
    lo.data.transform(Matrix.Scale(s, 4))
    log(name, "antigo %s novo %s" % (tuple(round(v, 2) for v in (omx - omn)), tuple(round(v, 2) for v in lo.dimensions)))
    os.makedirs(BLEND, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, "K_%s.blend" % name))
    export([lo], name)
    preview([lo], name)


def dining():
    """Conjunto de jantar: a mesa + 4 cadeiras (2 de cada lado comprido), no espaço do conjunto antigo."""
    omn, omx = old_dims("DiningSet")
    parts = {}
    for tag, (glb, tris, size) in DINING.items():
        hi = load_hi(glb)
        lo = make_lo(hi, "K_Dining_" + tag, tris)
        bake(hi, lo, "Dining_" + tag.capitalize(), size)
        bpy.data.objects.remove(hi, do_unlink=True)
        p = os.path.join(BLEND, "K_Dining_%s.blend" % tag)
        os.makedirs(BLEND, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=p)
        parts[tag] = p
    bpy.ops.wm.read_homefile(use_empty=True)
    objs = {}
    for tag, p in parts.items():
        with bpy.data.libraries.load(p, link=False) as (src, dst):
            dst.objects = ["K_Dining_" + tag]
        o = dst.objects[0]; bpy.context.scene.collection.objects.link(o); objs[tag] = o
    table, chair = objs["table"], objs["chair"]
    # cadeira com o assento um pouco abaixo do tampo: altura da cadeira = 1,35 x altura da mesa
    k = 1.35 * table.dimensions.z / chair.dimensions.z
    chair.data.transform(Matrix.Scale(k, 4))
    tw, td = table.dimensions.x, table.dimensions.y
    cw, cd = chair.dimensions.x, chair.dimensions.y
    chairs = []
    for sx in (-0.25, 0.25):
        for side in (-1, 1):
            c = chair.copy(); c.data = chair.data; bpy.context.scene.collection.objects.link(c)
            c.location = (sx * tw, side * (td / 2 + cd * 0.15), 0)
            c.rotation_euler = (0, 0, 0 if side > 0 else math.pi)   # encosto para fora, frente para a mesa
            chairs.append(c)
    bpy.data.objects.remove(chair, do_unlink=True)
    allo = [table] + chairs
    for o in allo:
        o.select_set(True)
    bpy.context.view_layer.objects.active = table
    bpy.ops.object.make_single_user(object=True, obdata=True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = "SM_K_DiningSet"
    mn, mx = _bbox_world([ob])
    ob.data.transform(Matrix.Translation(Vector((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z))))
    s = fit_scale(ob.dimensions, omn, omx)
    ob.data.transform(Matrix.Scale(s, 4))
    log("DiningSet antigo %s novo %s" % (tuple(round(v, 2) for v in (omx - omn)), tuple(round(v, 2) for v in ob.dimensions)))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, "K_DiningSet.blend"))
    export([ob], "DiningSet")
    preview([ob], "DiningSet")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for n in (argv or list(ITEMS) + ["Gorgonzola", "DiningSet"]):
        try:
            process(n)
        except Exception as e:
            import traceback; traceback.print_exc()
            log("FALHOU", n, e)
