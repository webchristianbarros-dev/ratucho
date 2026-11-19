"""
Ratucho — monta a cozinha com o kit de móveis do Tripo (SM_KK_*) e os props.

- Faz backup do mapa atual em /Game/Ratucho/Maps/Test/L_Cozinha_Greybox (uma vez).
- Regera /Game/Ratucho/Maps/Levels/L_Cozinha: sala 36 x 28 m, pé-direito 22 m, janela com céu,
  móveis encostados nas 4 paredes + mesa e ilha no centro, escaladas, rampa, spawns e locais do queijo.
- Os móveis têm colisão = malha (rato anda em cima e entra nos armários abertos).

Escala do mundo: 8x a real (bancada 7,2 m; rato 0,75 m). Unidades em cm. Frente dos móveis = +Y local.
Uso: UnrealEditor-Cmd.exe Ratucho.uproject -run=pythonscript -script="Tools/Unreal/build_kitchen_tripo.py"
"""
import math
import unreal

LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
EAL = unreal.EditorAssetLibrary
ATOOLS = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary

MAP = "/Game/Ratucho/Maps/Levels/L_Cozinha"
BACKUP = "/Game/Ratucho/Maps/Test/L_Cozinha_Greybox"
KIT = "/Game/Ratucho/Assets/Kitchen/"
PROPS = "/Game/Ratucho/Assets/Props/"
INST = "/Game/Ratucho/Materials/Instances/"
CUBE = unreal.load_asset("/Engine/BasicShapes/Cube.Cube")

RX, RY, RH = 1800.0, 1400.0, 2200.0       # meia-largura X, meia-largura Y, altura da sala


def log(m):
    unreal.log("[RatuchoKitchen] " + m)


def rgb(r, g, b):
    return unreal.Color(r=r, g=g, b=b, a=255)


def mat(name):
    return unreal.load_asset(INST + name)


def solid_mi(name, color, emissive=0.0, rough=0.6):
    path = INST + name
    master = unreal.load_asset("/Game/Ratucho/Materials/Master/M_RatSolid")
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else \
        ATOOLS.create_asset(name, INST.rstrip("/"), unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master)
    MEL.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*color, 1.0))
    MEL.set_material_instance_scalar_parameter_value(mi, "Emissive", emissive)
    MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
    EAL.save_loaded_asset(mi)
    return mi


# ---------------------------------------------------------------------------
def box(label, center, size, material, rot=(0, 0, 0), folder="Room", collision=True):
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*center), unreal.Rotator(*rot))
    a.set_actor_label(label); a.set_folder_path(folder)
    a.set_actor_scale3d(unreal.Vector(size[0] / 100.0, size[1] / 100.0, size[2] / 100.0))
    c = a.static_mesh_component; c.set_static_mesh(CUBE); c.set_material(0, material)
    if not collision:
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    return a


# Cores de tinta por móvel (a madeira e o desgaste ficam; só a parte pintada muda) — cozinha de fazenda colorida.
PAINTS = {
    "Sage": (0.36, 0.5, 0.4), "Cream": (0.86, 0.78, 0.6), "Blue": (0.24, 0.38, 0.56), "Mustard": (0.86, 0.62, 0.2),
    "Mint": (0.5, 0.74, 0.66), "Brick": (0.62, 0.24, 0.18), "Walnut": (0.42, 0.25, 0.14), "Enamel": (0.93, 0.9, 0.84),
}
KIT_PAINT = {
    "SM_KK_Pantry": "Blue", "SM_KK_Stove": "Enamel", "SM_KK_Sink": "Sage", "SM_KK_BaseDrawers": "Sage",
    "SM_KK_WallCabinetA": "Cream", "SM_KK_WallCabinetB": "Cream", "SM_KK_GlassCabinet": "Mustard",
    "SM_KK_LowCounter": "Brick", "SM_KK_DrawerCabinetOpen": "Mint", "SM_KK_BaseCabinetOpen": "Mustard",
    "SM_KK_BaseCabinetB": "Blue", "SM_KK_WallCabinetLong": "Sage", "SM_KK_WallHutch": "Brick",
    "SM_KK_DiningTable": "Walnut", "SM_KK_Workbench": "Walnut", "SM_KK_OpenShelf": "Cream",
    "SM_KK_WallShelfHooks": "Walnut", "SM_KK_BreadBox": "Walnut", "SM_KK_SpiceRack": "Walnut",
}
PAINT_MIS = {}


