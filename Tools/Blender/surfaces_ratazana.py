"""RATAZANA — texturas de superfície da cozinha (numpy, roda no Blender pelo MCP ou em qualquer Python com numpy).

  floor_tiles()  -> T_RZ_FloorTile2_D/_N/_RM.png (2048, 2x2 lajotas esmaltadas: creme e marrom)
                    cor com variação por lajota, manchas, sujeira no rejunte e riscos; normal com bisel da lajota,
                    rejunte afundado e granulado; rugosidade: esmalte brilhante com marcas, rejunte fosco.
  prop_rm()      -> T_RZ_<Peça>_RM.png (1024) para cada móvel/objeto: rugosidade tirada da própria cor e do relevo
                    (frestas mais ásperas, partes gastas mais lisas) e metal nas peças de metal.
                    Antes era uma cor lisa 32x32 (rugosidade 0,7 em tudo).

Canais do RM (M_TripoPBR): G = rugosidade, B = metal.
"""
import os
import numpy as np

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Textures\Ratazana\Kitchen"
RNG = np.random.default_rng(7)

# rugosidade base e metal por peça (o mapa varia em volta disso)
PROPS = {
    # madeira
    "DiningSet": (0.55, 0.0), "Island": (0.5, 0.0), "LowShelf": (0.6, 0.0), "Stool": (0.55, 0.0), "StoolSmall": (0.55, 0.0),
    "WallCabinet": (0.5, 0.0), "WallShelf": (0.62, 0.0), "Crate": (0.72, 0.0), "BarrelCrate": (0.68, 0.0), "DoorWood": (0.55, 0.0),
    "DoorRed": (0.45, 0.0), "FloorWood": (0.5, 0.0),
    # esmaltados / eletrodomésticos
    "Fridge": (0.3, 0.0), "Stove": (0.32, 0.15), "Microwave": (0.3, 0.0), "Toaster": (0.25, 0.6), "Blender": (0.25, 0.0),
    "Hood": (0.3, 0.7), "SinkCounter": (0.35, 0.1),
    # metal
    "PanRail": (0.32, 0.85), "TrashCan": (0.35, 0.8), "Cart": (0.38, 0.5), "PetBowl": (0.28, 0.6),
    # outros
    "PaperBag": (0.85, 0.0), "PlantPot": (0.65, 0.0), "WindowCurtain": (0.72, 0.0), "WindowFlowers": (0.6, 0.0),
    "WindowRound": (0.45, 0.0), "WallTile": (0.22, 0.0), "WallBrick": (0.88, 0.0), "WallPlaster": (0.9, 0.0),
    "FloorChecker": (0.3, 0.0), "FloorTerracotta": (0.7, 0.0),
}


# ---------------------------------------------------------------- utilidades
def _load(path):
    import bpy
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)


def _save(path, rgb, alpha=None):
    import bpy
    h, w = rgb.shape[:2]
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    if alpha is not None:
        px[..., 3] = alpha
    im = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    im.colorspace_settings.name = "Non-Color"          # valores gravados como estão
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = path; im.file_format = "PNG"; im.save()
    bpy.data.images.remove(im)


def _resize(a, w, h):
    H, W = a.shape[:2]
    if (H, W) == (h, w):
        return a
    # média por blocos quando reduz por um fator inteiro; senão vizinho mais próximo
    if H % h == 0 and W % w == 0:
        fy, fx = H // h, W // w
        return a.reshape(h, fy, w, fx, *a.shape[2:]).mean(axis=(1, 3))
    yi = (np.arange(h) * H / h).astype(int); xi = (np.arange(w) * W / w).astype(int)
    return a[yi][:, xi]


def _blur(a, r):
    """Desfoque de caixa repetido (aprox. gaussiano), com borda que dá a volta (textura repetível)."""
    if r < 1:
        return a
    out = a
    for _ in range(3):
        for ax in (0, 1):
            pad = np.concatenate([np.take(out, range(-r, 0), axis=ax), out, np.take(out, range(0, r + 1), axis=ax)], axis=ax)
            c = np.cumsum(pad, axis=ax, dtype=np.float64)
            n = out.shape[ax]
            hi = np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis=ax)
            lo = np.take(c, range(0, n), axis=ax)
            out = ((hi - lo) / (2 * r + 1)).astype(np.float32)
    return out


