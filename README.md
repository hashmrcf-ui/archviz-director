# Archviz Director

A Claude Code skill that turns architectural plans (PDF, DXF, or sketches) into dimensionally accurate Blender models through Blender MCP, then directs lighting, cameras, and cinematic rendering in Unreal Engine.

مهارة لـ Claude Code تحوّل المخططات المعمارية (PDF أو DXF أو الرسم اليدوي) إلى نموذج دقيق في Blender عبر Blender MCP، ثم تُعدّ الإضاءة والكاميرات والمشاهد السينمائية في Unreal Engine.

## Workflow

1. Read the plan and its style references.
2. Calibrate the scale and verify it against a second measurement.
3. Interview the architect about missing dimensions and design details.
4. Write a Build Spec and wait for the architect's approval.
5. Build the model in Blender, in either **clay** mode (white massing) or **real** mode (materials, vegetation, and furniture).
6. Export to Unreal Engine, create lighting and camera sequences, and render.

For structural sizing, reinforcement, or quantities (BOQ), the skill hands off to the separate **arch-engineer** skill.

## Requirements

- Claude Code with MCP support
- Blender, running and connected through Blender MCP
- Python 3.10+
- Optional Unreal Engine 5.4+ for the cinematic phase, with Python Editor Script Plugin and Movie Render Queue enabled
- FFmpeg to assemble rendered frames into a video
- DWG files must first be converted to DXF or PDF

Install the Python dependencies:

```bash
python -m pip install pymupdf ezdxf pillow
```

## Installation

```bash
git clone https://github.com/hashmrcf-ui/archviz-director.git
```

macOS / Linux:

```bash
mkdir -p ~/.claude/skills
cp -r archviz-director/.claude/skills/archviz-director ~/.claude/skills/
```

Windows (PowerShell):

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE/.claude/skills" | Out-Null
Copy-Item -Recurse archviz-director/.claude/skills/archviz-director "$env:USERPROFILE/.claude/skills/"
```

Alternatively, copy the `archviz-director` folder into a specific project's `.claude/skills/` directory.

## Usage

```text
/archviz-director villa_ground.pdf بناء النموذج وإنشاء فيديو قصير للعميل
```

Or in natural language:

- "ابنِ هذا المخطط في بلندر ثم جهّز جولة سينمائية في Unreal"
- "Build this villa plan in Blender and make a client presentation video"

## Helper scripts

Run these from the installed skill folder, or use the full path to each script.

```bash
# Extract a plan
python scripts/plan_extract.py villa.pdf --out ./plan_out

# Calibrate and verify scale in a single invocation
python scripts/plan_extract.py villa.pdf --out ./plan_out --calibrate 412.5 5.40 --check 96 1.25

# Calculate sun position (Sana'a example, UTC+3)
python scripts/sun.py --lat 15.35 --lon 44.21 --date 2026-06-21 --time 09:30 --tz 3

# Generate export and import scripts for Unreal
python scripts/ue_bridge.py --emit-export --collection Project --out ./handoff --format gltf
# Run ./handoff/blender_export.py inside Blender before importing the exported asset
python scripts/ue_bridge.py --emit-import --asset ./handoff/project.glb --content-path /Game/Project --out ./handoff
# Run ./handoff/unreal_import.py inside the Unreal Editor
```

## Contents

```text
.claude/skills/archviz-director/
├── SKILL.md                         Main instructions and approval workflow
├── references/
│   ├── blender-archviz.md           Blender modeling, materials, lighting, export
│   ├── unreal-cinematics.md         Unreal lighting, Sequencer, Movie Render Queue
│   └── shot-language.md             Architectural camera and shot vocabulary
├── scripts/
│   ├── plan_extract.py              PDF, DXF, and image extraction and calibration
│   ├── sun.py                       Solar position and engine light rotations
│   └── ue_bridge.py                 Blender-to-Unreal export and import scripts
└── evals/evals.json                 Example evaluation scenarios
```

## Known issues

The skill files are published as found in the original folder. Check the following before relying on an end-to-end export:

- Section 6 of `SKILL.md` shows `ue_bridge.py --blend <file> ...`, which the script does not accept. Use the two-step `--emit-export` and `--emit-import` commands above.
- `SKILL.md` requires `export_yup=True` for glTF, but `scripts/ue_bridge.py` generates an export with `export_yup=False`. Check the imported model's orientation.
- The export script defaults to the `Building` collection, while the Blender reference names the root collection `Project`. Exporting the whole `Project` collection also includes boolean cutters.
- In `references/blender-archviz.md`, `wall()` applies its rotation, so `opening()` does not inherit the angle of rotated walls.
- In `references/unreal-cinematics.md`, `add_shot()` passes seconds to `set_range()` while keyframes use frames. Convert the section ranges to frames.
