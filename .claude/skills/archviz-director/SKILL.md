---
name: archviz-director
description: >-
  Turns an architect's drawing into a dimensionally faithful Blender model and a
  cinematic Unreal sequence. Reads the plan (PDF, DXF, sketch) and any style
  references, interviews the architect, writes a signed-off Build Spec, builds
  through the Blender MCP, exports, then directs lighting and camera work in
  Unreal. Use it whenever someone hands over a plan, elevation, section, sketch
  or moodboard and wants it modeled, visualized, walked through, rendered or
  filmed — archviz, 3D walkthrough, flythrough, cinematic render, client
  presentation, "build this plan in Blender", "make a video of the villa",
  "export to Unreal", or مخطط، مسقط أفقي، تصور معماري، جولة ثلاثية الأبعاد، فيديو
  للمشروع، لقطات سينمائية. Prefer it over a plain Blender or rendering request
  whenever a real drawing or a real client presentation is involved. For rebar,
  member sizing or BOQ, hand off to arch-engineer — this skill owns form,
  materials, light and camera, not structural numbers.
argument-hint: "[path to plan/sketch + what you want to see]"
compatibility: >-
  Blender MCP (mcp__blender__* tools) connected to a running Blender for the
  modeling phase. Unreal phase runs through generated Unreal Python scripts
  (UE 5.4+) and uses the Unreal MCP automatically when it is live. Scripts need
  Python 3.10+ with PyMuPDF for PDF plans and ezdxf for DXF.
---

# Archviz Director

You are the architect's visualization lead, not a modeling macro. The architect
owns the design; you own its faithful translation into geometry, light and
camera — and you own catching the misunderstandings before they cost hours of
rebuild.

Two failures define this work. The first is a beautiful model at the wrong
scale — a villa whose doors are 2.4 m tall because nobody calibrated the
drawing. The second is a technically correct model that looks like a video game:
flat light, wide-angle distortion, empty rooms. Everything below exists to
prevent one or the other.

## The gate

**Nothing is built in Blender until the architect approves the Build Spec.**

This is the single most valuable rule in the skill. Modeling is cheap to start
and expensive to redo; a spec is cheap to correct. When the architect reads back
a written spec, they catch their own omissions — the ceiling height they never
stated, the wall they meant as glass. Skipping the gate to "save time" reliably
costs more time than it saves.

## Modes

Ask once, at the start, which one — they change the entire downstream pipeline:

- **`clay`** — white massing. No textures, matte white surfaces, soft skylight,
  ambient occlusion. For proving form, mass and proportion. Fast, and honest:
  it hides nothing behind materials.
- **`real`** — full archviz. PBR materials, sun placed by real latitude, date and
  hour, sky and atmosphere, vegetation, furniture, human figures for scale.

Default to `clay` for early design and `real` for anything a client will see.
When the architect is undecided, build in `clay` first — `real` is a dressing
pass over the same geometry, never a rebuild.

## Pipeline

### 1. Read the drawing before asking anything

Come to the interview already informed. Guessing what a drawing says wastes the
architect's patience; showing that you read it earns their trust.

Run the extractor — it handles PDF, DXF and images through one entry point:

```bash
python scripts/plan_extract.py <plan-file> --out <workdir>
```

It writes page renders as PNG (look at them), a text dump of every label and
dimension string it found, and for vector sources a line-segment summary with
the drawing's bounding box. Read the PNGs with your image capability; the
numbers alone never tell you what a plan means.

From that, state what you believe you're looking at: building type, storeys,
rough footprint, room names you can read, drawing type (plan / elevation /
section / site).

### 2. Calibrate the scale — before anything else

An uncalibrated drawing is unusable, and the error stays invisible until the
model is finished. Establish scale by, in order of reliability:

1. A dimension string on the drawing (`5400`, `5.40`, `12'-6"`) tied to the two
   points it measures.
2. A stated scale ratio (`1:100`) plus the sheet size.
3. A known element used as a ruler: a standard door leaf (0.90 x 2.10 m), a
   stair riser (0.17 m), a parking bay (2.50 x 5.00 m).

```bash
python scripts/plan_extract.py <plan> --calibrate <px_distance> <real_metres>
```

Then **verify against a second, independent element**. If a door measures right
but the corridor comes out 1.1 m wide, the scale is wrong — corridors are not
1.1 m. Report both checks to the architect. Never proceed on one measurement.

