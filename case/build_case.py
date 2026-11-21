import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

# ==============================================================================
# ESP32-Multisensor Compact Rounded Box Enclosure (Blender 5.2)
# Units: 1 Blender Unit = 1.0 mm (scene scale_length = 0.001, MILLIMETERS)
# Right-Handed Coordinate System matching Blender Numpad-1 Front View (-Y -> +Y):
#   X : Left (-15.75, BME680/BH1750/H1) to Right (+15.75, J2/H2)  [KiCad kx - 115.75]
#   Y : Front Lid (-10.80..-9.20) -> PCB (0.00..+1.60) -> Back (+4.20..+6.40)
#   Z : Bottom USB-C (0.00) to PCB Top (+39.20) to ESP32 Antenna Tip (+43.55)
# ==============================================================================

EXPORT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else (os.path.dirname(bpy.data.filepath) if bpy.data.filepath else os.getcwd())

# --- Exact PCB Geometry (verified against esp32-multisensor.kicad_pcb) ---
KX0 = 115.75
KY0 = 144.00

def kicad_to_x(kx):
    return kx - KX0

def kicad_to_z(ky):
    return KY0 - ky

PCB_W = 31.50
PCB_H = 39.20
PCB_T = 1.60
PCB_CORNER_R = 2.00

H1_X, H1_Z = kicad_to_x(103.00), kicad_to_z(139.50)   # (-12.75, 4.50)  Bottom-Left
H2_X, H2_Z = kicad_to_x(120.85), kicad_to_z(141.50)   # (+5.10, 2.50)   Bottom-Right
J1_X = kicad_to_x(113.00)                             # -2.75           USB-C center
U3_X, U3_Z = kicad_to_x(103.50), kicad_to_z(124.50)   # (-12.25, 19.50) BME680 (Left)
U4_X, U4_Z = kicad_to_x(104.00), kicad_to_z(129.80)   # (-11.75, 14.20) BH1750 (Left)
D2_X, D2_Z = kicad_to_x(102.50), kicad_to_z(108.90)   # (-13.25, 35.10) SK6812 RGBW LED (Top-Left)
ANT_TOP_Z = kicad_to_z(100.45)                        # +43.55          Antenna Top

# --- Rounded Box Parametric Dimensions (mm) ---
INNER_HALF_W = 16.80                                  # 33.60 mm inner width
WALL_SIDE = 2.00
OUTER_HALF_W = INNER_HALF_W + WALL_SIDE               # 18.80 mm (37.60 mm total width)

Z_BOT_IN = -0.35
WALL_BOT = 2.00
Z_BOT_OUT = Z_BOT_IN - WALL_BOT                       # -2.35

Z_ANT_CLEAR = 2.20
Z_TOP_IN = ANT_TOP_Z + Z_ANT_CLEAR                    # +45.75
WALL_TOP = 1.80
Z_TOP_OUT = Z_TOP_IN + WALL_TOP                       # +47.55 (49.90 mm total height)

OUTER_R_XZ = 3.20                                     # Smooth rounded outer corners
INNER_R_XZ = 1.00                                     # Concentric -> >=2.00 mm wall at corners
EDGE_FILLET = 1.40                                    # Smooth rounded front & back outer rims

Y_PCB_FRONT = 0.00
Y_PCB_BACK = +PCB_T                                   # +1.60
STANDOFF_H = 2.60                                     # PCB standoff (+1.0 mm pin relief under J2 = 3.6 mm)
Y_BP_FRONT = Y_PCB_BACK + STANDOFF_H                  # +4.20 (inner back wall)
WALL_BACK = 2.20
Y_BACK_OUT = Y_BP_FRONT + WALL_BACK                   # +6.40

Y_BODY_FRONT = -9.20                                  # Front rim seat for lid
LID_T = 1.60                                          # Lid face thickness
Y_LID_FRONT = Y_BODY_FRONT - LID_T                    # -10.80 (total depth = 17.20 mm!)

# Heat-Set Inserts (M2: Ø3.20 mm x 3.90 mm blind hole -> 0.90 mm solid wall behind tip)
M2_HOLE_R = 1.60
M2_HOLE_DEPTH = 3.90
H1_BOSS_R = 2.90
H2_BOSS_R = 2.75

# Snap-Fit Clips (4 reinforced side hooks, clear of BME680 Z=[15.5..24.0])
CLIP_Z_RANGES = [(4.0, 11.0), (32.5, 39.5)]
CLIP_X_INNER = 15.25
CLIP_WALL = 1.40
CLIP_X_OUTER = CLIP_X_INNER + CLIP_WALL               # 16.65
CLIP_BARB_OUT = 0.40                                  # protrudes to 17.05 into pocket
POCKET_X_END = 17.30


# ==============================================================================
# Helper Functions (BMesh & Modifiers)
# ==============================================================================

def setup_scene():
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = 'MILLIMETERS'
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            sp = area.spaces.active
            sp.clip_start = 0.2
            sp.clip_end = 2000.0
            sp.overlay.grid_scale = 1.0

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)


def get_or_create_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def make_material(name, rgba, metallic=0.0, roughness=0.42):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def link_obj(bm, name, collection, mat=None):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj


