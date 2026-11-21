"""RATAZANA — material de brilho dos efeitos (clarão de tiro, estouro do ketchup, fumaça da morte).

M_RatFXGlow: unlit, aditivo, sem sombra; borda suave (1 - fresnel) para a esfera virar um "clarão" e não uma bola
sólida. Parâmetros: Color, Emissive, Fade (0..1, o C++ apaga ao longo da vida do efeito).
UnrealEditor-Cmd.exe Ratucho.uproject -run=pythonscript -script=Tools/Unreal/make_fx_glow.py
"""
import unreal

PATH = "/Game/Ratucho/Materials/Master/M_RatFXGlow"
EAL = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary

if EAL.does_asset_exist(PATH):
    mat = unreal.load_asset(PATH)
    mel.delete_all_material_expressions(mat)
else:
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_RatFXGlow", "/Game/Ratucho/Materials/Master", unreal.Material, unreal.MaterialFactoryNew())

mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
mat.set_editor_property("two_sided", False)

color = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -900, -100)
color.set_editor_property("parameter_name", "Color")
color.set_editor_property("default_value", unreal.LinearColor(1.0, 0.8, 0.4, 1.0))
emis = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, 100)
emis.set_editor_property("parameter_name", "Emissive")
emis.set_editor_property("default_value", 3.0)
fade = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, 250)
fade.set_editor_property("parameter_name", "Fade")
fade.set_editor_property("default_value", 1.0)
fres = mel.create_material_expression(mat, unreal.MaterialExpressionFresnel, -900, 400)
fres.set_editor_property("exponent", 1.6)
inv = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -700, 400)
mel.connect_material_expressions(fres, "", inv, "")

m1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -600, 0)
mel.connect_material_expressions(color, "", m1, "A")
mel.connect_material_expressions(emis, "", m1, "B")
m2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -450, 150)
mel.connect_material_expressions(m1, "", m2, "A")
mel.connect_material_expressions(fade, "", m2, "B")
m3 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, 250)
mel.connect_material_expressions(m2, "", m3, "A")
mel.connect_material_expressions(inv, "", m3, "B")
mel.connect_material_property(m3, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

mel.recompile_material(mat)
EAL.save_loaded_asset(mat, only_if_is_dirty=False)
unreal.log("RATAZANA_FXGLOW_DONE")
