"""RATAZANA — material de interface que mostra a captura 3D do rato no menu (M_UI_Stage).
Color = captura com tonemapper; a opacidade vem do alfa da própria captura (1 - alfa, r.PostProcessing.PropagateAlpha). Domínio UI, translúcido."""
import unreal
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
path = "/Game/Ratucho/UI/M_UI_Stage"
if EAL.does_asset_exist(path):
    EAL.delete_asset(path)
mat = AT.create_asset("M_UI_Stage", "/Game/Ratucho/UI", unreal.Material, unreal.MaterialFactoryNew())
mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
white = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
col = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -600, -100)
col.set_editor_property("parameter_name", "Color"); col.set_editor_property("texture", white)
col.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)

# opacidade = 1 - alfa da captura HDR (o fundo vem com alfa 1, o rato com 0)
inv = MEL.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -300, 250)
MEL.connect_material_expressions(col, "A", inv, "")
sat = MEL.create_material_expression(mat, unreal.MaterialExpressionSaturate, -150, 250)
MEL.connect_material_expressions(inv, "", sat, "")
MEL.connect_material_property(col, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
MEL.connect_material_property(sat, "", unreal.MaterialProperty.MP_OPACITY)
MEL.recompile_material(mat)
EAL.save_loaded_asset(mat)
unreal.log("[Stage] M_UI_Stage criado")
