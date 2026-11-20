"""RATAZANA — retratos do HUD (SourceArt/Textures/UI/T_Portrait_*.png) -> /Game/Ratucho/UI/Textures."""
import os
import unreal
SRC = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Textures\UI"
tasks = []
for tag in ("Pip", "Neve", "Vovo"):
    t = unreal.AssetImportTask(); t.filename = os.path.join(SRC, "T_Portrait_%s.png" % tag)
    t.destination_path = "/Game/Ratucho/UI/Textures"; t.destination_name = "T_Portrait_" + tag
    t.replace_existing = True; t.automated = True; t.save = True
    tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for t in tasks:
    tx = unreal.load_asset("/Game/Ratucho/UI/Textures/" + t.destination_name)
    tx.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    unreal.EditorAssetLibrary.save_loaded_asset(tx)
unreal.log("[Portrait] ok %d" % len(tasks))
