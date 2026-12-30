# Blender for archviz — building through the MCP

Read this before the first `mcp__blender__execute_blender_code` call on a
project. Everything here exists because it was learned the expensive way.

## Contents

1. Session hygiene and idempotence
2. Units and the scene skeleton
3. Collection convention
4. Parametric walls and openings
5. Materials — clay mode and real mode
6. Lighting
7. Cameras in Blender
8. Verification pass
9. Export settings

---

## 1. Session hygiene and idempotence

The Blender MCP runs code inside a live Blender session, and everything you
create persists between calls. A script that assumes an empty scene works once
and then quietly duplicates geometry on every revision — and revisions are the
normal case in this work, not the exception.

Open every build script with a purge of its own collection:

```python
import bpy

def fresh_collection(name, parent=None):
    """Delete the collection and everything in it, then recreate it empty."""
    col = bpy.data.collections.get(name)
    if col:
        for ob in list(col.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        for child in list(col.children):
            bpy.data.collections.remove(child)
        bpy.data.collections.remove(col)
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col
```

Then every stage of the build is safe to re-run in isolation. When the architect
says "make the windows taller", you re-run the openings stage, not the project.

Orphaned mesh data accumulates across many rebuilds and bloats the file. Purge
periodically:

```python
bpy.ops.outliner.orphans_purge(do_recursive=True)
```

## 2. Units and the scene skeleton

```python
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'METERS'
scene.unit_settings.scale_length = 1.0     # 1 Blender unit = 1 metre
scene.render.engine = 'CYCLES'             # 'BLENDER_EEVEE_NEXT' for fast looks
```

`scale_length` is the setting that silently ruins a project. If it is anything
other than 1.0, every dimension you type means something else, and the error
only becomes visible in Unreal.

## 3. Collection convention

Structure by what the architect thinks in, so a revision request maps to exactly
one collection:

```
Project/
  L0_Structure/      slabs, columns, load-bearing walls
  L0_Partitions/     internal non-structural walls
  L0_Openings/       window and door cutters plus frames
  L1_Structure/
  ...
  Roof/
  Circulation/       stairs, ramps, lift core
  Context/           terrain, neighbours, roads, vegetation
  Furniture/
  Cameras/
```

Name objects `<level>_<element>_<index>`: `L0_WALL_004`, `L1_WIN_012`. Unreal
inherits these names, and a level outliner full of `Cube.031` is unworkable when
the architect asks to change one specific wall.

## 4. Parametric walls and openings

Model a wall as a solid box, not a plane. Planes have no thickness, which breaks
both Nanite shading and any interior shot where a reveal is visible at a window.

```python
def wall(name, start, end, height, thickness, col):
    """Wall from start to end (2D metres), sitting on z=0."""
    import math
    (x1, y1), (x2, y2) = start, end
    length = math.dist((x1, y1), (x2, y2))
    angle = math.atan2(y2 - y1, x2 - x1)

    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.name = name
    ob.scale = (length, thickness, height)
    ob.location = ((x1 + x2) / 2, (y1 + y2) / 2, height / 2)
    ob.rotation_euler = (0, 0, angle)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    for c in ob.users_collection:
        c.objects.unlink(ob)
    col.objects.link(ob)
    return ob
```

Cut openings with boolean cutters kept in their own collection, so the architect
can move a window without the wall being rebuilt:

```python
def opening(wall_ob, centre_xy, sill, head, width, cutters_col):
    cx, cy = centre_xy
    depth = max(wall_ob.dimensions) * 2      # overshoot so the cut is clean
    bpy.ops.mesh.primitive_cube_add(size=1)
    cutter = bpy.context.object
    cutter.name = wall_ob.name + "_CUT"
    cutter.scale = (width, depth, head - sill)
    cutter.location = (cx, cy, (sill + head) / 2)
    cutter.rotation_euler = wall_ob.rotation_euler
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    mod = wall_ob.modifiers.new(name=cutter.name, type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = cutter
    mod.solver = 'EXACT'
    cutter.display_type = 'WIRE'
    cutter.hide_render = True
    for c in cutter.users_collection:
        c.objects.unlink(cutter)
    cutters_col.objects.link(cutter)
    return cutter
```

Standing dimensions, when the architect has not stated otherwise: door head
2.10 m, window head 2.10 m, window sill 0.90 m (0.45 m for a bedroom, 1.60 m for
a bathroom), floor-to-floor 3.00–3.20 m residential, slab 0.20 m, exterior wall
0.20–0.30 m, internal partition 0.10–0.12 m. State the assumption in the Build
Spec rather than burying it in geometry.