def ensure_paints():
    parent = unreal.load_asset("/Game/Ratucho/Materials/Master/M_TripoPaint2")
    kit_tex = unreal.load_asset("/Game/Ratucho/Assets/Textures/Tripo/T_KitchenKit_D")
    for k, c in PAINTS.items():
        name = "MI_KK_" + k; path = "/Game/Ratucho/Materials/Tripo/" + name
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else \
            ATOOLS.create_asset(name, "/Game/Ratucho/Materials/Tripo", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        MEL.set_material_instance_texture_parameter_value(mi, "BaseColor", kit_tex)
        MEL.set_material_instance_vector_parameter_value(mi, "PaintColor", unreal.LinearColor(*c, 1.0))
        MEL.set_material_instance_scalar_parameter_value(mi, "PaintAmount", 0.92)
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", 0.62)
        EAL.save_loaded_asset(mi)
        PAINT_MIS[k] = mi


def import_polyhaven():
    """Texturas CC0 do Poly Haven (piso xadrez, reboco, madeira) -> instâncias do material de mundo (projeção sem UV)."""
    import os
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "SourceArt", "Textures", "PolyHaven"))
    dst = "/Game/Ratucho/Assets/Textures/PolyHaven"
    tasks = []
    for pid in ("floor_tiles_06", "painted_plaster_wall", "oak_wood_planks"):
        for suf in ("D", "N"):
            f = os.path.join(root, pid, "T_PH_%s_%s.jpg" % (pid, suf))
            if os.path.exists(f) and not EAL.does_asset_exist("%s/T_PH_%s_%s" % (dst, pid, suf)):
                t = unreal.AssetImportTask()
                for k, v in (("filename", f), ("destination_path", dst), ("replace_existing", True), ("automated", True), ("save", True)):
                    t.set_editor_property(k, v)
                tasks.append(t)
    ATOOLS.import_asset_tasks(tasks)
    for pid in ("floor_tiles_06", "painted_plaster_wall", "oak_wood_planks"):
        n = unreal.load_asset("%s/T_PH_%s_N" % (dst, pid))
        if n:
            n.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            n.set_editor_property("srgb", False); EAL.save_loaded_asset(n)
    world = unreal.load_asset("/Game/Ratucho/Materials/Master/M_RatWorld")
    def wmi(name, pid, tint, tile, rough, spec=0.5):
        path = INST + name
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else \
            ATOOLS.create_asset(name, INST.rstrip("/"), unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, world)
        MEL.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*tint, 1.0))
        MEL.set_material_instance_texture_parameter_value(mi, "BaseTex", unreal.load_asset("%s/T_PH_%s_D" % (dst, pid)))
        MEL.set_material_instance_texture_parameter_value(mi, "NormalTex", unreal.load_asset("%s/T_PH_%s_N" % (dst, pid)))
        MEL.set_material_instance_scalar_parameter_value(mi, "TileSize", tile)
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
        MEL.set_material_instance_scalar_parameter_value(mi, "Specular", spec)
        EAL.save_loaded_asset(mi)
        return mi
    return {"floor": wmi("MI_PH_FloorChecker", "floor_tiles_06", (1.05, 0.98, 0.9), 2400.0, 0.28, 0.7),
            "wall": wmi("MI_PH_WallPlaster", "painted_plaster_wall", (1.0, 0.86, 0.68), 1600.0, 0.9),
            "wood": wmi("MI_PH_OakPlanks", "oak_wood_planks", (1.0, 0.92, 0.82), 900.0, 0.55)}


def mesh(path, label, loc, yaw=0.0, scale=1.0, folder="Kitchen"):
    m = unreal.load_asset(path)
    if not m:
        log("faltando: " + path); return None
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(0, 0, yaw))
    a.set_actor_label(label); a.set_folder_path(folder)
    a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    a.static_mesh_component.set_static_mesh(m)
    paint = KIT_PAINT.get(path.split("/")[-1])
    if paint and paint in PAINT_MIS:
        a.static_mesh_component.set_material(0, PAINT_MIS[paint])
    return a


