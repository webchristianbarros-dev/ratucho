"""RATAZANA — gato: separa as 6 poses do Personagem_Gato_Poses.glb, vira todas com a cabeça para +X e gera
uma malha estática por pose (SM_Cat_<Pose>) com textura própria. O jogo troca de pose conforme o estado da IA.
Uso: exec(...); open_split()   e numa segunda chamada: exec(...); build_cat()
(abrir o arquivo e continuar na mesma chamada deixa o contexto do Blender inválido)"""
import bpy, os, math
from mathutils import Matrix, Vector

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho"
KIT = os.path.join(ROOT, "Tools", "Blender", "kit_ratazana.py")
SPLIT = os.path.join(ROOT, "SourceArt", "Blender", "Environment", "Gato_Split.blend")
OUT_BLEND = os.path.join(ROOT, "SourceArt", "Blender", "Characters", "Gato_Poses.blend")

# peça da folha -> (pose, textura, triângulos), giro (graus) para a cabeça apontar para +X
POSES = {
    "P00": ("Stand", 2048, 30000), "P01": ("Walk", 2048, 30000), "P03": ("Sit", 1024, 24000),
    "P04": ("Pounce", 2048, 30000), "P05": ("Sleep", 1024, 24000),
}
YAW = {"P00": 90, "P01": 20, "P03": 90, "P04": 65, "P05": 180}
# comprimento do gato andando (sem contar o rabo levantado) ~0,55 m real -> 4,4 m no mundo 8x
CAT_K = 4.4 / 0.395


def open_split():
    bpy.ops.wm.open_mainfile(filepath=SPLIT)


def build_cat():
    g = {"__name__": "kit"}
    exec(compile(open(KIT, encoding="utf-8").read(), KIT, "exec"), g)
    g["FBX"] = os.path.join(ROOT, "SourceArt", "Export", "FBX", "Ratazana", "Cat")
    g["TEX"] = os.path.join(ROOT, "SourceArt", "Textures", "Ratazana", "Cat")
    # (a pose de costas, P02, fica no arquivo mas não é exportada; remover objetos aqui invalida a view layer)
    for pid, yaw in YAW.items():
        o = bpy.data.objects[pid]
        vs = o.data.vertices
        st = max(1, len(vs) // 5000)
        idx = range(0, len(vs), st)
        cx = sum(vs[i].co.x for i in idx) / len(idx); cy = sum(vs[i].co.y for i in idx) / len(idx)
        o.data.transform(Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Translation((-cx, -cy, 0)))
        o["aligned"] = True; o["yaw"] = yaw
    res = g["finish_pieces"](POSES, CAT_K, prefix="SM_Cat_")
    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    return res
