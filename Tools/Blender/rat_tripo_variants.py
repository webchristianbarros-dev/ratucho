"""
Variantes de cor do rato Tripo recolorindo só o PELO na textura base.

Máscara de pelo = faces de cabeça/orelhas/antebraços/mãos/canelas/pés rasterizadas no UV
  ∩ pixels de cor "de pelo" (pouca saturação, sem rosa da pele, sem olho/preto).
O detalhe (fios, sombras) é preservado: nova cor = cor_alvo × (luminância do pixel / luminância média do pelo).

Uso: exec(...); make_variants()  -> T_RatNeve_D.png, T_RatVovo_D.png (+ máscara de depuração)
"""
import bpy, os, math
import numpy as np
from mathutils import Vector

TEX_DIR = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Textures\Characters\Rat"
FUR_BONES = ("head", "ear_l", "ear_r", "lowerarm_l", "lowerarm_r", "hand_l", "hand_r", "calf_l", "calf_r", "foot_l", "foot_r")

VARIANTS = {
    # alvo (sRGB 0..1) para a luminância média do pelo; grizzle: quanto as áreas claras viram cinza
    "Neve": dict(color=(0.93, 0.9, 0.86), contrast=0.55, grizzle=0.0),
    "Vovo": dict(color=(0.42, 0.3, 0.21), contrast=1.0, grizzle=0.55),
}


def _load_np(path):
    im = bpy.data.images.load(path, check_existing=False); w, h = im.size
    a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4); bpy.data.images.remove(im)
    return a


def _save_np(a, path, name):
    h, w = a.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=True); im.pixels = a.ravel()
    im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)


def fur_region_mask(body, size):
    """Rasteriza no UV as faces cujo osso dominante é de pelo (cabeça, membros)."""
    H = W = size
    m = np.zeros((H, W), np.float32)
    me = body.data; uv = me.uv_layers.active.data
    gname = {g.index: g.name for g in body.vertex_groups}
    def dom(vi):
        gs = me.vertices[vi].groups
        if not gs: return ""
        g = max(gs, key=lambda x: x.weight); return gname.get(g.group, "")
    me.calc_loop_triangles()
    vdom = [dom(v.index) for v in me.vertices]
    # antebraço: só a parte longe do punho dobrado da manga (o punho da camisa é creme, parecido com pelo)
    arm = body.parent
    elbows = []
    if arm:
        for s in ("l", "r"):
            b = arm.data.bones.get("lowerarm_" + s)
            if b:
                elbows.append((arm.matrix_world @ b.head_local, (b.tail_local - b.head_local).length))
    for t in me.loop_triangles:
        ds = [vdom[i] for i in t.vertices]
        if not all(d in FUR_BONES for d in ds):
            continue
        if any(d.startswith("lowerarm") for d in ds) and elbows:
            c = sum((me.vertices[i].co for i in t.vertices), Vector()) / 3
            if any((c - e).length < L * 0.42 for e, L in elbows):
                continue
        P = np.array([[uv[li].uv[0] * W, uv[li].uv[1] * H] for li in t.loops], np.float32)
        x0, y0 = np.floor(P.min(0)).astype(int); x1, y1 = np.ceil(P.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
        if x1 < x0 or y1 < y0: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = P
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-9: continue
        l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
        l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
        l3 = 1 - l1 - l2
        ins = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
        m[y0:y1 + 1, x0:x1 + 1] = np.maximum(m[y0:y1 + 1, x0:x1 + 1], ins.astype(np.float32))
    return m


def _blur(m, r=2):
    out = m.copy()
    for _ in range(r):
        out = (out + np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) / 5.0
    return out


def make_variants(body_name="SK_Rat_Pip", base="T_RatPip_D.png"):
    body = bpy.data.objects[body_name]
    a = _load_np(os.path.join(TEX_DIR, base)); H, W = a.shape[:2]
    region = fur_region_mask(body, W)                       # linhas do array = v de baixo para cima (como pixels do Blender)
    rgb = a[..., :3]
    mx = rgb.max(2); mn = rgb.min(2); sat = (mx - mn) / np.maximum(mx, 1e-4)
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    pink = (rgb[..., 0] - rgb[..., 1]) > 0.19                # pele/orelha interna/nariz (pelo tem r-g ≈ 0,11)
    colour_ok = (sat < 0.52) & (lum > 0.16) & ~pink
    # dilata a região (cobre bordas/margens das ilhas de UV e buracos de triângulos minúsculos)
    reg = region.copy()
    for _ in range(4):
        reg = np.maximum.reduce([reg, np.roll(reg, 1, 0), np.roll(reg, -1, 0), np.roll(reg, 1, 1), np.roll(reg, -1, 1)])
    ok = colour_ok.astype(np.float32)
    # fecha buracos na máscara de cor dentro da região (fios escuros/claros isolados)
    for _ in range(2):
        ok = np.maximum.reduce([ok, np.roll(ok, 1, 0), np.roll(ok, -1, 0), np.roll(ok, 1, 1), np.roll(ok, -1, 1)])
    ok = ok * (~pink).astype(np.float32)
    mask = _blur(reg * ok, 1)
    fur_lum = float(np.median(lum[mask > 0.9])) if (mask > 0.9).any() else 0.6
    _save_np(np.dstack([mask, mask, mask, np.ones_like(mask)]), os.path.join(TEX_DIR, "_debug_fur_mask.png"), "dbg")
    outs = {}
    for var, cfg in VARIANTS.items():
        tgt = np.array(cfg["color"], np.float32)
        rel = lum / max(fur_lum, 1e-3)
        rel = 1.0 + (rel - 1.0) * cfg["contrast"]           # menos contraste no branco (pelo claro uniforme)
        new = np.clip(tgt[None, None, :] * rel[..., None], 0, 1)
        if cfg["grizzle"] > 0:
            # áreas claras do pelo (focinho, halo dos olhos, sobrancelhas) ficam grisalhas; + fios claros espalhados
            light = np.clip((rel - 1.15) / 0.35, 0, 1)[..., None]
            grey = np.full_like(new, 0.0) + (lum[..., None] * 1.05)
            new = new * (1 - light * cfg["grizzle"]) + grey * light * cfg["grizzle"]
            rng = np.random.default_rng(7)
            speck = (rng.random((H, W)) > 0.985).astype(np.float32)
            speck = _blur(speck, 1) * 3.0
            new = np.clip(new + speck[..., None] * 0.18, 0, 1)
        out = a.copy()
        out[..., :3] = rgb * (1 - mask[..., None]) + new * mask[..., None]
        path = os.path.join(TEX_DIR, "T_Rat%s_D.png" % var)
        _save_np(out, path, "T_Rat%s_D" % var); outs[var] = path
    return outs, fur_lum