def rounded_rect_pts_2d(cx, cy, w, h, r, segs=10):
    hw, hh = w * 0.5, h * 0.5
    r = max(0.0, min(r, hw - 1e-4, hh - 1e-4))
    if r <= 1e-4:
        return [(cx - hw, cy - hh), (cx + hw, cy - hh), (cx + hw, cy + hh), (cx - hw, cy + hh)]
    pts = []
    corners = [
        (cx + hw - r, cy + hh - r, 0.0, math.pi * 0.5),
        (cx - hw + r, cy + hh - r, math.pi * 0.5, math.pi),
        (cx - hw + r, cy - hh + r, math.pi, math.pi * 1.5),
        (cx + hw - r, cy - hh + r, math.pi * 1.5, math.pi * 2.0),
    ]
    for acx, acy, a0, a1 in corners:
        for i in range(segs + 1):
            a = a0 + (a1 - a0) * (i / segs)
            pts.append((acx + r * math.cos(a), acy + r * math.sin(a)))
    return pts


def poly_extrude_y(pts_xz, y0, y1, name, col, mat=None):
    ya, yb = min(y0, y1), max(y0, y1)
    bm = bmesh.new()
    v_bot = [bm.verts.new((x, ya, z)) for (x, z) in pts_xz]
    v_top = [bm.verts.new((x, yb, z)) for (x, z) in pts_xz]
    bm.faces.new(list(reversed(v_bot)))
    bm.faces.new(v_top)
    n = len(pts_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_bot[i], v_bot[j], v_top[j], v_top[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return link_obj(bm, name, col, mat)


def poly_extrude_z(pts_xy, z0, z1, name, col, mat=None):
    za, zb = min(z0, z1), max(z0, z1)
    bm = bmesh.new()
    v_bot = [bm.verts.new((x, y, za)) for (x, y) in pts_xy]
    v_top = [bm.verts.new((x, y, zb)) for (x, y) in pts_xy]
    bm.faces.new(list(reversed(v_bot)))
    bm.faces.new(v_top)
    n = len(pts_xy)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_bot[i], v_bot[j], v_top[j], v_top[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return link_obj(bm, name, col, mat)


def rounded_box_loft_y(cx, cz, w, h, corner_r, y_min, y_max, r_fillet_min=0.0, r_fillet_max=0.0, name="Box", col=None, mat=None, corner_segs=10):
    """Build a smoothly rounded rectangular solid along [y_min..y_max] with optional rounded bevels."""
    rings = []
    if r_fillet_min > 1e-4:
        steps = 4
        for s in range(steps):
            ang = (math.pi * 0.5) * (s / steps)
            inset = r_fillet_min * (1.0 - math.sin(ang))
            dy = r_fillet_min * (1.0 - math.cos(ang))
            rings.append((y_min + dy, inset))
        rings.append((y_min + r_fillet_min, 0.0))
    else:
        rings.append((y_min, 0.0))

    if r_fillet_max > 1e-4:
        rings.append((y_max - r_fillet_max, 0.0))
        steps = 4
        for s in range(1, steps + 1):
            ang = (math.pi * 0.5) * (s / steps)
            inset = r_fillet_max * (1.0 - math.cos(ang))
            dy = r_fillet_max * math.sin(ang)
            rings.append((y_max - r_fillet_max + dy, inset))
    else:
        rings.append((y_max, 0.0))

    bm = bmesh.new()
    vert_rings = []
    for (ry, inset) in rings:
        rw = w - 2.0 * inset
        rh = h - 2.0 * inset
        rr = max(0.3, corner_r - inset)
        pts = rounded_rect_pts_2d(cx, cz, rw, rh, rr, segs=corner_segs)
        vert_rings.append([bm.verts.new((px, ry, pz)) for (px, pz) in pts])

    bm.faces.new(list(reversed(vert_rings[0])))
    bm.faces.new(vert_rings[-1])
    n_pts = len(vert_rings[0])
    for r_i in range(len(vert_rings) - 1):
        r0 = vert_rings[r_i]
        r1 = vert_rings[r_i + 1]
        for i in range(n_pts):
            j = (i + 1) % n_pts
            bm.faces.new([r0[i], r0[j], r1[j], r1[i]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return link_obj(bm, name, col, mat)


def make_box(x0, x1, y0, y1, z0, z1, name, col, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)
    for v in bm.verts:
        v.co.x = cx + v.co.x * sx
        v.co.y = cy + v.co.y * sy
        v.co.z = cz + v.co.z * sz
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return link_obj(bm, name, col, mat)


def make_frustum_rect_y(x0a, x1a, z0a, z1a, ya, x0b, x1b, z0b, z1b, yb, ra, rb, name, col, segs=6):
    pts_a = rounded_rect_pts_2d(0.5*(x0a+x1a), 0.5*(z0a+z1a), x1a-x0a, z1a-z0a, ra, segs)
    pts_b = rounded_rect_pts_2d(0.5*(x0b+x1b), 0.5*(z0b+z1b), x1b-x0b, z1b-z0b, rb, segs)
    bm = bmesh.new()
    va = [bm.verts.new((x, ya, z)) for (x, z) in pts_a]
    vb = [bm.verts.new((x, yb, z)) for (x, z) in pts_b]
    bm.faces.new(list(reversed(va)))
    bm.faces.new(vb)
    n = len(va)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([va[i], va[j], vb[j], vb[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return link_obj(bm, name, col)


def make_cylinder_y(cx, cz, y0, y1, r, name, col, segs=32):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r, radius2=r, depth=abs(y1 - y0)
    )
    rot = Matrix.Rotation(-math.pi * 0.5, 4, 'X')
    for v in bm.verts:
        co = rot @ v.co
        v.co.x = cx + co.x
        v.co.y = 0.5 * (y0 + y1) + co.y
        v.co.z = cz + co.z
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return link_obj(bm, name, col)


def make_cone_y(cx, cz, y0, y1, r_at_y0, r_at_y1, name, col, segs=32):
    """Cone along Y: radius r_at_y0 at y0, radius r_at_y1 at y1."""
    ya, yb = min(y0, y1), max(y0, y1)
    ra, rb = (r_at_y0, r_at_y1) if y0 < y1 else (r_at_y1, r_at_y0)
    bm = bmesh.new()
    # create_cone has radius1 at z=-d/2, radius2 at z=+d/2
    # Rx(-pi/2): (x, y, z) -> (x, z, -y) so z=-d/2 -> y=-d/2 (ya), z=+d/2 -> y=+d/2 (yb)
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=ra, radius2=rb, depth=(yb - ya)
    )
    rot = Matrix.Rotation(-math.pi * 0.5, 4, 'X')
    for v in bm.verts:
        co = rot @ v.co
        v.co.x = cx + co.x
        v.co.y = 0.5 * (ya + yb) + co.y
        v.co.z = cz + co.z
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return link_obj(bm, name, col)


def apply_bool(target, cutter, op='DIFFERENCE', solver='MANIFOLD', remove_cutter=True):
    bpy.ops.object.select_all(action='DESELECT')
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    mod = target.modifiers.new(name=f"Bool_{op}", type='BOOLEAN')
    mod.operation = op
    mod.solver = solver
    mod.object = cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if remove_cutter:
        bpy.data.objects.remove(cutter, do_unlink=True)


def check_manifold(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    loose = sum(1 for v in bm.verts if not v.link_edges)
    vol = bm.calc_volume()
    bm.free()
    bb = [obj.matrix_world @ Vector(b) for b in obj.bound_box]
    xs = [p.x for p in bb]; ys = [p.y for p in bb]; zs = [p.z for p in bb]
    return {
        "name": obj.name,
        "verts": len(obj.data.vertices),
        "faces": len(obj.data.polygons),
        "non_manifold_edges": non_man,
        "loose_verts": loose,
        "volume_mm3": round(vol, 2),
        "bounds_mm": {
            "x": [round(min(xs), 2), round(max(xs), 2)],
            "y": [round(min(ys), 2), round(max(ys), 2)],
            "z": [round(min(zs), 2), round(max(zs), 2)],
        }
    }


def duplicate_to_print(src_obj, new_name, print_col, rotate_euler, display_xy=(0.0, 0.0), ref_transform=None):
    mesh_copy = src_obj.data.copy()
    obj = bpy.data.objects.new(new_name, mesh_copy)
    print_col.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if ref_transform is None:
        rot_mat = Euler(rotate_euler, 'XYZ').to_matrix().to_4x4()
        bm.transform(rot_mat)
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        cx = 0.5 * (min(xs) + max(xs))
        cy = 0.5 * (min(ys) + max(ys))
        min_z = min(zs)
    else:
        rot_mat, cx, cy, min_z = ref_transform
        bm.transform(rot_mat)
    for v in bm.verts:
        v.co.x += -cx
        v.co.y += -cy
        v.co.z += -min_z
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    obj.location = (display_xy[0], display_xy[1], 0.0)
    bpy.context.view_layer.update()
    return obj, (rot_mat, cx, cy, min_z)


def make_revolved_y(cx, cz, profile_yr, name, col, mat=None, segs=36):
    """Build a closed manifold solid of revolution along Y from [(y, r), ...] ordered monotonically."""
    bm = bmesh.new()
    rings = []
    for (py, pr) in profile_yr:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * (i / segs)
            ring.append(bm.verts.new((cx + pr * math.cos(a), py, cz + pr * math.sin(a))))
        rings.append(ring)
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    for r_i in range(len(rings) - 1):
        r0, r1 = rings[r_i], rings[r_i + 1]
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new([r0[i], r0[j], r1[j], r1[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return link_obj(bm, name, col, mat)


# ==============================================================================
# Build 1: Simple Rounded Box Body (Gehaeuse_Korpus)
# Prints flat on its back (Y_BACK_OUT = +6.40) with ZERO supports!
# ==============================================================================

def build_body(col_asm, col_tmp, mat_body):
    cz_mid = 0.5 * (Z_BOT_OUT + Z_TOP_OUT)
    out_w = 2.0 * OUTER_HALF_W
    out_h = Z_TOP_OUT - Z_BOT_OUT

    # Outer Box: Front at Y=-9.20 (flat), Back at Y=+6.40 (1.40 mm rounded bevel)
    body = rounded_box_loft_y(
        0.0, cz_mid, out_w, out_h, OUTER_R_XZ,
        Y_BODY_FRONT, Y_BACK_OUT, r_fillet_min=0.0, r_fillet_max=EDGE_FILLET,
        name="Gehaeuse_Korpus", col=col_asm, mat=mat_body, corner_segs=10
    )

    # Inner PCB Cavity: Y in [-11.20 .. +4.20]
    in_w = 2.0 * INNER_HALF_W
    in_h = Z_TOP_IN - Z_BOT_IN
    cz_in = 0.5 * (Z_BOT_IN + Z_TOP_IN)
    pts_in_xz = rounded_rect_pts_2d(0.0, cz_in, in_w, in_h, INNER_R_XZ, segs=8)
    cut_cav = poly_extrude_y(pts_in_xz, Y_BODY_FRONT - 2.0, Y_BP_FRONT, "cut_cav", col_tmp)
    apply_bool(body, cut_cav, 'DIFFERENCE')

    # M2 Heat-Set Insert Standoff Bosses at H1 & H2 (Y = +1.60 .. +4.50)
    for (bx, bz, br, bname) in [(H1_X, H1_Z, H1_BOSS_R, "H1"), (H2_X, H2_Z, H2_BOSS_R, "H2")]:
        boss = make_cylinder_y(bx, bz, Y_PCB_BACK, Y_BP_FRONT + 0.3, br, f"add_boss_{bname}", col_tmp)
        apply_bool(body, boss, 'UNION')
        hole = make_cylinder_y(bx, bz, Y_PCB_BACK - 0.4, Y_PCB_BACK + M2_HOLE_DEPTH, M2_HOLE_R, f"cut_m2_{bname}", col_tmp)
        apply_bool(body, hole, 'DIFFERENCE')
        cham = make_cone_y(bx, bz, Y_PCB_BACK - 0.05, Y_PCB_BACK + 0.45, M2_HOLE_R + 0.45, M2_HOLE_R, f"cut_m2c_{bname}", col_tmp)
        apply_bool(body, cham, 'DIFFERENCE')

    # Top PCB Rear Support Pads (Left & Right at Z=36.0..39.2, Y=+1.60..+4.50)
    for pad_x0, pad_x1, pname in [(-16.90, -13.10, "TL"), (+13.10, +16.90, "TR")]:
        pad = make_box(pad_x0, pad_x1, Y_PCB_BACK, Y_BP_FRONT + 0.3, 36.0, 39.2, f"add_topsup_{pname}", col_tmp)
        apply_bool(body, pad, 'UNION')

    # Rear BME680 (U3) Thermal Partition Chamber Walls on Left (Y = +1.80 .. +4.50)
    y_bme_0 = Y_PCB_BACK + 0.20  # +1.80
    y_bme_1 = Y_BP_FRONT + 0.3
    for part in [
        make_box(-16.90, -8.90, y_bme_0, y_bme_1, 22.05, 22.95, "bme_rear_top", col_tmp),
        make_box(-16.90, -8.90, y_bme_0, y_bme_1, 16.05, 16.95, "bme_rear_bot", col_tmp),
        make_box( -9.80, -8.90, y_bme_0, y_bme_1, 16.05, 22.95, "bme_rear_vrt", col_tmp),
    ]:
        apply_bool(body, part, 'UNION')

    # Pin Relief Pockets in inner back floor under J2 THT pins (+1.0 mm -> 3.60 mm total) and J1 shield tabs (+0.8 mm -> 3.40 mm)
    j2_relief = make_box(+8.0, +14.8, Y_BP_FRONT - 0.3, Y_BP_FRONT + 1.00, 4.2, 6.8, "cut_j2_relief", col_tmp)
    j1_relief = make_box(-7.8, +2.3,  Y_BP_FRONT - 0.3, Y_BP_FRONT + 0.80, 2.2, 8.8, "cut_j1_relief", col_tmp)
    apply_bool(body, j2_relief, 'DIFFERENCE')
    apply_bool(body, j1_relief, 'DIFFERENCE')

    # Bottom USB-C Cutout centered at J1 (X = -2.75, Y = -1.60), 12.2 x 7.2 mm, R = 2.0 mm
    usbc_pts = rounded_rect_pts_2d(J1_X, -1.60, 12.20, 7.20, 2.00, segs=8)
    cut_usbc = poly_extrude_z(usbc_pts, Z_BOT_OUT - 0.5, Z_BOT_IN + 0.5, "cut_usbc", col_tmp)
    apply_bool(body, cut_usbc, 'DIFFERENCE')

    # BME680 Left Side Convection Slots (X in [-19.2..-16.5], Y centered around U3 = [-5.3..+2.2])
    for idx, vy in enumerate([-5.3, -2.8, -0.3, +2.2]):
        pts_v = rounded_rect_pts_2d(vy, U3_Z, 1.25, 4.80, 0.55, segs=6)
        bm_s = bmesh.new()
        v0 = [bm_s.verts.new((-OUTER_HALF_W - 0.5, sy, sz)) for (sy, sz) in pts_v]
        v1 = [bm_s.verts.new((-INNER_HALF_W + 0.5, sy, sz)) for (sy, sz) in pts_v]
        bm_s.faces.new(list(reversed(v0)))
        bm_s.faces.new(v1)
        n = len(pts_v)
        for i in range(n):
            j = (i + 1) % n
            bm_s.faces.new([v0[i], v0[j], v1[j], v1[i]])
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        apply_bool(body, link_obj(bm_s, f"cut_bme_sidevent_{idx}", col_tmp), 'DIFFERENCE')

    # Subtle matching Upper-Right Exhaust Vents (away from U3: Z=39.8..43.8)
    for idx, vy in enumerate([-3.8, -1.3, +1.2]):
        pts_v = rounded_rect_pts_2d(vy, 41.8, 1.25, 4.00, 0.55, segs=6)
        bm_s = bmesh.new()
        v0 = [bm_s.verts.new((+INNER_HALF_W - 0.5, sy, sz)) for (sy, sz) in pts_v]
        v1 = [bm_s.verts.new((+OUTER_HALF_W + 0.5, sy, sz)) for (sy, sz) in pts_v]
        bm_s.faces.new(list(reversed(v0)))
        bm_s.faces.new(v1)
        n = len(pts_v)
        for i in range(n):
            j = (i + 1) % n
            bm_s.faces.new([v0[i], v0[j], v1[j], v1[i]])
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        apply_bool(body, link_obj(bm_s, f"cut_exhaust_vent_{idx}", col_tmp), 'DIFFERENCE')

    # 4 Snap-Fit Retention Pockets in Left & Right Inner Walls with 45° self-supporting roof (-Y is UP in back-down print!)
    for sx in (-1.0, +1.0):
        for idx, (z0, z1) in enumerate(CLIP_Z_RANGES):
            cz0, cz1 = z0 - 0.4, z1 + 0.4
            pts_xy = [
                (sx * (INNER_HALF_W - 0.3), -4.90),
                (sx * POCKET_X_END,         -4.90),
                (sx * POCKET_X_END,         -6.80),
                (sx * (INNER_HALF_W - 0.3), -7.70),
            ]
            if sx > 0:
                pts_xy = list(reversed(pts_xy))
            pkt = poly_extrude_z(pts_xy, cz0, cz1, f"cut_snappocket_{sx}_{idx}", col_tmp)
            apply_bool(body, pkt, 'DIFFERENCE')

    return body


# ==============================================================================
# Build 2: Matching Rounded Front Lid (Deckel_Front)
# Prints flat face-down (Y_LID_FRONT = -10.80) with ZERO supports!
# ==============================================================================

def build_lid_base(col_asm, col_tmp, mat_lid, name="Deckel_Front"):
    cz_mid = 0.5 * (Z_BOT_OUT + Z_TOP_OUT)
    out_w = 2.0 * OUTER_HALF_W
    out_h = Z_TOP_OUT - Z_BOT_OUT

    # Lid Face matching Body's exact R=3.20 mm X-Z corners + smooth 1.40 mm rounded front edge at Y_LID_FRONT (-10.80)
    lid = rounded_box_loft_y(
        0.0, cz_mid, out_w, out_h, OUTER_R_XZ,
        Y_LID_FRONT, Y_BODY_FRONT, r_fillet_min=EDGE_FILLET, r_fillet_max=0.0,
        name=name, col=col_asm, mat=mat_lid, corner_segs=10
    )

    # Inner Registration Lip / Skirt (Y = -9.30 .. -7.80, 0.25 mm slip clearance inside cavity)
    sk_out = INNER_HALF_W - 0.25   # 16.55
    sk_in = sk_out - 0.90          # 15.65 (LD2410 stops at +14.85 -> 0.80 mm clear!)
    y_sk0, y_sk1 = Y_BODY_FRONT - 0.1, Y_BODY_FRONT + 1.4  # -9.30 .. -7.80

    for sk in [
        make_box(-13.8, +13.8, y_sk0, y_sk1, Z_TOP_IN - 1.2, Z_TOP_IN - 0.25, "sk_top", col_tmp),
        make_box(-13.8, J1_X - 6.5, y_sk0, y_sk1, Z_BOT_IN + 0.25, Z_BOT_IN + 1.15, "sk_bot_l", col_tmp),
        make_box(J1_X + 6.5, +13.8, y_sk0, y_sk1, Z_BOT_IN + 0.25, Z_BOT_IN + 1.15, "sk_bot_r", col_tmp),
        make_box(+sk_in, +sk_out, y_sk0, y_sk1, 13.0, 30.5, "sk_r_mid", col_tmp),
        make_box(-sk_out, -sk_in, y_sk0, y_sk1, 24.5, 31.0, "sk_l_hi", col_tmp),
    ]:
        apply_bool(lid, sk, 'UNION')

    # 4 Reinforced Cantilever Snap-Fit Hooks with 45° root gusset (prints face-down with <=45° slopes!)
    for sx in (-1.0, +1.0):
        for idx, (z0, z1) in enumerate(CLIP_Z_RANGES):
            prof_xy = [
                (sx * (CLIP_X_INNER - 0.40),          Y_BODY_FRONT - 0.1),
                (sx * CLIP_X_OUTER,                   Y_BODY_FRONT - 0.1),
                (sx * CLIP_X_OUTER,                   -7.25),
                (sx * (CLIP_X_OUTER + CLIP_BARB_OUT), -6.75),
                (sx * (CLIP_X_OUTER + CLIP_BARB_OUT), -5.95),
                (sx * CLIP_X_INNER,                   -5.05),
                (sx * CLIP_X_INNER,                   -8.40),
            ]
            if sx > 0:
                prof_xy = list(reversed(prof_xy))
            hook = poly_extrude_z(prof_xy, z0, z1, f"add_snap_{sx}_{idx}", col_tmp)
            apply_bool(lid, hook, 'UNION')

    # Top-Left PCB Hold-Down Pad (>=1.5 mm clear of Left-Top Snap Clip!)
    hold_pin = make_box(-14.2, -11.5, Y_BODY_FRONT - 0.2, -0.25, 37.4, 39.0, "add_pcb_hold_tl", col_tmp)
    apply_bool(lid, hold_pin, 'UNION')

    # BME680 (U3) Front Baffle Chamber Walls on Lid (Y = -9.40 .. -0.20, aligned with PCB thermal slot!)
    for part in [
        make_box(-16.55, -8.90, Y_BODY_FRONT - 0.2, -0.20, 22.05, 22.95, "bme_lid_top", col_tmp),
        make_box( -9.80, -8.90, Y_BODY_FRONT - 0.2, -0.20, 16.05, 22.95, "bme_lid_vrt", col_tmp),
        make_box(-16.55, -8.90, Y_BODY_FRONT - 0.2, -0.25, 16.05, 16.95, "bme_lid_bot", col_tmp),
    ]:
        apply_bool(lid, part, 'UNION')

    # BH1750 (U4) Stray-Light & Air-Seal Collar (Y = -9.40 .. -1.40)
    u4_collar = make_box(-14.25, -9.25, Y_BODY_FRONT - 0.2, -1.40, 12.30, 16.10, "u4_collar", col_tmp)
    apply_bool(lid, u4_collar, 'UNION')
    u4_in = make_box(-13.45, -10.05, Y_BODY_FRONT - 0.2, -1.20, 13.10, 15.30, "cut_u4_in", col_tmp)
    apply_bool(lid, u4_in, 'DIFFERENCE')

    # BH1750 45° Flared Optical Window through Front Lid Face (narrow inside -> wider outside!)
    u4_flare = make_frustum_rect_y(
        U4_X - 1.90, U4_X + 1.90, U4_Z - 1.30, U4_Z + 1.30, Y_BODY_FRONT + 0.2,
        U4_X - 3.60, U4_X + 3.60, U4_Z - 3.00, U4_Z + 3.00, Y_LID_FRONT - 0.2,
        0.6, 1.2, "cut_u4_flare", col_tmp
    )
    apply_bool(lid, u4_flare, 'DIFFERENCE')

    # 3 Front BME680 Ventilation Pill Slots directly over U3
    for idx, vx in enumerate([-14.4, -12.6, -10.8]):
        pts_v = rounded_rect_pts_2d(vx, U3_Z, 1.00, 4.20, 0.45, segs=6)
        cut_v = poly_extrude_y(pts_v, Y_LID_FRONT - 0.3, Y_BODY_FRONT + 0.3, f"cut_bme_fvent_{idx}", col_tmp)
        apply_bool(lid, cut_v, 'DIFFERENCE')

    # Subtle pry notch on bottom-right seam for easy opening
    pry = make_box(+8.0, +13.5, Y_BODY_FRONT - 1.0, Y_BODY_FRONT + 0.4, Z_BOT_OUT - 0.2, Z_BOT_OUT + 1.0, "cut_pry_notch", col_tmp)
    apply_bool(lid, pry, 'DIFFERENCE')

    return lid


def build_lid_variants(col_asm, col_tmp, mat_lid, mat_lightpipe):
    # Variant 1: Single-color blind diffusor pocket (0.40 mm solid outer wall over D2)
    lid_diff = build_lid_base(col_asm, col_tmp, mat_lid, name="Deckel_Diffusor")
    cut_diff = make_cylinder_y(D2_X, D2_Z, Y_BODY_FRONT + 0.3, Y_LID_FRONT + 0.40, 1.80, "cut_d2_diffusor", col_tmp, segs=36)
    apply_bool(lid_diff, cut_diff, 'DIFFERENCE')

    # Variant 2: Multimaterial AMS shell + flush transparent lightpipe (prints face-down, zero supports!)
    lid_ams = build_lid_base(col_asm, col_tmp, mat_lid, name="Deckel_AMS_Shell")
    cut_lp = make_revolved_y(
        D2_X, D2_Z,
        [(Y_LID_FRONT - 0.30, 1.50), (-9.80, 1.50), (-9.50, 1.80), (-2.40, 1.80)],
        "cut_d2_ams_hole", col_tmp, segs=36
    )
    apply_bool(lid_ams, cut_lp, 'DIFFERENCE')

    lightpipe = make_revolved_y(
        D2_X, D2_Z,
        [(Y_LID_FRONT, 1.50), (-9.80, 1.50), (-9.50, 1.80), (-2.50, 1.80)],
        "Deckel_AMS_Lightpipe", col_asm, mat=mat_lightpipe, segs=36
    )

    return lid_diff, lid_ams, lightpipe


# ==============================================================================
# Build 3: Exact Reference PCB + Components Assembly (Visual Verification Only)
# Front faces -Y, Back faces +Y (matches KiCad F.Cu front view!)
# ==============================================================================

def build_reference_pcb(col_ref):
    mat_pcb  = make_material("Ref_PCB_Black", (0.04, 0.045, 0.05, 1.0), roughness=0.4)
    mat_rf   = make_material("Ref_Metal", (0.72, 0.74, 0.78, 1.0), metallic=0.85, roughness=0.25)
    mat_ic   = make_material("Ref_IC_Dark", (0.08, 0.08, 0.09, 1.0), roughness=0.35)
    mat_ant  = make_material("Ref_Antenna_PCB", (0.14, 0.28, 0.16, 1.0), roughness=0.5)
    mat_gold = make_material("Ref_Gold", (0.85, 0.65, 0.18, 1.0), metallic=0.9, roughness=0.2)
    mat_rad  = make_material("Ref_Radar_Blue", (0.07, 0.22, 0.48, 1.0), roughness=0.45)

    pcb_pts = rounded_rect_pts_2d(0.0, 0.5 * PCB_H, PCB_W, PCB_H, PCB_CORNER_R, segs=8)
    pcb = poly_extrude_y(pcb_pts, Y_PCB_FRONT, Y_PCB_BACK, "REF_PCB_Main", col_ref, mat_pcb)
    for hx, hz, hname in [(H1_X, H1_Z, "h1"), (H2_X, H2_Z, "h2")]:
        apply_bool(pcb, make_cylinder_y(hx, hz, Y_PCB_FRONT - 0.5, Y_PCB_BACK + 0.5, 1.10, f"tmp_{hname}", col_ref), 'DIFFERENCE')
    slot_top = make_box(kicad_to_x(100.0)-0.3, kicad_to_x(106.9), Y_PCB_FRONT-0.3, Y_PCB_BACK+0.3, kicad_to_z(122.0), kicad_to_z(121.0), "st", col_ref)
    slot_vrt = make_box(kicad_to_x(105.9), kicad_to_x(106.9), Y_PCB_FRONT-0.3, Y_PCB_BACK+0.3, kicad_to_z(128.0), kicad_to_z(121.0), "sv", col_ref)
    slot_bot = make_box(kicad_to_x(103.0), kicad_to_x(106.9), Y_PCB_FRONT-0.3, Y_PCB_BACK+0.3, kicad_to_z(128.0), kicad_to_z(127.0), "sb", col_ref)
    for sp in [slot_top, slot_vrt, slot_bot]:
        apply_bool(pcb, sp, 'DIFFERENCE')

    u2_x0, u2_x1 = kicad_to_x(105.25), kicad_to_x(120.75)
    make_box(u2_x0, u2_x1, -0.80, 0.0, kicad_to_z(104.80), kicad_to_z(100.45), "REF_U2_Antenna_Overhang", col_ref, mat_ant)
    make_box(u2_x0 + 0.3, u2_x1 - 0.3, -2.40, 0.0, kicad_to_z(120.55), kicad_to_z(105.00), "REF_U2_ESP32_Shield", col_ref, mat_rf)
    make_box(U3_X - 1.5, U3_X + 1.5, -1.00, 0.0, U3_Z - 1.5, U3_Z + 1.5, "REF_U3_BME680", col_ref, mat_rf)
    make_box(U4_X - 1.35, U4_X + 1.35, -0.75, 0.0, U4_Z - 0.85, U4_Z + 0.85, "REF_U4_BH1750", col_ref, mat_ic)
    make_box(J1_X - 4.47, J1_X + 4.47, -3.21, 0.0, 0.20, 7.50, "REF_J1_USBC", col_ref, mat_rf)
    make_box(kicad_to_x(102.95), kicad_to_x(106.05), -1.60, 0.0, kicad_to_z(135.80), kicad_to_z(133.20), "REF_SW1_RESET", col_ref, mat_ic)
    make_box(kicad_to_x(119.35), kicad_to_x(122.45), -1.60, 0.0, kicad_to_z(135.80), kicad_to_z(133.20), "REF_SW2_BOOT", col_ref, mat_ic)
    make_box(kicad_to_x(123.2), kicad_to_x(123.8), -0.50, 0.0, kicad_to_z(130.0), kicad_to_z(129.0), "REF_D1_LED", col_ref, mat_gold)
    make_box(kicad_to_x(100.75), kicad_to_x(104.25), -1.90, 0.0, kicad_to_z(110.75), kicad_to_z(107.05), "REF_D2_SK6812_RGBW", col_ref, mat_gold)
    make_box(kicad_to_x(127.30), kicad_to_x(128.70), -1.00, 0.0, kicad_to_z(123.30), kicad_to_z(120.70), "REF_D3_1N4148WS", col_ref, mat_ic)

    j2_cx = kicad_to_x(127.10)  # +11.35 (RIGHT!)
    j2_cz = kicad_to_z(138.50)  # +5.50  (BOTTOM!)
    make_box(j2_cx - 3.3, j2_cx + 3.3, -4.30, 0.0, j2_cz - 1.25, j2_cz + 1.25, "REF_J2_PinSocket", col_ref, mat_ic)
    make_box(j2_cx - 2.8, j2_cx + 2.8, Y_PCB_BACK, Y_PCB_BACK + 2.2, j2_cz - 0.3, j2_cz + 0.3, "REF_J2_THT_Pins", col_ref, mat_gold)
    make_box(j2_cx - 3.50, j2_cx + 3.50, -6.20, -5.20, 3.80, 38.80, "REF_LD2410_PCB", col_ref, mat_rad)
    make_box(j2_cx - 3.20, j2_cx + 3.20, -8.20, -6.20, 6.00, 37.50, "REF_LD2410_Antennas_Shield", col_ref, mat_gold)


# ==============================================================================
# Run Full Build, Audit Manifold & Intersections, Export STL + Blend
# ==============================================================================

setup_scene()
col_asm   = get_or_create_collection("01_Assembly_View")
col_ref   = get_or_create_collection("02_Reference_PCB_Assembly")
col_print = get_or_create_collection("03_Print_Bed_Ready")
col_tmp   = get_or_create_collection("_tmp")

mat_body = make_material("Mat_PETG_Anthracite", (0.12, 0.13, 0.15, 1.0), roughness=0.38)
mat_lid  = make_material("Mat_PETG_Slate",      (0.24, 0.26, 0.30, 1.0), roughness=0.35)
mat_lp   = make_material("Mat_Lightpipe_Clear", (0.85, 0.95, 1.00, 1.0), roughness=0.15)

body = build_body(col_asm, col_tmp, mat_body)
lid_diff, lid_ams, lightpipe = build_lid_variants(col_asm, col_tmp, mat_lid, mat_lp)
# Hide AMS assembly copies in 3D view so they don't z-fight with Deckel_Diffusor in assembly view
lid_ams.hide_set(True)
lightpipe.hide_set(True)
build_reference_pcb(col_ref)
bpy.data.collections.remove(col_tmp)

# Print-Bed Orientation (zero supports, ZERO mirroring!):
# Body: rotate X=-90° -> flat back (Y=+6.40) at Z=0, Antenne (+Z) at +Y (TOP), BME680 (-X) at LEFT!
# Lid : rotate X=+90° -> flat front face (Y=-10.80) at Z=0, inside features face UP!
body_print, _ = duplicate_to_print(body, "Gehaeuse_Korpus_PRINT", col_print, (-math.pi * 0.5, 0.0, 0.0), display_xy=(50.0, 0.0))
lid_diff_print, _ = duplicate_to_print(lid_diff, "Deckel_Diffusor_PRINT", col_print, (+math.pi * 0.5, 0.0, 0.0), display_xy=(98.0, 0.0))
lid_ams_print, ams_tf = duplicate_to_print(lid_ams, "Deckel_AMS_Shell_PRINT", col_print, (+math.pi * 0.5, 0.0, 0.0), display_xy=(146.0, 0.0))
lightpipe_print, _ = duplicate_to_print(lightpipe, "Deckel_AMS_Lightpipe_PRINT", col_print, (+math.pi * 0.5, 0.0, 0.0), display_xy=(146.0, 0.0), ref_transform=ams_tf)

body_print.data.materials.clear();      body_print.data.materials.append(mat_body)
lid_diff_print.data.materials.clear();  lid_diff_print.data.materials.append(mat_lid)
lid_ams_print.data.materials.clear();   lid_ams_print.data.materials.append(mat_lid)
lightpipe_print.data.materials.clear(); lightpipe_print.data.materials.append(mat_lp)

audit_body      = check_manifold(body_print)
audit_lid_diff  = check_manifold(lid_diff_print)
audit_lid_ams   = check_manifold(lid_ams_print)
audit_lightpipe = check_manifold(lightpipe_print)

def true_intersect_volume(obj_a, obj_b):
    m_a = obj_a.data.copy()
    o_a = bpy.data.objects.new("_tmp_vol", m_a)
    bpy.context.scene.collection.objects.link(o_a)
    mod = o_a.modifiers.new("I", 'BOOLEAN')
    mod.operation = 'INTERSECT'
    mod.solver = 'MANIFOLD'
    mod.object = obj_b
    bpy.ops.object.select_all(action='DESELECT')
    o_a.select_set(True)
    bpy.context.view_layer.objects.active = o_a
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bm = bmesh.new()
    bm.from_mesh(o_a.data)
    vol = bm.calc_volume()
    bm.free()
    bpy.data.objects.remove(o_a, do_unlink=True)
    bpy.data.meshes.remove(m_a)
    return round(vol, 4)

vol_checks = {
    "body_vs_lid_diffusor": true_intersect_volume(body, lid_diff),
    "body_vs_lid_ams": true_intersect_volume(body, lid_ams),
    "ams_shell_vs_lightpipe": true_intersect_volume(lid_ams, lightpipe),
    "body_vs_lightpipe": true_intersect_volume(body, lightpipe),
}
for ref_obj in col_ref.objects:
    vb  = true_intersect_volume(ref_obj, body)
    vld = true_intersect_volume(ref_obj, lid_diff)
    vla = true_intersect_volume(ref_obj, lid_ams)
    vlp = true_intersect_volume(ref_obj, lightpipe)
    if vb > 0 or vld > 0 or vla > 0 or vlp > 0:
        vol_checks[ref_obj.name] = {"vs_body": vb, "vs_lid_diff": vld, "vs_lid_ams": vla, "vs_lightpipe": vlp}

os.makedirs(EXPORT_DIR, exist_ok=True)
stl_body_path      = os.path.join(EXPORT_DIR, "esp32_multisensor_korpus.stl")
stl_diff_path      = os.path.join(EXPORT_DIR, "esp32_multisensor_deckel_diffusor.stl")
stl_ams_shell_path = os.path.join(EXPORT_DIR, "esp32_multisensor_deckel_ams_shell.stl")
stl_ams_lp_path    = os.path.join(EXPORT_DIR, "esp32_multisensor_deckel_ams_lightpipe.stl")
blend_path         = os.path.join(EXPORT_DIR, "esp32-multisensor_case.blend")

def export_single_stl(obj, path, zero_origin=True):
    saved_loc = tuple(obj.location)
    if zero_origin:
        obj.location = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.stl_export(
        filepath=path,
        check_existing=False,
        export_selected_objects=True,
        global_scale=1.0,
        use_scene_unit=False,
        ascii_format=False,
        apply_modifiers=True,
    )
    obj.location = saved_loc
    bpy.context.view_layer.update()

export_single_stl(body_print,      stl_body_path)
export_single_stl(lid_diff_print,  stl_diff_path)
export_single_stl(lid_ams_print,   stl_ams_shell_path)
export_single_stl(lightpipe_print, stl_ams_lp_path)
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

result = {
    "audit_body": audit_body,
    "audit_lid_diffusor": audit_lid_diff,
    "audit_lid_ams_shell": audit_lid_ams,
    "audit_lightpipe": audit_lightpipe,
    "true_volume_intersections_mm3": vol_checks,
    "stl_body": stl_body_path,
    "stl_deckel_diffusor": stl_diff_path,
    "stl_deckel_ams_shell": stl_ams_shell_path,
    "stl_deckel_ams_lightpipe": stl_ams_lp_path,
    "blend_file": blend_path,
}
