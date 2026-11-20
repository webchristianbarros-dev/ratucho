"""RATAZANA — sons (SourceArt/Audio/*.wav, de Tools/Audio/synth_sfx.py) -> /Game/Ratucho/Audio (música em loop)."""
import os
import unreal

SRC = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Audio"
DST = "/Game/Ratucho/Audio"
tasks = []
for f in sorted(os.listdir(SRC)):
    if f.lower().endswith(".wav"):
        t = unreal.AssetImportTask(); t.filename = os.path.join(SRC, f); t.destination_path = DST
        t.destination_name = os.path.splitext(f)[0]; t.replace_existing = True; t.automated = True; t.save = True
        tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
n = 0
for t in tasks:
    s = unreal.load_asset(DST + "/" + t.destination_name)
    if not s:
        continue
    if "Music" in t.destination_name:
        s.set_editor_property("looping", True)
    unreal.EditorAssetLibrary.save_loaded_asset(s, only_if_is_dirty=False)
    n += 1
unreal.log("[Audio] importados %d" % n)
