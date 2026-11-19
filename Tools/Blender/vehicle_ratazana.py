"""RATAZANA — veículos: as 4 peças do Veiculos_4.glb viram SM_Veh_<Nome> (frente em +X, origem no centro da base).
São brinquedos do tamanho do rato (rato = 0,75 m no mundo 8x).
Uso: exec(...); open_split()   e numa segunda chamada: exec(...); build_vehicles()"""
import bpy, os, math
from mathutils import Matrix

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho"
KIT = os.path.join(ROOT, "Tools", "Blender", "kit_ratazana.py")
SPLIT = os.path.join(ROOT, "SourceArt", "Blender", "Environment", "Veiculos_Split.blend")
OUT_BLEND = os.path.join(ROOT, "SourceArt", "Blender", "Vehicles", "Veiculos.blend")

# peça -> (nome, textura, triângulos, giro para a frente ficar em +X, comprimento final em metros)
VEH = {
    "P01": ("Skate", 2048, 20000, 0, 2.2),
    "P00": ("Scooter", 2048, 20000, 180, 2.4),
    "P02": ("YogurtCart", 2048, 22000, 0, 1.9),
    "P03": ("CanCar", 2048, 22000, 180, 2.1),
}


def open_split():
    bpy.ops.wm.open_mainfile(filepath=SPLIT)


def build_vehicles():
    g = {"__name__": "kit"}
    exec(compile(open(KIT, encoding="utf-8").read(), KIT, "exec"), g)
    g["FBX"] = os.path.join(ROOT, "SourceArt", "Export", "FBX", "Ratazana", "Vehicles")
    g["TEX"] = os.path.join(ROOT, "SourceArt", "Textures", "Ratazana", "Vehicles")
    res = []
    for pid, (name, tex, tris, yaw, length) in VEH.items():
        o = bpy.data.objects[pid]
        if not o.get("aligned"):
            vs = o.data.vertices
            st = max(1, len(vs) // 5000)
            idx = range(0, len(vs), st)
            cx = sum(vs[i].co.x for i in idx) / len(idx); cy = sum(vs[i].co.y for i in idx) / len(idx)
            o.data.transform(Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Translation((-cx, -cy, 0)))
            o["aligned"] = True; o["yaw"] = yaw
        xs = [v.co.x for v in o.data.vertices]
        k = length / (max(xs) - min(xs))
        res += g["finish_pieces"]({pid: (name, tex, tris)}, k, prefix="SM_Veh_")
    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    return res
