"""RATAZANA — colisão de escalada dos móveis sólidos: colunas de caixas (UCX) do chão até o topo de cada ponto.

blender -b -P Tools/Blender/kitchen_collision.py
Lê SourceArt/Blender/Environment/Kitchen/K_<Nome>.blend (malha já na escala do FBX), cria uma grade de colunas na
planta do móvel; cada coluna vira uma caixa do chão até a altura do topo naquele ponto (sem vãos embaixo e sem
beirais), e reexporta SM_K_<Nome>.fbx com as caixas UCX_SM_K_<Nome>_NN (a Unreal usa como colisão simples).
"""
import bpy, bmesh, os, json
import numpy as np
from mathutils import Vector

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
BLEND = os.path.join(ROOT, "Blender", "Environment", "Kitchen")
OUT = os.path.join(ROOT, "Export", "FBX", "Kitchen")
# nome: (colunas em x, colunas em y)
SOLID = {"Fridge": (3, 3), "Stove": (5, 5), "SinkCounter": (8, 4), "Island": (6, 4), "Cart": (5, 3), "Microwave": (4, 3),
         "Hood": (4, 4), "WallCabinet": (6, 3), "WallShelf": (6, 2), "PanRail": (6, 2), "PetBowl": (4, 4), "PlantPot": (4, 4)}


def box(name, mn, mx):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((mn[0] + (v.co.x + 0.5) * (mx[0] - mn[0]), mn[1] + (v.co.y + 0.5) * (mx[1] - mn[1]), mn[2] + (v.co.z + 0.5) * (mx[2] - mn[2])))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def process(name, nx, ny):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "K_%s.blend" % name))
    ob = bpy.data.objects["SM_K_" + name]
    co = np.empty(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    co = (np.array(ob.matrix_world)[:3, :3] @ co.T).T + np.array(ob.matrix_world)[:3, 3]
    mn, mx = co.min(0), co.max(0)
    xs = np.linspace(mn[0], mx[0], nx + 1); ys = np.linspace(mn[1], mx[1], ny + 1)
    boxes = 0
    for i in range(nx):
        for j in range(ny):
            sel = co[(co[:, 0] >= xs[i]) & (co[:, 0] <= xs[i + 1]) & (co[:, 1] >= ys[j]) & (co[:, 1] <= ys[j + 1])]
            if len(sel) < 12:
                continue
            top = np.percentile(sel[:, 2], 99)
            bot = mn[2] if not name in ("Hood", "WallCabinet", "WallShelf", "PanRail") else np.percentile(sel[:, 2], 1)
            if top - bot < 0.01:
                continue
            # caixa justa ao que existe na coluna (não cresce para fora da silhueta)
            x0, x1 = max(xs[i], sel[:, 0].min()), min(xs[i + 1], sel[:, 0].max())
            y0, y1 = max(ys[j], sel[:, 1].min()), min(ys[j + 1], sel[:, 1].max())
            box("UCX_SM_K_%s_%02d" % (name, boxes), (x0, y0, bot), (x1, y1, top))
            # caixa na Unreal (cm; Blender +Y -> Unreal -Y): centro e tamanho
            BOXES.setdefault(name, []).append([round((x0 + x1) / 2 * 100, 2), round(-(y0 + y1) / 2 * 100, 2), round((bot + top) / 2 * 100, 2),
                                              round((x1 - x0) * 100, 2), round((y1 - y0) * 100, 2), round((top - bot) * 100, 2)])
            boxes += 1
    objs = [ob]   # só a malha visível: a colisão vai pelo JSON (o importador da Unreal ignorava os UCX)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SM_K_%s.fbx" % name), use_selection=True, object_types={"MESH"},
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE",
                             axis_forward="-Z", axis_up="Y", path_mode="AUTO", embed_textures=False)
    print("[COL]", name, "caixas", boxes, flush=True)


BOXES = {}
for n, (a, b) in SOLID.items():
    try:
        process(n, a, b)
    except Exception as e:
        import traceback; traceback.print_exc(); print("[COL] FALHOU", n, e)
with open(os.path.join(OUT, "K_collision_boxes.json"), "w") as fh:
    json.dump(BOXES, fh)
print("[COL] json", sum(len(v) for v in BOXES.values()), flush=True)
