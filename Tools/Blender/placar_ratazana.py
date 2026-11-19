"""RATAZANA — prepara as peças do placar (UI_Kit_Placar) para o HUD: tira o retrato de exemplo e a barra verde
do cartão de vida, para o jogo desenhar o retrato e a vida reais por cima.
Uso: exec(open(...).read()); clean_health()   (depois de render_items com as peças T_P_*)"""
import bpy, os
import numpy as np

UI = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Textures\UI"


def _load(name):
    im = bpy.data.images.load(os.path.join(UI, name + ".png"), check_existing=False)
    w, h = im.size
    return np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1].copy(), w, h  # linha 0 = topo


def _save(px, name):
    h, w = px.shape[:2]
    o = bpy.data.images.new(name, w, h, alpha=True)
    o.pixels = px[::-1].ravel()
    o.filepath_raw = os.path.join(UI, name + ".png"); o.file_format = "PNG"; o.save()
    return o.filepath_raw


def clean_health(cx=240, cy=184, r_in=147, r_edge=160, bar=(556, 161, 914, 226)):
    px, w, h = _load("T_P_Health")
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    R, G, B = px[..., 0], px[..., 1], px[..., 2]
    orange = (R > 0.55) & (R > B * 1.8) & (G > 0.25)
    hole = (d < r_in) | ((d < r_edge) & ~orange)
    # fundo do retrato: azul-petróleo escuro com leve degradê radial (como no exemplo)
    t = np.clip(d / r_edge, 0, 1)[..., None]
    bg = np.array([0.10, 0.22, 0.25]) * (1 - t) + np.array([0.04, 0.09, 0.11]) * t
    px[hole, :3] = bg[hole]
    px[hole, 3] = 1.0
    # barra verde -> trilho escuro (o jogo pinta a vida por cima)
    x0, y0, x1, y1 = bar
    rr = (y1 - y0) / 2.0
    qx = np.clip(xx, x0 + rr, x1 - rr)
    inbar = np.sqrt((xx - qx) ** 2 + (yy - (y0 + y1) / 2.0) ** 2) <= rr + 3.5
    shade = np.clip((yy - y0) / (y1 - y0), 0, 1)[..., None]
    track = np.array([0.08, 0.035, 0.02]) * (1 - shade) + np.array([0.17, 0.08, 0.045]) * shade
    px[inbar, :3] = track[inbar]
    px[inbar, 3] = 1.0
    return _save(px, "T_P_HealthCard")
