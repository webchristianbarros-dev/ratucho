"""
Comparação objetiva com as imagens de referência: renderiza o rato em T-pose no mesmo
ângulo de cada referência, recorta os dois pelo contorno do personagem, iguala a altura
e monta lado a lado (referência | modelo).

Uso (Blender MCP):
    exec(open(r".../rat_compare.py", encoding="utf-8").read())
    compare_sheet(r"<saida>.png")
"""
import bpy, math, os
import numpy as np
from mathutils import Vector, Matrix

REF_DIR = r"C:\Users\Chris\AppData\Local\Temp\claude\3e78451e6917650a\f0c71ead-9fae-4fe7-bd66-91c1e65d6195\images"
# (arquivo de referência, direção da câmera a partir do rato, recorte manual opcional x0,y0,x1,y1 em px)
REFS = {
    "front": ("13.png", (0.0, -1.0, 0.0), None),
    "side":  ("12.png", (-1.0, 0.0, 0.0), None),
    "back":  ("11.png", (0.0, 1.0, 0.0), None),
    "q34":   ("9.png", (-1.0, -0.42, 0.04), None),
    "face":  ("10.webp", (0.0, -1.0, 0.0), (380, 18, 870, 370)),
}


def _img_np(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, im.channels)
    bpy.data.images.remove(im)
    a = a[::-1]                                   # topo primeiro
    if a.shape[2] == 3:
        a = np.concatenate([a, np.ones((h, w, 1), np.float32)], 2)
    return a


def _bbox_ref(a, pad=6):
    """Contorno do personagem na referência: pixels que diferem do fundo cinza-escuro em degradê."""
    rgb = a[..., :3]
    sat = rgb.max(2) - rgb.min(2)
    lum = rgb.mean(2)
    bg = np.median(np.concatenate([rgb[:, :8].reshape(-1, 3), rgb[:, -8:].reshape(-1, 3)]), 0)
    diff = np.abs(rgb - bg).max(2)
    m = (diff > 0.09) | (sat > 0.08) | (lum > bg.mean() + 0.12)
    m[:40] = False                                # barras de interface no topo de algumas capturas
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        return 0, 0, a.shape[1], a.shape[0]
    x0, x1 = np.percentile(xs, [0.2, 99.8]).astype(int); y0, y1 = np.percentile(ys, [0.2, 99.8]).astype(int)
    return max(0, x0 - pad), max(0, y0 - pad), min(a.shape[1], x1 + pad), min(a.shape[0], y1 + pad)


def _bbox_alpha(a, pad=6):
    ys, xs = np.nonzero(a[..., 3] > 0.05)
    return max(0, xs.min() - pad), max(0, ys.min() - pad), min(a.shape[1], xs.max() + pad), min(a.shape[0], ys.max() + pad)


def _resize_h(a, H):
    h, w = a.shape[:2]; W = max(1, int(round(w * H / h)))
    yi = (np.arange(H) * h / H).astype(int); xi = (np.arange(W) * w / W).astype(int)
    return a[yi][:, xi]


def _over_bg(a, bg=(0.17, 0.17, 0.18)):
    out = a.copy(); al = a[..., 3:4]
    out[..., :3] = a[..., :3] * al + np.array(bg, np.float32) * (1 - al); out[..., 3] = 1
    return out


def tpose(arm, on=True):
    """Braços abertos na horizontal (como as referências). on=False volta ao repouso."""
    bpy.context.view_layer.objects.active = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    bpy.context.view_layer.update()
    if not on:
        return
    for side, s in (("l", 1), ("r", -1)):
        for bn in ("upperarm_", "lowerarm_", "hand_"):
            pb = arm.pose.bones.get(bn + side)
            if not pb:
                continue
            bpy.context.view_layer.update()
            cur = (pb.tail - pb.head).normalized()
            want = Vector((s, -0.05, -0.08 if bn != "hand_" else -0.12)).normalized()
            q = cur.rotation_difference(want)
            M = pb.matrix.copy(); loc = M.translation.copy()
            R = q.to_matrix().to_4x4() @ Matrix(M.to_3x3()).to_4x4()
            R.translation = loc; pb.matrix = R
    bpy.context.view_layer.update()


def render_view(direction, path, res=900, target=None, scale=1.05):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("CmpCam") or bpy.data.objects.new("CmpCam", bpy.data.cameras.new("CmpCam"))
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = scale
    sc.camera = cam; sc.render.resolution_x = res; sc.render.resolution_y = res
    sc.render.film_transparent = True
    tgt = Vector(target or (0, 0, 0.38))
    v = Vector(direction).normalized()
    cam.location = tgt + v * 3.0; cam.rotation_euler = (-v).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    sc.render.film_transparent = False
    return path


def compare_sheet(out_path, views=("front", "side", "q34", "back"), H=640, tmp=None, face_target=(0, -0.05, 0.62)):
    tmp = tmp or os.path.dirname(out_path)
    arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    if arm:
        tpose(arm, True)
    cols = []
    for name in views:
        ref_file, d, crop = REFS[name]
        ra = _img_np(os.path.join(REF_DIR, ref_file))
        if crop:
            x0, y0, x1, y1 = crop
        else:
            x0, y0, x1, y1 = _bbox_ref(ra)
        ra = ra[y0:y1, x0:x1]
        p = os.path.join(tmp, "cmp_%s.png" % name)
        if name == "face":
            # cabeça ocupa ~57% da largura no recorte da referência; mesma proporção aqui
            render_view(d, p, target=face_target, scale=0.33)
            ma = _img_np(p); h, w_ = ma.shape[:2]
            ch = int(w_ * (y1 - y0) / (x1 - x0)); top = max(0, (h - ch) // 2)
            ma = ma[top: top + ch]
        else:
            render_view(d, p)
            ma = _img_np(p); bx = _bbox_alpha(ma); ma = ma[bx[1]:bx[3], bx[0]:bx[2]]
        ra = _resize_h(ra, H); ma = _over_bg(_resize_h(ma, H))
        gap = np.full((H, 8, 4), 0.1, np.float32); gap[..., 3] = 1
        cols.append(np.concatenate([ra, gap, ma, np.full((H, 24, 4), 0.1, np.float32)], 1))
    sheet = np.concatenate(cols, 1)
    h, w = sheet.shape[:2]
    img = bpy.data.images.new("CmpSheet", w, h); img.pixels = sheet[::-1].ravel()
    img.filepath_raw = out_path; img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    if arm:
        tpose(arm, False)
    return out_path
