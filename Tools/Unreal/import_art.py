"""
Ratucho — importa a arte exportada do Blender (SourceArt/Export/FBX e SourceArt/Textures).

Uso: UnrealEditor-Cmd.exe Ratucho.uproject -run=pythonscript -script="Tools/Unreal/import_art.py"
Reimportar é seguro: substitui os assets de mesmo nome (replace_existing).
"""
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FBX_DIR = os.path.join(ROOT, "SourceArt", "Export", "FBX")
TEX_DIR = os.path.join(ROOT, "SourceArt", "Textures")
ATOOLS = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary


def log(m):
    unreal.log("[RatuchoImport] " + m)


def dest_for(name):
    if name.startswith("SK_Rat"):
        return "/Game/Ratucho/Characters/Rat"
    if name in ("SM_Blaster", "SM_Slingshot", "SM_Cork", "SM_BottleCap"):
        return "/Game/Ratucho/Assets/Weapons"
    if name == "SM_Cheese":
        return "/Game/Ratucho/Assets/Props"
    return "/Game/Ratucho/Assets/Environment"


def import_fbx(path):
    name = os.path.splitext(os.path.basename(path))[0]
    skeletal = name.startswith("SK_")
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_materials", True)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("import_as_skeletal", skeletal)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else unreal.FBXImportType.FBXIT_STATIC_MESH)
    ui.set_editor_property("create_physics_asset", False)
    if skeletal:
        sk = ui.get_editor_property("skeletal_mesh_import_data")
        sk.set_editor_property("import_morph_targets", False)
        sk.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
        sk.set_editor_property("convert_scene", True)
    else:
        sm = ui.get_editor_property("static_mesh_import_data")
        sm.set_editor_property("auto_generate_collision", False)
        sm.set_editor_property("combine_meshes", True)
        sm.set_editor_property("generate_lightmap_u_vs", True)
        sm.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
        sm.set_editor_property("convert_scene", True)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path)
    task.set_editor_property("destination_path", dest_for(name))
    task.set_editor_property("destination_name", name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", True)
    task.set_editor_property("options", ui)
    ATOOLS.import_asset_tasks([task])
    asset_path = dest_for(name) + "/" + name
    asset = unreal.load_asset(asset_path)
    if asset is None:
        log("FALHOU: " + name)
        return
    if isinstance(asset, unreal.StaticMesh):
        b = asset.get_bounding_box()
        log("%s static bounds min=%s max=%s" % (name, b.min, b.max))
        # Sem colisão: a colisão de gameplay é o greybox (invisível).
        unreal.EditorStaticMeshLibrary.remove_collisions(asset)
        EAL.save_loaded_asset(asset)
    else:
        b = asset.get_bounds()
        log("%s skeletal bounds origin=%s extent=%s" % (name, b.origin, b.box_extent))


def import_textures():
    tasks = []
    for f in sorted(os.listdir(TEX_DIR)):
        if not f.lower().endswith(".png"):
            continue
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(TEX_DIR, f))
        t.set_editor_property("destination_path", "/Game/Ratucho/Assets/Textures")
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        tasks.append(t)
    ATOOLS.import_asset_tasks(tasks)
    for t in tasks:
        name = os.path.splitext(os.path.basename(t.get_editor_property("filename")))[0]
        tex = unreal.load_asset("/Game/Ratucho/Assets/Textures/" + name)
        if not tex:
            continue
        if name.endswith("_N"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
        elif name.endswith("_R"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            tex.set_editor_property("srgb", False)
        tex.set_editor_property("max_texture_size", 1024)  # orçamento de VRAM (GTX 1050 Ti)
        EAL.save_loaded_asset(tex)
    log("%d texturas importadas" % len(tasks))


def main():
    import_textures()
    only = os.environ.get("RATUCHO_IMPORT_ONLY", "")
    for f in sorted(os.listdir(FBX_DIR)):
        if f.lower().endswith(".fbx") and (not only or f.startswith(only)):
            import_fbx(os.path.join(FBX_DIR, f))
    log("RATUCHO_IMPORT_DONE")


main()