Booleans fail on coplanar faces. If a cut produces nothing or produces garbage,
nudge the cutter 1 mm past the wall face on both sides — this is nearly always
the cause.

## 5. Materials — clay mode and real mode

**Clay:** one material, applied to everything. Roughness high, base colour just
off pure white so the render does not clip.

```python
def clay_material():
    mat = bpy.data.materials.get("CLAY") or bpy.data.materials.new("CLAY")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.85, 0.84, 0.82, 1)
    bsdf.inputs["Roughness"].default_value = 0.75
    return mat
```

Pure white (1.0) blows out under any strong sun and destroys the shadow reading
that clay mode exists to show.

**Real:** PBR, one material per surface family. Fetch textures rather than
authoring them — `mcp__blender__search_polyhaven_assets` with `asset_type:
"textures"`, then `download_polyhaven_asset`, then `set_texture`.

Roughness values that read as real: polished stone 0.15, honed concrete 0.55,
plaster 0.75, brushed metal 0.35, glass 0.05, timber 0.45. Glass also needs
transmission near 1.0 and IOR 1.45 — glass with no transmission is the fastest
way to make a building look like a toy.

Texture scale is a common tell: a stone texture set at the wrong scale gives a
building a doll's-house feel. Set the mapping so one texture tile equals its
real-world size — a 2 m brick texture across a 10 m wall repeats five times, not
once.

## 6. Lighting

Get the sun angle from `scripts/sun.py`, then:

```python
bpy.ops.object.light_add(type='SUN')
sun = bpy.context.object
sun.data.angle = 0.00918          # ~0.53 deg, the sun's real angular size
sun.data.energy = 3.0             # 2-5 for clear daylight
sun.rotation_euler = [math.radians(a) for a in blender_sun_rotation_euler_deg]
```

`data.angle` controls shadow softness and is the difference between shadows that
look photographed and shadows with a knife edge. The real value is ~0.53
degrees; anything much larger reads as an overcast day.

For sky, use the Nishita sky texture on the world with the sun direction matched
to the lamp — a mismatch between sky sun and lamp sun produces a shadow that
disagrees with the visible sun, and it is instantly noticeable.

Interiors need a bounce source. A blank interior renders as a black hole because
no light reaches it: give windows real glass, place an area light outside each
main opening, and let the sky do the rest.

## 7. Cameras in Blender

```python
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.data.lens = 28                       # millimetres, real values only
cam.data.sensor_width = 36               # full frame
cam.data.shift_y = 0.10                  # rises the frame without tilting
cam.location = (x, y, 1.65)              # standing eye height
cam.rotation_euler = (math.radians(90), 0, math.radians(yaw))
```

An X rotation of exactly 90 degrees points the camera at the horizon and keeps
verticals vertical. Use `shift_y` to include more of the building above, which is
what a tilt-shift lens does in architectural photography. Tilting the camera
instead makes the building appear to lean backwards.

## 8. Verification pass

Before declaring the model done, run these and report the results:

```python
import bpy
issues = []
for ob in bpy.context.scene.objects:
    if ob.type != 'MESH':
        continue
    d = ob.dimensions
    if max(d) > 500 or (max(d) < 0.01 and ob.name not in ("",)):
        issues.append(f"{ob.name}: implausible size {tuple(round(v,2) for v in d)}")
    if ob.location.z < -0.01 and "FOUND" not in ob.name.upper():
        issues.append(f"{ob.name}: below ground at z={ob.location.z:.2f}")
    if any(abs(s - 1.0) > 1e-4 for s in ob.scale):
        issues.append(f"{ob.name}: unapplied scale {tuple(round(s,3) for s in ob.scale)}")
print("\n".join(issues) if issues else "geometry sanity: clean")
```

Then take `mcp__blender__get_viewport_screenshot` and look at it. Numbers catch
scale errors; only eyes catch a door in the wrong wall.

Drop a 1.8 m human-height reference cube in the scene during the whole build.
Every scale mistake becomes visible against it, and it costs nothing.

## 9. Export settings

Use `scripts/ue_bridge.py --emit-export`, which encodes all of this. If you must
export by hand, the settings that matter are: selection only, modifiers applied,
transforms applied, triangulated, a second UV channel for lightmaps, no cameras
or lights (Unreal gets its own), and no unit rescaling — the metres-to-
centimetres conversion belongs on the Unreal side and applying it twice yields a
building a hundred times too large.
