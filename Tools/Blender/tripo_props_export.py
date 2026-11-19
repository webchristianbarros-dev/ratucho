"""
Ratucho — prepara modelos do Tripo (GLB) como props estáticos do jogo.

- Kit de cozinha: separa as peças soltas, agrupa por contato em móveis, nomeia (SM_KK_*), escala para o
  mundo do jogo (8x o real; balcão = 7,2 m), origem na base central, frente = -Y (Blender) e exporta 1 FBX por móvel.
- Props avulsos: reduz polígonos (decimate) para o orçamento do notebook, ajusta o tamanho e exporta.
- Texturas: limitadas a 2K (perfil de hardware) e salvas como PNG ao lado.

Uso: exec(...); export_kitchen_kit(); export_props()
"""
import bpy, os, math
from mathutils import Vector

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
SRC = os.path.join(ROOT, "Import", "Tripo")
FBX_KIT = os.path.join(ROOT, "Export", "FBX", "Kitchen")
FBX_PROP = os.path.join(ROOT, "Export", "FBX", "Props")
TEX = os.path.join(ROOT, "Textures", "Tripo")
KIT_SCALE = 72.0     # 1 unidade do kit (armário de base ≈ 0,1) -> 7,2 m no jogo

KIT_NAMES = ["DiningTable", "BaseCabinetShelf", "Workbench", "BaseCabinetOpen", "WallShelfHooks", "CornerCabinet",
             "BaseDrawersWide", "WallCabinetLong", "DrawerCabinetOpen", "BreadBox", "LowCounter", "OpenShelf",
             "Pantry", "CounterL", "BrokenCabinet", "BaseCabinetA", "BaseDrawers", "Stove", "BaseCabinetB", "Sink",
             "WallHutch", "GlassCabinet", "WallCabinetA", "WallCabinetB", "WallCabinetNarrow", "WallCabinetOpen", "SpiceRack"]

# props: arquivo -> (nome, altura alvo em metros no jogo, triângulos alvo)
PROPS = {
    "Prop_CheeseCube.glb": ("SM_CheeseCube", 0.45, 12000),
    "Prop_MetalTrashCan.glb": ("SM_TrashCanMetal", 5.6, 14000),
    "Prop_AntiqueBookcase.glb": ("SM_Bookcase", 14.0, 22000),
    "Prop_MilitaryAircraft.glb": ("SM_ToyPlane", 1.6, 16000),
    "Acc_AviatorHelmet.glb": ("SM_AviatorHelmet", 0.2, 6648),
}


def _clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures, bpy.data.cameras, bpy.data.lights):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)


def _bbox(objs):
    cs = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return (Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs))),
            Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs))))


def _limit_textures(prefix, size=2048):
    """Reduz imagens > size e salva em TEX como PNG com nome do asset (para a Unreal importar junto)."""
    os.makedirs(TEX, exist_ok=True)
    for im in list(bpy.data.images):
        if im.size[0] == 0 or im.name == "Render Result":
            continue
        nm = im.name.lower()
        suf = "N" if "normal" in nm else ("RM" if "_rm" in nm else "D")
        part = ""
        if "part_" in nm:
            part = "_P" + nm.split("part_")[1].split("_")[0]
        new = "T_%s%s_%s" % (prefix, part, suf)
        if max(im.size) > size:
            im.scale(min(size, im.size[0]), min(size, im.size[1]))
        im.filepath_raw = os.path.join(TEX, new + ".png"); im.file_format = 'PNG'; im.save(); im.name = new


def _export(objs, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'}, apply_unit_scale=True,
                             apply_scale_options='FBX_SCALE_UNITS', mesh_smooth_type='FACE', axis_forward='-Z', axis_up='Y',
                             path_mode='COPY', embed_textures=False, use_mesh_modifiers=True)


def export_kitchen_kit(glb="Kit_KitchenCabinets.glb"):
    _clear()
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, glb))
    me = next(o for o in bpy.data.objects if o.type == 'MESH')
    bpy.ops.object.select_all(action='DESELECT'); me.select_set(True); bpy.context.view_layer.objects.active = me
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM'); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.data.objects):
        if o is not me:
            bpy.data.objects.remove(o, do_unlink=True)
    _limit_textures("KitchenKit")
    me.data.materials[0].name = "M_KitchenKit"
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.separate(type='LOOSE'); bpy.ops.object.mode_set(mode='OBJECT')
    parts = [o for o in bpy.data.objects if o.type == 'MESH']
    bb = [_bbox([o]) for o in parts]
    n = len(parts); par = list(range(n))
    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    tol = 0.003
    for i in range(n):
        for j in range(i + 1, n):
            a0, a1 = bb[i]; b0, b1 = bb[j]
            if all(a0[k] - tol <= b1[k] and b0[k] - tol <= a1[k] for k in range(3)):
                par[f(i)] = f(j)
    groups = {}
    for i in range(n):
        groups.setdefault(f(i), []).append(i)
    order = sorted(groups.values(), key=lambda idx: (round(min(bb[i][0].y for i in idx), 2), min(bb[i][0].x for i in idx)))
    out = []
    for ci, idx in enumerate(order):
        objs = [parts[i] for i in idx]
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        name = "SM_KK_" + (KIT_NAMES[ci] if ci < len(KIT_NAMES) else "Piece%02d" % ci)
        o.name = name; o.data.name = name
        lo, hi = _bbox([o])
        bpy.context.scene.cursor.location = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
        o.location = (0, 0, 0); o.scale = (KIT_SCALE,) * 3
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        lo, hi = _bbox([o])
        out.append((name, tuple(round(x, 2) for x in (hi - lo)), len(o.data.polygons)))
    for name, _, _ in out:
        o = bpy.data.objects[name]
        for other in bpy.data.objects:
            other.hide_set(other is not o)
        _export([o], os.path.join(FBX_KIT, name + ".fbx"))
    for other in bpy.data.objects:
        other.hide_set(False)
    return out


def export_props(only=None):
    res = []
    for fn, (name, height, tris) in PROPS.items():
        if only and name not in only:
            continue
        _clear()
        bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, fn))
        meshes = [o for o in bpy.data.objects if o.type == 'MESH']
        for o in meshes:
            bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
            bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
        for o in list(bpy.data.objects):
            if o.type != 'MESH':
                bpy.data.objects.remove(o, do_unlink=True)
        bpy.ops.object.select_all(action='DESELECT')
        for o in meshes:
            o.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        if len(meshes) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name
        cur = sum(len(p.vertices) - 2 for p in o.data.polygons)
        if cur > tris * 1.1:
            d = o.modifiers.new("Dec", 'DECIMATE'); d.ratio = tris / cur
            bpy.ops.object.modifier_apply(modifier=d.name)
        lo, hi = _bbox([o])
        k = height / max(hi.z - lo.z, 1e-6)
        bpy.context.scene.cursor.location = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
        o.location = (0, 0, 0); o.scale = (k,) * 3
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.shade_smooth()
        _limit_textures(name.replace("SM_", ""))
        for i, m in enumerate(o.data.materials):
            m.name = "M_%s_%d" % (name.replace("SM_", ""), i)
        _export([o], os.path.join(FBX_PROP, name + ".fbx"))
        lo, hi = _bbox([o])
        res.append((name, cur, sum(len(p.vertices) - 2 for p in o.data.polygons), tuple(round(x, 2) for x in (hi - lo))))
    return res
