"""RATAZANA — acha assets antigos sem uso: tudo em /Game/Ratucho que não é alcançável a partir das raízes do jogo novo.
DELETE=False só lista; DELETE=True apaga pelo editor (EditorAssetLibrary)."""
import unreal, os
DELETE = os.environ.get("RAT_DELETE") == "1"
AR = unreal.AssetRegistryHelpers.get_asset_registry()
EAL = unreal.EditorAssetLibrary
SCRATCH = r"C:\Users\Chris\AppData\Local\Temp\claude\3e78451e6917650a\f0c71ead-9fae-4fe7-bd66-91c1e65d6195\scratchpad"
roots = set(["/Game/Ratucho/Maps/L_MainMenu", "/Game/Ratucho/Maps/Levels/L_CozinhaRatazana"])
for line in open(os.path.join(SCRATCH, "code_paths.txt"), encoding="utf-8-sig"):
    p = line.strip()
    if p.startswith("/Game/") and EAL.does_asset_exist(p):
        roots.add(p)
keep_dirs = ["/Game/Ratucho/UI", "/Game/Ratucho/Characters/Ratazana", "/Game/Ratucho/Developers", "/Game/Ratucho/Maps/Test",
             "/Game/Ratucho/Assets/Ratazana", "/Game/Ratucho/Materials/Master", "/Game/Ratucho/Materials/FX"]
for d in keep_dirs:
    for a in EAL.list_assets(d, recursive=True, include_folder=False):
        roots.add(a.split(".")[0])
opts = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True,
                                             include_searchable_names=False, include_soft_management_references=False, include_hard_management_references=False)
seen = set(); stack = list(roots)
while stack:
    p = stack.pop()
    if p in seen:
        continue
    seen.add(p)
    deps = AR.get_dependencies(p, opts) or []
    for d in deps:
        d = str(d)
        if d.startswith("/Game/") and d not in seen:
            stack.append(d)
allp = set(a.split(".")[0] for a in EAL.list_assets("/Game/Ratucho", recursive=True, include_folder=False))
unused = sorted(p for p in allp if p not in seen)
with open(os.path.join(SCRATCH, "unused_assets.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(unused))
unreal.log("[Cleanup] raizes=%d alcancaveis=%d total=%d sem_uso=%d" % (len(roots), len(seen), len(allp), len(unused)))
if DELETE:
    n = 0
    for p in unused:
        if EAL.delete_asset(p):
            n += 1
        else:
            unreal.log_warning("[Cleanup] nao apagou " + p)
    unreal.log("[Cleanup] apagados %d" % n)