def dims(name, scale=1.0):
    b = unreal.load_asset(KIT + name).get_bounding_box()
    return ((b.max.x - b.min.x) * scale, (b.max.y - b.min.y) * scale, b.max.z * scale)


def against(name, wall, t, z=0.0, scale=1.0, label=None, gap=4.0):
    """Encosta o móvel numa parede. t = posição ao longo da parede (centro). Retorna (frente, largura, altura)."""
    w, d, h = dims(name, scale)
    if wall == "N":   loc, yaw, nyaw, front = (RX - d / 2 - gap, t, z), 90, 180, (RX - d - gap, t)
    elif wall == "S": loc, yaw, nyaw, front = (-RX + d / 2 + gap, t, z), -90, 0, (-RX + d + gap, t)
    elif wall == "E": loc, yaw, nyaw, front = (t, RY - d / 2 - gap, z), 180, 270, (t, RY - d - gap)
    else:             loc, yaw, nyaw, front = (t, -RY + d / 2 + gap, z), 0, 90, (t, -RY + d + gap)
    mesh(KIT + name, label or name.replace("SM_KK_", ""), loc, yaw, scale)
    return front, nyaw, w, h + z


def run(wall, names, start, z=0.0, spacing=6.0):
    """Coloca móveis em sequência ao longo da parede, a partir de 'start' (borda), no sentido +."""
    out = []
    pos = start
    for n in names:
        w = dims(n)[0]
        out.append((n,) + against(n, wall, pos + w / 2, z))
        pos += w + spacing
    return out


def climb(label, face_point, normal_yaw, width, height, base_z=0.0):
    """Volume de escalada + navlink (bots) diante de uma face."""
    nx, ny = math.cos(math.radians(normal_yaw)), math.sin(math.radians(normal_yaw))
    depth = 30.0
    cx, cy = face_point[0] + nx * depth, face_point[1] + ny * depth
    vol = EAS.spawn_actor_from_class(unreal.ClimbVolume, unreal.Vector(cx, cy, base_z + height / 2.0), unreal.Rotator(0, 0, normal_yaw))
    vol.set_actor_label(label); vol.set_folder_path("Gameplay/Climb")
    vol.get_editor_property("box").set_box_extent(unreal.Vector(depth, width / 2.0, height / 2.0))
    vol.set_editor_property("show_marker", False)
    vol.get_editor_property("marker").set_visibility(False)
    proxy = EAS.spawn_actor_from_class(unreal.NavLinkProxy, unreal.Vector(face_point[0] + nx * 90, face_point[1] + ny * 90, base_z + 5), unreal.Rotator(0, 0, 0))
    proxy.set_actor_label("NavLink_" + label); proxy.set_folder_path("Gameplay/NavLinks")
    link = unreal.NavigationLink()
    link.set_editor_property("left", unreal.Vector(0, 0, 0))
    link.set_editor_property("right", unreal.Vector(-nx * 180, -ny * 180, height))
    link.set_editor_property("direction", unreal.NavLinkDirection.BOTH_WAYS)
    proxy.set_editor_property("point_links", [link])


def tunnel(label, display, loc, yaw, order, hole_mi):
    """Buraco de rato: rato dentro do gatilho + E = sai no próximo buraco da rede (por dentro dos móveis)."""
    t = EAS.spawn_actor_from_class(unreal.RatTunnel, unreal.Vector(loc[0], loc[1], 60.0), unreal.Rotator(0, 0, yaw))
    t.set_actor_label(label); t.set_folder_path("Gameplay/Tunnels")
    t.set_editor_property("display_name", unreal.Text(display))
    t.set_editor_property("order", order)
    t.get_editor_property("hole").set_material(0, hole_mi)
    return t


def spawn_point(label, loc):
    a = EAS.spawn_actor_from_class(unreal.RatSpawnPoint, unreal.Vector(*loc), unreal.Rotator(0, 0, 0))
    a.set_actor_label(label); a.set_folder_path("Gameplay/RatSpawns")


