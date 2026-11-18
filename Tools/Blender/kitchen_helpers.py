"""Helpers de modelagem da cozinha (Blender). Coordenadas em cm no espaço da Unreal.

Mapeamento confirmado na importação: UE (x, y, z) = Blender (x, -y, z) * 100.
Cada peça recebe a propriedade "grp" = nome do mesh final exportado.
"""
import bpy, math

U = 0.01


def P(x, y, z):
    return (x * U, -y * U, z * U)


MAT_DEFS = {
    "M_CabinetPaint": ((0.42, 0.68, 0.66), 0.45), "M_Marble": ((0.92, 0.9, 0.86), 0.25), "M_Subway": ((0.6, 0.8, 0.78), 0.2),
    "M_BrushedMetal": ((0.75, 0.75, 0.78), 0.3, 1.0), "M_Brass": ((0.85, 0.65, 0.3), 0.3, 1.0), "M_FridgeWhite": ((0.94, 0.95, 0.96), 0.2),
    "M_DarkRubber": ((0.08, 0.08, 0.09), 0.6), "M_Wood": ((0.55, 0.33, 0.16), 0.55), "M_WoodLight": ((0.78, 0.58, 0.36), 0.55),
    "M_ChairPaint": ((0.75, 0.42, 0.24), 0.5), "M_Cardboard": ((0.74, 0.56, 0.35), 0.85), "M_CanLabel": ((0.8, 0.15, 0.12), 0.4),
    "M_Cereal": ((0.98, 0.72, 0.12), 0.6), "M_Glass": ((0.65, 0.85, 0.8), 0.05), "M_GreenGlass": ((0.2, 0.55, 0.25), 0.08),
    "M_Ceramic": ((0.96, 0.95, 0.92), 0.15), "M_RedCeramic": ((0.85, 0.2, 0.15), 0.25), "M_Tomato": ((0.92, 0.18, 0.08), 0.25),
    "M_Leaf": ((0.25, 0.55, 0.2), 0.5), "M_Terracotta": ((0.75, 0.38, 0.22), 0.7), "M_Book": ((0.2, 0.45, 0.35), 0.6),
    "M_WindowFrame": ((0.95, 0.93, 0.88), 0.4), "M_WindowGlow": ((1.0, 0.95, 0.85), 0.1), "M_Pan": ((0.15, 0.15, 0.16), 0.35, 0.8),
    "M_CopperPan": ((0.85, 0.45, 0.25), 0.25, 1.0), "M_LampShade": ((0.95, 0.85, 0.6), 0.5), "M_Crumb": ((0.85, 0.62, 0.3), 0.8),
}


def mat(name):
    v = MAT_DEFS[name]
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*v[0], 1)
    b.inputs["Roughness"].default_value = v[1]
    b.inputs["Metallic"].default_value = v[2] if len(v) > 2 else 0.0
    return m


def finish(o, m, grp, bevel=0.0, seg=3, smooth=False):
    bpy.context.view_layer.objects.active = o
    if bevel > 0:
        bv = o.modifiers.new("B", 'BEVEL'); bv.width = bevel; bv.segments = seg; bv.limit_method = 'ANGLE'
        bpy.ops.object.modifier_apply(modifier="B")
    o.data.materials.clear(); o.data.materials.append(mat(m))
    if smooth:
        bpy.ops.object.shade_smooth()
    o["grp"] = grp
    return o


def _r(rot):
    return tuple(math.radians(a) for a in rot)


def box(grp, c, s, m, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=P(*c), rotation=_r(rot))
    o = bpy.context.view_layer.objects.active
    o.scale = (s[0] * U, s[1] * U, s[2] * U)
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    return finish(o, m, grp, bevel)


def cyl(grp, c, d, h, m, rot=(0, 0, 0), verts=32, bevel=0.0, d2=None):
    if d2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=d / 2 * U, depth=h * U, location=P(*c), rotation=_r(rot))
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=d / 2 * U, radius2=d2 / 2 * U, depth=h * U, location=P(*c), rotation=_r(rot))
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(rotation=True)
    return finish(o, m, grp, bevel, smooth=True)


def sph(grp, c, s, m, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1, location=P(*c))
    o = bpy.context.view_layer.objects.active
    o.scale = (s[0] * U, s[1] * U, s[2] * U)
    bpy.ops.object.transform_apply(scale=True)
    return finish(o, m, grp, smooth=True)


def torus(grp, c, R, r, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R * U, minor_radius=r * U, location=P(*c), rotation=_r(rot))
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(rotation=True)
    return finish(o, m, grp, smooth=True)