def _noise(n, scales=((4, 1.0), (16, 0.5), (64, 0.25), (256, 0.12))):
    """Ruído fractal repetível (soma de grades aleatórias suavizadas)."""
    acc = np.zeros((n, n), dtype=np.float32); tot = 0.0
    for cells, amp in scales:
        g = RNG.random((cells, cells)).astype(np.float32)
        up = np.repeat(np.repeat(g, n // cells, axis=0), n // cells, axis=1)
        up = _blur(up, max(1, n // cells // 2))
        acc += up * amp; tot += amp
    acc /= tot
    return (acc - acc.min()) / max(acc.max() - acc.min(), 1e-6)


def _normal_from_height(hgt, strength):
    dx = (np.roll(hgt, -1, axis=1) - np.roll(hgt, 1, axis=1)) * strength
    dy = (np.roll(hgt, -1, axis=0) - np.roll(hgt, 1, axis=0)) * strength
    nz = np.ones_like(hgt)
    l = np.sqrt(dx * dx + dy * dy + nz * nz)
    # convenção da Unreal (DirectX): verde para baixo; linha 0 da imagem do Blender = embaixo
    return np.stack([(-dx / l) * 0.5 + 0.5, (dy / l) * 0.5 + 0.5, (nz / l) * 0.5 + 0.5], axis=-1)


# ---------------------------------------------------------------- piso
def floor_tiles(size=2048):
    n = size
    half = n // 2
    grout = int(n * 0.012)            # ~1,2% da textura (como o rejunte da original)
    yy, xx = np.mgrid[0:n, 0:n]
    lx = (xx % half); ly = (yy % half)
    # distância até a borda da lajota (em px)
    d = np.minimum(np.minimum(lx, half - 1 - lx), np.minimum(ly, half - 1 - ly)).astype(np.float32) - grout / 2
    in_tile = d > 0
    tile_id = (yy // half) * 2 + (xx // half)
    dark = ((yy // half) + (xx // half)) % 2 == 1

    cream = np.array([0.86, 0.72, 0.56], dtype=np.float32)     # creme quente (sRGB)
    brown = np.array([0.33, 0.24, 0.21], dtype=np.float32)     # marrom chocolate
    base = np.where(dark[..., None], brown, cream)
    # variação por lajota (tom e brilho)
    jit = RNG.normal(0, 0.035, (4, 3)).astype(np.float32)
    base = base * (1.0 + jit[tile_id])
    # manchas grandes + granulado fino do esmalte
    mott = _noise(n)
    fine = _noise(n, ((128, 1.0), (512, 0.6)))
    base = base * (0.9 + 0.2 * mott[..., None]) * (0.97 + 0.06 * fine[..., None])
    # pintinhas escuras/claras (argila aparecendo no esmalte)
    speck = RNG.random((n, n)) > 0.9985
    speck = _blur(speck.astype(np.float32), 1) > 0.15
    base = np.where(speck[..., None], base * 0.7, base)
    # sujeira perto do rejunte e nas quinas
    edge = np.clip(1.0 - d / (n * 0.035), 0, 1) ** 2
    grime = edge * (0.55 + 0.45 * mott)
    base = base * (1.0 - 0.28 * grime[..., None]) + np.array([0.12, 0.08, 0.05]) * 0.28 * grime[..., None]
    # riscos finos (mais visíveis nas claras)
    scratch = np.zeros((n, n), dtype=np.float32)
    for _ in range(70):
        x0, y0 = RNG.integers(0, n, 2); ang = RNG.uniform(0, np.pi); ln = RNG.integers(n // 40, n // 10)
        t = np.linspace(0, 1, ln * 2)
        xs = (x0 + np.cos(ang) * t * ln).astype(int) % n; ys = (y0 + np.sin(ang) * t * ln).astype(int) % n
        scratch[ys, xs] = 1.0
    scratch = _blur(scratch, 1)
    base = base * (1.0 + 0.08 * scratch[..., None] * np.where(dark, 1.3, 0.5)[..., None])
    # rejunte: areia acinzentada, granulada e mais escura no fundo
    sand = _noise(n, ((256, 1.0), (1024, 0.8)))
    grout_col = np.array([0.36, 0.31, 0.26], dtype=np.float32) * (0.75 + 0.5 * sand[..., None])
    soft = np.clip(d / 3.0 + 0.5, 0, 1)                  # transição de 3 px
    col = base * soft[..., None] + grout_col * (1 - soft[..., None])

    # altura: lajota com bisel arredondado, superfície levemente ondulada, rejunte afundado e áspero
    bevel = np.clip(d / (n * 0.01), 0, 1)
    bevel = bevel * bevel * (3 - 2 * bevel)
    hgt = 0.6 * bevel + 0.02 * (mott - 0.5) * in_tile + 0.01 * (fine - 0.5) * in_tile + 0.04 * sand * (1 - bevel)
    hgt -= 0.01 * scratch
    nrm = _normal_from_height(hgt.astype(np.float32), strength=n / 64.0)

    # rugosidade: esmalte 0,12-0,3 com marcas (manchas de pano, pegadas), rejunte 0,9
    smudge = _noise(n, ((8, 1.0), (32, 0.7)))
    rough = 0.14 + 0.16 * smudge + 0.1 * grime + 0.08 * scratch
    rough = rough * soft + 0.9 * (1 - soft)
    rm = np.stack([np.ones_like(rough), np.clip(rough, 0, 1), np.zeros_like(rough)], axis=-1)

    _save(os.path.join(ROOT, "T_RZ_FloorTile2_D.png"), col.astype(np.float32))
    _save(os.path.join(ROOT, "T_RZ_FloorTile2_N.png"), nrm.astype(np.float32))
    _save(os.path.join(ROOT, "T_RZ_FloorTile2_RM.png"), rm.astype(np.float32))
    return [os.path.join(ROOT, "T_RZ_FloorTile2_%s.png" % s) for s in ("D", "N", "RM")]


# ---------------------------------------------------------------- móveis
def prop_rm(names=None, size=1024):
    done = []
    for name in (names or PROPS):
        dpath = os.path.join(ROOT, "T_RZ_%s_D.png" % name)
        npath = os.path.join(ROOT, "T_RZ_%s_N.png" % name)
        if not os.path.exists(dpath):
            continue
        base, metal = PROPS[name]
        D = _resize(_load(dpath)[..., :3], size, size)
        lum = D @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
        detail = lum - _blur(lum, 6)                       # alto-relevo da cor: + claro (gasto), - escuro (fresta)
        broad = lum - _blur(lum, 40)
        rough = base - 0.9 * detail - 0.25 * broad
        if os.path.exists(npath):
            N = _resize(_load(npath)[..., :3], size, size)
            nz = N[..., 2] * 2 - 1
            cav = np.clip(1.0 - nz, 0, 1)                  # quanto o relevo inclina: quinas e frestas
            rough += 0.6 * cav
        rough += 0.04 * (_noise(size, ((16, 1.0), (64, 0.5))) - 0.5)
        rough = np.clip(rough, 0.08, 0.97)
        met = np.zeros_like(rough)
        if metal > 0:
            sat = D.max(axis=-1) - D.min(axis=-1)
            greyish = np.clip(1.0 - sat / 0.18, 0, 1) * np.clip((lum - 0.12) / 0.2, 0, 1)
            met = np.clip(metal * greyish, 0, 1)
            rough = rough * (1 - 0.3 * met)
        rm = np.stack([np.ones_like(rough), rough, met], axis=-1)
        out = os.path.join(ROOT, "T_RZ_%s_RM.png" % name)
        _save(out, rm.astype(np.float32))
        done.append((name, round(float(rough.mean()), 2), round(float(met.mean()), 2)))
    return done