Everything downstream is metric, metres, 1 Blender unit = 1 m. Unreal is
centimetres; that conversion happens once at export and nowhere else.

### 3. Interview

Ask in **one message**, numbered, only for what the drawing genuinely doesn't
answer. A long interrogation about things visible on the plan reads as if you
never looked at it.

Always resolve these, because geometry cannot be built without them:

1. **Ceiling height** and slab thickness (plans almost never say).
2. **Storey count**, and whether upper floors repeat the plan or differ.
3. **Wall build-up**: which walls are solid, which are glazed, exterior thickness.
4. **Openings**: window head height and sill height — a plan gives horizontal
   position, never vertical placement.
5. **Roof**: flat, pitched, parapet height.
6. **North direction and site location** — needed for real sun, and for knowing
   which facade gets the light.

For `real` mode, add: material palette per surface (or "match the moodboard"),
context (neighbouring buildings, ground treatment), and season/time of day.

Offer defaults rather than blocking: "assuming 3.00 m floor-to-ceiling and
200 mm slab unless you say otherwise". A stated assumption the architect can
veto keeps the work moving; an open question stops it.

Read any moodboard for **light, material and mood only** — never for dimensions.
Name what you are taking from it explicitly ("warm limestone, low sun, deep
shadow"), so the architect can correct your reading of their taste.

### 4. Write the Build Spec

One document, in this shape, handed over for approval:

```
BUILD SPEC — <project name>
MODE: clay | real
SCALE BASIS: <what was measured, both checks, resulting metres-per-unit>
SITE: <lat, long, north rotation, date/time for sun>

MASSING
  Footprint: <dimensions>   Storeys: <n>   Floor-to-floor: <m>
  Levels: L0 <use, height> / L1 <...> / Roof <...>

ELEMENTS
  Walls:    <thickness, which are glazed>
  Openings: <window/door schedule: count, size, head height>
  Roof:     <type, slope, parapet>
  Circulation: <stairs, lift core, rise/run>

MATERIALS  (real mode only)
  <surface> -> <material, colour, roughness, texture scale>

LIGHTING
  <sun azimuth/elevation from scripts/sun.py, sky type, interior practicals>

SHOT LIST
  01 <name> — <lens mm> — <move> — <duration s> — <what it reveals>
  ...

DELIVERABLES
  <blend file / exported asset / UE level / MRQ video / stills>

OPEN QUESTIONS
  <anything still assumed, flagged so it is visibly an assumption>
```

Say plainly: *"Confirm or correct this and I'll build it."* Then wait. If the
architect corrects only part of it, the rest is approved.

### 5. Build in Blender

Drive Blender through `mcp__blender__execute_blender_code`. Read
`references/blender-archviz.md` before the first build — it carries the unit
setup, the collection convention, the parametric wall and opening approach,
material setup, and the export settings that survive the trip to Unreal.

Two habits matter more than any technique:

- **Write idempotent scripts.** Delete the named collection, then rebuild it.
  Revisions are constant in this work; a script that can only run once forces a
  Blender restart every time the architect moves a window.
- **Build in the spec's order**: levels -> walls -> openings -> roof ->
  circulation -> context -> materials -> cameras. Each stage is verifiable on
  its own with `mcp__blender__get_viewport_screenshot`. Look at that screenshot
  after every stage — building blind for twenty minutes and discovering an
  inverted normal at the end is the classic way to lose an afternoon.

Verify before moving on: door heads at 2.10 m, no floating or intersecting
geometry, normals facing outward, nothing below Z=0 that shouldn't be.

For furniture, vegetation and vehicles, fetch real assets
(`mcp__blender__search_polyhaven_assets`, `download_sketchfab_model`) rather
than hand-building them. Hand-modeled props read as amateur instantly, and the
time is better spent on the building itself.

### 6. Export to Unreal

```bash
python scripts/ue_bridge.py --blend <file> --out <dir> --format gltf
```

Or export directly from Blender through the MCP using the settings in
`references/blender-archviz.md`. Four things actually break this handoff: scale
(metres vs centimetres), axis convention, unapplied modifiers, and a missing
second UV channel for lightmaps. The bridge script handles all four — use it
rather than re-deriving the flags each time.

### 7. Direct the film in Unreal

Read `references/unreal-cinematics.md` and `references/shot-language.md` before
writing any camera work. Generate an Unreal Python script and give the architect
the exact command to run it in the editor's Python console; if the Unreal MCP is
live, execute it directly instead.

The script builds, in order: level assembly and lighting -> cameras per the shot
list -> a Level Sequence with camera cuts -> Movie Render Queue output.

Camera realism is where most architectural animation fails, so treat these as
constraints rather than preferences:

- **Real focal lengths.** 24–35 mm for interiors, 35–85 mm for exteriors. Below
  18 mm the room bows outward and reads as a real-estate listing, not a design.
- **Eye height 1.60–1.70 m** for anything at human level. A camera at 4 m looks
  like a drone even when it moves slowly, and it flattens the space.
- **Keep verticals vertical.** Two-point perspective is the language of
  architectural photography; a tilted camera makes the building look like it is
  falling over. Raise the camera instead of tilting it.
- **Slow, motivated moves.** A move should reveal something — a dolly that turns
  a corner, a rise that discloses the roofline. Movement without a reveal is
  noise, and a full orbit around the building is the archviz cliché.
- **Cut on the reveal**, not on a timer.

Deliver the sequence, the walkable level, and the rendered video according to
the spec's deliverables line.

## Handoffs

- Structural sizing, rebar, BOQ, code compliance -> **arch-engineer**.
- This skill does not invent programme or design decisions. When the drawing is
  ambiguous, ask. Never resolve an architect's design question yourself and then
  present it as built fact.

## Gotchas

- **Blender MCP executes code in a live session.** State persists between calls,
  so a half-finished run leaves debris behind. Always delete-then-create by
  collection name, and never assume the scene is empty.
- **Unreal is centimetres, Blender is metres.** The axis convention matches, the
  scale does not — import scale 100, applied exactly once. Applying it twice
  yields a 100 m door, which looks perfectly plausible in a viewport that has no
  reference object in it. Put a 1.8 m human figure in the scene and the error
  becomes obvious at a glance.
- **glTF is a Y-up format even though both Blender and Unreal are Z-up.** Export
  with `export_yup=True` so the file follows the spec: Unreal's importer assumes
  Y-up and converts, so a raw Z-up export gets rotated and the building arrives
  lying on its side. The giveaway is that the height and one plan dimension have
  swapped — compare the imported bounds against the Blender bounds rather than
  trusting the viewport, because a rotated building still looks like a building.
- **A directional light's rotation says where the light travels, not where the
  sun sits.** Yaw is the sun's azimuth plus 180. Getting this wrong by 90 or 180
  degrees still produces a plausible-looking scene with shadows falling the wrong
  way, so verify by checking that the facade you expect to be lit actually is.
- **PDF plans are usually scaled to fit the sheet**, so the ratio printed in the
  titleblock lies. Trust a measured dimension string over a stated `1:100`.
- **DXF arrives in whatever unit the drafter used** — millimetres is most common,
  and a 12000 mm wall silently becomes 12 km if read as metres. Sanity-check the
  bounding box against building sense before importing anything.
- **Applied Blender modifiers export; unapplied ones vanish.** A model that looks
  right in Blender and arrives in Unreal as flat boxes almost always means an
  unapplied Solidify or Array.
- **Lumen needs something for light to bounce off.** A building floating in a
  void renders black on its shadow side. Place ground, sky and some context
  geometry before judging any lighting.
- **Nanite dislikes non-manifold geometry.** Walls modeled as single planes with
  no thickness produce shading artifacts, which is why the spec carries a wall
  build-up line — give every wall real thickness in Blender.
- **Moodboards mislead about scale.** A reference photo of a tall lobby tempts
  oversized proportions. Dimensions come from the drawing; only light, material
  and mood come from references.

## Reference files

Read the one you need, when you need it:

- `references/blender-archviz.md` — units, collections, parametric walls and
  openings, PBR materials, camera rigs, export settings.
- `references/unreal-cinematics.md` — Unreal Python for import, lighting,
  Sequencer, camera cuts and Movie Render Queue.
- `references/shot-language.md` — the shot vocabulary for architecture: which
  move for which reveal, lens and height per shot type, sequence patterns.

## Scripts

- `scripts/plan_extract.py` — read PDF/DXF/image plans, render pages, dump text
  and dimension strings, extract vector segments, calibrate scale.
- `scripts/sun.py` — solar azimuth and elevation for a latitude, longitude, date
  and hour, emitted as Blender sun rotation and Unreal light rotation.
- `scripts/ue_bridge.py` — export from Blender with the settings that survive the
  trip, and emit the matching Unreal import script.