def cheese_point(label, loc):
    a = EAS.spawn_actor_from_class(unreal.CheeseSpawnPoint, unreal.Vector(*loc), unreal.Rotator(0, 0, 0))
    a.set_actor_label(label); a.set_folder_path("Gameplay/CheeseSpawns")


# ---------------------------------------------------------------------------
def build():
    if not EAL.does_asset_exist(BACKUP) and EAL.does_asset_exist(MAP):
        EAL.duplicate_asset(MAP, BACKUP); log("backup em " + BACKUP)
    if not LES.load_level(MAP):
        raise RuntimeError("não abriu " + MAP)
    doomed = [a for a in EAS.get_all_level_actors() if not isinstance(a, (unreal.WorldSettings, unreal.Brush)) or isinstance(a, unreal.NavMeshBoundsVolume)]
    EAS.destroy_actors(doomed)
    log("mapa limpo (%d atores)" % len(doomed))

    ensure_paints()
    ph = import_polyhaven()
    floor_m, wall_m = ph["floor"], ph["wall"]
    base_m = ph["wood"]; wood_m = ph["wood"]
    sky_m = solid_mi("MI_SkyWindow", (0.55, 0.74, 1.0), emissive=2.5)
    frame_m = solid_mi("MI_WindowFrame", (0.93, 0.9, 0.84), rough=0.5)

    # --- sala ---------------------------------------------------------------
    box("Floor", (0, 0, -25), (RX * 2 + 80, RY * 2 + 80, 50), floor_m)
    box("Ceiling", (0, 0, RH + 25), (RX * 2 + 80, RY * 2 + 80, 50), wall_m)
    box("Wall_N", (RX + 20, 0, RH / 2), (40, RY * 2 + 80, RH), wall_m)
    box("Wall_S", (-RX - 20, 0, RH / 2), (40, RY * 2 + 80, RH), wall_m)
    box("Wall_W", (0, -RY - 20, RH / 2), (RX * 2 + 80, 40, RH), wall_m)
    # parede leste com janela (abertura x -1000..-100, z 1000..1700)
    wx0, wx1, wz0, wz1 = -1000.0, -100.0, 1000.0, 1700.0
    box("Wall_E_Left", ((-RX + wx0) / 2, RY + 20, RH / 2), (wx0 + RX, 40, RH), wall_m)
    box("Wall_E_Right", ((wx1 + RX) / 2, RY + 20, RH / 2), (RX - wx1, 40, RH), wall_m)
    box("Wall_E_Below", ((wx0 + wx1) / 2, RY + 20, wz0 / 2), (wx1 - wx0, 40, wz0), wall_m)
    box("Wall_E_Above", ((wx0 + wx1) / 2, RY + 20, (wz1 + RH) / 2), (wx1 - wx0, 40, RH - wz1), wall_m)
    box("Window_Sill", ((wx0 + wx1) / 2, RY - 10, wz0 - 10), (wx1 - wx0 + 80, 70, 20), frame_m, folder="Room/Window")
    for i, x in enumerate((wx0, (wx0 + wx1) / 2, wx1)):
        box("Window_Mullion_%d" % i, (x, RY + 20, (wz0 + wz1) / 2), (30, 50, wz1 - wz0), frame_m, folder="Room/Window", collision=False)
    box("Window_Transom", ((wx0 + wx1) / 2, RY + 20, (wz0 + wz1) / 2), (wx1 - wx0, 50, 26), frame_m, folder="Room/Window", collision=False)
    skyb = box("Window_Sky", ((wx0 + wx1) / 2, RY + 900, (wz0 + wz1) / 2), (3000, 20, 2200), sky_m, folder="Room/Window", collision=False)
    skyb.static_mesh_component.set_cast_shadow(False)   # o sol passa por ele e entra pela janela
    for name, c, s in (("Baseboard_N", (RX - 6, 0, 40), (12, RY * 2, 80)), ("Baseboard_S", (-RX + 6, 0, 40), (12, RY * 2, 80)),
                       ("Baseboard_W", (0, -RY + 6, 40), (RX * 2, 12, 80)), ("Baseboard_E", (0, RY - 6, 40), (RX * 2, 12, 80))):
        box(name, c, s, base_m, collision=False)

    # --- parede norte: despensa, fogão, pia, gavetas + armários de parede --------------------
    north = run("N", ["SM_KK_Pantry", "SM_KK_Stove", "SM_KK_Sink", "SM_KK_BaseDrawers"], -RY + 10)
    upper = run("N", ["SM_KK_WallCabinetA", "SM_KK_GlassCabinet", "SM_KK_WallCabinetB"], -RY + 700, z=1150)
    # --- parede oeste: bancada baixa longa, gaveteiro aberto, armário de prateleira -----------
    west = run("W", ["SM_KK_LowCounter", "SM_KK_DrawerCabinetOpen"], -RX + 700)
    run("W", ["SM_KK_WallCabinetLong"], -RX + 400, z=1150)
    # --- parede sul: armário aberto (entrar!), móvel quebrado caído, prateleira com ganchos ------
    south = run("S", ["SM_KK_BaseCabinetOpen", "SM_KK_BaseCabinetB"], -RY + 10)
    against("SM_KK_WallShelfHooks", "S", 300, z=1200)
    against("SM_KK_WallHutch", "S", -700, z=1150)
    # --- parede leste (janela): estante, prateleira aberta, lixeira --------------------------
    mesh(PROPS + "SM_Bookcase", "Bookcase", (400, RY - 320, 0), 180)
    against("SM_KK_OpenShelf", "E", 950)
    mesh(PROPS + "SM_TrashCanMetal", "TrashCan", (-1450, RY - 260, 0), 20, folder="Props")
    # --- centro: mesa de jantar e ilha (bancada de trabalho) ---------------------------------
    tbl = (-200.0, 300.0)
    wb = (900.0, 0.0)
    mesh(KIT + "SM_KK_DiningTable", "DiningTable", (tbl[0], tbl[1], 0), 90)
    mesh(KIT + "SM_KK_Workbench", "Workbench", (wb[0], wb[1], 0), 90)
    mesh(KIT + "SM_KK_BreadBox", "BreadBox", (wb[0], wb[1] + 150, dims("SM_KK_Workbench")[2] + 2), 105)
    mesh(KIT + "SM_KK_SpiceRack", "SpiceRack", (RX - 380, -RY + 900, dims("SM_KK_Stove")[2] + 2), 0)
    # (avião, capacete, vestido e móvel quebrado ficam guardados para momentos oportunos)


    # --- escaladas: frentes de móveis de base, pernas/lados da mesa e da ilha, estante ------------
    for i, (n, front, nyaw, w, top) in enumerate(north + west[1:] + south):
        if top > 300:
            climb("Climb_%s_%d" % (n.replace("SM_KK_", ""), i), front, nyaw, min(w * 0.6, 260), top)
    tw, td, th = dims("SM_KK_DiningTable")
    climb("Climb_Table_E", (tbl[0] + td / 2, tbl[1] + tw / 2 - 60), 0, 120, th)
    climb("Climb_Table_W", (tbl[0] - td / 2, tbl[1] - tw / 2 + 60), 180, 120, th)
    ww, wd, wh = dims("SM_KK_Workbench")
    climb("Climb_Workbench", (wb[0] - wd / 2, wb[1]), 180, 260, wh)
    climb("Climb_Bookcase", (400, RY - 320 - 310), 270, 300, 1300)

    # --- túneis: os móveis se conectam por dentro (esconder e sair em outro lugar) -------------
    hole_mi = solid_mi("MI_TunnelHole", (0.012, 0.008, 0.006), rough=1.0)
    sink_y = north[2][1][1]; pantry_y = north[0][1][1]
    tunnel("Tunnel_ArmarioAberto", "Armário aberto", (south[0][1][0] - 250, south[0][1][1], 0), 0, 0, hole_mi)
    tunnel("Tunnel_Gaveteiro", "Gaveteiro", (west[1][1][0], west[1][1][1] - 280, 0), 90, 1, hole_mi)
    # (a boca do buraco fica 45 cm "atrás" do ator: -46 encosta o arco na face do móvel)
    tunnel("Tunnel_Despensa", "Despensa", (north[0][1][0] - 46, pantry_y, 0), 180, 2, hole_mi)
    tunnel("Tunnel_Pia", "Pia", (north[2][1][0] - 46, sink_y, 0), 180, 3, hole_mi)
    tunnel("Tunnel_Prateleira", "Prateleira", (950, RY - 160, 0), 270, 4, hole_mi)
    tunnel("Tunnel_Estante", "Estante", (400, RY - 320 - 311 - 46, 0), 270, 5, hole_mi)

    # --- spawns e queijo ------------------------------------------------------------------
    floor_spots = [(-900, -600), (0, -600), (600, -600), (-900, 600), (-500, 1100), (-1300, 300), (-1300, 1000),
                   (1000, 700), (1000, -600), (300, 300), (-500, 300), (-200, 1000)]
    for i, (x, y) in enumerate(floor_spots):
        spawn_point("RatSpawn_%02d" % i, (x, y, 0))
    n0 = north[2]
    spawn_point("RatSpawn_Counter", (n0[1][0] + 150, n0[1][1], n0[4] + 5))
    spawn_point("RatSpawn_Table", (tbl[0] + 300, tbl[1], th + 5))
    cheeses = [(tbl[0], tbl[1], 0), (tbl[0] - 300, tbl[1], th), (wb[0], wb[1] - 200, wh), (n0[1][0] + 150, n0[1][1], n0[4]),
               (north[3][1][0] + 150, north[3][1][1], north[3][4]), (-1300, 1100, 0), (1000, 700, 0),
               (west[0][1][0], west[0][1][1] - 150, west[0][4]), (south[0][1][0] - 200, south[0][1][1], 30), (-600, 1000, 0)]
    for i, c in enumerate(cheeses):
        cheese_point("CheeseSpawn_%02d" % i, c)
    ps = EAS.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 60), unreal.Rotator(0, 0, 0)); ps.set_folder_path("Gameplay")

    nav = EAS.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector(0, 0, RH / 2), unreal.Rotator(0, 0, 0))
    nav.set_actor_label("NavMeshBounds"); nav.set_folder_path("Gameplay")
    nav.set_actor_scale3d(unreal.Vector((RX * 2 + 100) / 200.0, (RY * 2 + 100) / 200.0, RH / 200.0))

    # --- luz: quente e aconchegante (sem Lumen) ------------------------------------------------
    lamp = EAS.spawn_actor_from_class(unreal.SpotLight, unreal.Vector(-200, 0, RH - 60), unreal.Rotator(0, -90, 0))
    lamp.set_actor_label("CeilingLamp_Key"); lamp.set_folder_path("Lighting")
    lc = lamp.get_component_by_class(unreal.SpotLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE); lc.set_editor_property("intensity", 90000.0)
    lc.set_editor_property("attenuation_radius", 5200.0); lc.set_editor_property("outer_cone_angle", 72.0)
    lc.set_editor_property("inner_cone_angle", 38.0); lc.set_editor_property("light_color", rgb(255, 222, 180))
    lc.set_editor_property("cast_shadows", True); lc.set_editor_property("source_radius", 80.0)
    sky = EAS.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, RH), unreal.Rotator(0, 0, 0))
    sky.set_actor_label("SkyLight"); sky.set_folder_path("Lighting")
    skc = sky.get_component_by_class(unreal.SkyLightComponent)
    skc.set_mobility(unreal.ComponentMobility.MOVABLE); skc.set_editor_property("real_time_capture", False)
    skc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    skc.set_editor_property("cubemap", unreal.load_asset("/Engine/EngineMaterials/DefaultCubemap.DefaultCubemap"))
    # céu levemente frio: contrasta com as luzes quentes (sombras azuladas, luz dourada)
    skc.set_editor_property("intensity", 1.6); skc.set_editor_property("light_color", rgb(205, 222, 255))
    for i, (x, y) in enumerate([(-1000, -700), (1000, -700), (-1000, 700), (1000, 700)]):
        pl = EAS.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x, y, RH - 500), unreal.Rotator(0, 0, 0))
        pl.set_actor_label("WarmFill_%d" % i); pl.set_folder_path("Lighting")
        plc = pl.get_component_by_class(unreal.PointLightComponent)
        plc.set_mobility(unreal.ComponentMobility.MOVABLE); plc.set_editor_property("intensity", 1800.0)
        plc.set_editor_property("attenuation_radius", 2600.0); plc.set_editor_property("cast_shadows", False)
        plc.set_editor_property("light_color", rgb(255, 224, 198))

    # sol da tarde entrando pela janela: faixa de luz dourada no chão, com sombra dos caixilhos
    sun = EAS.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, RY + 600, RH), unreal.Rotator(0, -38, -76))
    sun.set_actor_label("SunThroughWindow"); sun.set_folder_path("Lighting")
    suc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    suc.set_mobility(unreal.ComponentMobility.MOVABLE); suc.set_editor_property("intensity", 9.0)
    suc.set_editor_property("light_color", rgb(255, 216, 172)); suc.set_editor_property("cast_shadows", True)
    for k, v in (("dynamic_shadow_distance_movable_light", 6000.0), ("dynamic_shadow_cascades", 2),
                 ("enable_light_shaft_bloom", True), ("bloom_scale", 0.25), ("bloom_threshold", 4.0)):
        try:
            suc.set_editor_property(k, v)
        except Exception as e:
            log("sol %s: %s" % (k, e))

    # luz embaixo dos armários de parede (poças de luz quente nas bancadas)
    for i, u in enumerate(upper):
        ux, uy = (u[1][0] + RX) / 2, u[1][1]   # u = (nome, frente, yaw, largura, topo)
        ul = EAS.spawn_actor_from_class(unreal.RectLight, unreal.Vector(ux, uy, 1135), unreal.Rotator(0, -90, 0))
        ul.set_actor_label("UnderCabinet_%d" % i); ul.set_folder_path("Lighting")
        ulc = ul.get_component_by_class(unreal.RectLightComponent)
        ulc.set_mobility(unreal.ComponentMobility.MOVABLE); ulc.set_editor_property("intensity", 9000.0)
        ulc.set_editor_property("attenuation_radius", 1300.0); ulc.set_editor_property("source_width", max(120.0, u[3] * 0.8))
        ulc.set_editor_property("source_height", 120.0); ulc.set_editor_property("barn_door_angle", 70.0)
        ulc.set_editor_property("light_color", rgb(255, 210, 160)); ulc.set_editor_property("cast_shadows", False)

    # luminária pendente sobre a mesa (cúpula mostarda + lâmpada acesa)
    shade_m = mat("MI_KK_Mustard") if EAL.does_asset_exist(INST + "MI_KK_Mustard") else frame_m
    bulb_m = solid_mi("MI_LampBulb", (1.0, 0.82, 0.55), emissive=18.0, rough=0.3)
    box("Pendant_Cord", (tbl[0], tbl[1], RH - 250), (6, 6, 500), frame_m, folder="Lighting", collision=False)
    box("Pendant_Shade", (tbl[0], tbl[1], RH - 520), (220, 220, 60), shade_m, folder="Lighting", collision=False)
    bulb = box("Pendant_Bulb", (tbl[0], tbl[1], RH - 565), (70, 70, 40), bulb_m, folder="Lighting", collision=False)
    bulb.static_mesh_component.set_cast_shadow(False)
    pend = EAS.spawn_actor_from_class(unreal.SpotLight, unreal.Vector(tbl[0], tbl[1], RH - 600), unreal.Rotator(0, -90, 0))
    pend.set_actor_label("Pendant_Light"); pend.set_folder_path("Lighting")
    pc = pend.get_component_by_class(unreal.SpotLightComponent)
    pc.set_mobility(unreal.ComponentMobility.MOVABLE); pc.set_editor_property("intensity", 60000.0)
    pc.set_editor_property("attenuation_radius", 2600.0); pc.set_editor_property("outer_cone_angle", 55.0)
    pc.set_editor_property("inner_cone_angle", 25.0); pc.set_editor_property("light_color", rgb(255, 204, 150))
    pc.set_editor_property("cast_shadows", True); pc.set_editor_property("source_radius", 30.0)

    # névoa leve: dá profundidade e faz o raio de sol "existir" no ar
    fog = EAS.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    fog.set_actor_label("KitchenHaze"); fog.set_folder_path("Lighting")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    for k, v in (("fog_density", 0.006), ("fog_height_falloff", 0.05),
                 ("fog_inscattering_luminance", unreal.LinearColor(0.2, 0.22, 0.26, 1.0)),
                 ("directional_inscattering_luminance", unreal.LinearColor(0.7, 0.56, 0.4, 1.0)),
                 ("directional_inscattering_exponent", 8.0), ("start_distance", 300.0)):
        try:
            fc.set_editor_property(k, v)
        except Exception as e:
            log("névoa %s: %s" % (k, e))
    win = EAS.spawn_actor_from_class(unreal.RectLight, unreal.Vector((wx0 + wx1) / 2, RY - 40, (wz0 + wz1) / 2), unreal.Rotator(0, -32, -90))
    win.set_actor_label("WindowSunLight"); win.set_folder_path("Lighting")
    wc = win.get_component_by_class(unreal.RectLightComponent)
    wc.set_mobility(unreal.ComponentMobility.MOVABLE); wc.set_editor_property("intensity", 22000.0)
    wc.set_editor_property("attenuation_radius", 5000.0); wc.set_editor_property("source_width", wx1 - wx0)
    wc.set_editor_property("source_height", wz1 - wz0); wc.set_editor_property("barn_door_angle", 60.0)
    wc.set_editor_property("light_color", rgb(255, 240, 215)); wc.set_editor_property("cast_shadows", True)
    for i, (loc, radius) in enumerate((((0, 0, 500), 3200.0), ((1300, -600, 900), 1500.0), ((-1200, 700, 700), 1500.0))):
        rc = EAS.spawn_actor_from_class(unreal.SphereReflectionCapture, unreal.Vector(*loc), unreal.Rotator(0, 0, 0))
        rc.set_actor_label("ReflectionCapture_%d" % i); rc.set_folder_path("Lighting")
        rc.get_component_by_class(unreal.SphereReflectionCaptureComponent).set_editor_property("influence_radius", radius)
    ppv = EAS.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0))
    ppv.set_actor_label("PostProcess_Global"); ppv.set_folder_path("Lighting"); ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    for k, v in (("auto_exposure_bias", 0.6), ("auto_exposure_speed_up", 2.0), ("auto_exposure_speed_down", 1.5),
                 ("bloom_intensity", 0.75), ("bloom_threshold", 1.2), ("vignette_intensity", 0.45),
                 ("ambient_occlusion_intensity", 0.9), ("ambient_occlusion_radius", 160.0),
                 ("film_slope", 0.86), ("film_toe", 0.6), ("white_temp", 6200.0)):
        try:
            s.set_editor_property("override_" + k, True); s.set_editor_property(k, v)
        except Exception as e:
            log("ppv %s: %s" % (k, e))
    # gradação de cor: mais saturado e com contraste; sombras levemente frias, altas luzes quentes
    for k, v in (("color_saturation", (1.12, 1.12, 1.12, 1.0)), ("color_contrast", (1.1, 1.1, 1.1, 1.0)),
                 ("color_gain_shadows", (0.94, 0.98, 1.08, 1.0)), ("color_gain_highlights", (1.02, 1.0, 0.97, 1.0))):
        try:
            s.set_editor_property("override_" + k, True); s.set_editor_property(k, unreal.Vector4(*v))
        except Exception as e:
            log("ppv %s: %s" % (k, e))
    ppv.set_editor_property("settings", s)

    try:   # reflexos prontos no mapa (senão aparece "REFLECTION CAPTURES NEED TO BE REBUILT")
        unreal.SystemLibrary.execute_console_command(unreal.EditorLevelLibrary.get_editor_world(), "BuildReflectionCaptures")
    except Exception as e:
        log("reflection captures: %s" % e)
    LES.save_current_level()
    log("móveis norte=%s" % [(n, round(t)) for n, f, ny, w, t in north])
    log("RATUCHO_KITCHEN_DONE")


build()
