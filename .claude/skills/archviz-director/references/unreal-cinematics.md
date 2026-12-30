# Unreal — lighting, Sequencer and Movie Render Queue

Read before writing the Unreal phase. Everything here is Unreal Python (UE 5.4+),
run either through the Unreal MCP when it is live, or pasted by the architect
into the editor's Python console (Window > Developer Tools > Output Log, switch
the command dropdown from Cmd to Python).

## Contents

1. Which path to use
2. Level assembly
3. Lighting for archviz
4. Cameras
5. Level Sequence and camera cuts
6. Movie Render Queue
7. The walkable build
8. What breaks

---

## 1. Which path to use

Check whether the Unreal MCP is live before assuming either path:

```bash
curl -s -m 3 -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/mcp
```

`200` means drive it directly. Anything else — write the script to a file and
hand the architect one line to paste:

```
exec(open(r"C:/path/to/script.py").read())
```

Write scripts to files regardless. A script the architect can re-run after
changing one number is worth far more than a live session they cannot reproduce,
and Unreal's Python console has no history worth relying on.

## 2. Level assembly

```python
import unreal

EAL = unreal.EditorAssetLibrary
ELL = unreal.EditorLevelLibrary

mesh = EAL.load_asset("/Game/Project/Meshes/Villa")
actor = ELL.spawn_actor_from_object(mesh, unreal.Vector(0, 0, 0))
actor.set_actor_label("Villa")
```

Place a human reference immediately, before judging anything:

```python
cube = EAL.load_asset("/Engine/BasicShapes/Cube")
ref = ELL.spawn_actor_from_object(cube, unreal.Vector(500, 0, 90))
ref.set_actor_scale3d(unreal.Vector(0.4, 0.4, 1.8))   # 40x40x180 cm
ref.set_actor_label("SCALE_REF_180cm")
```

If that reference looks like a matchstick against the building, the import scale
was applied twice. Delete the asset and re-import — do not fix it by scaling the
building down, because the mesh's own units stay wrong and every later
measurement inherits the error.

## 3. Lighting for archviz

Four actors, in this order. Skipping any of them produces the flat, grey,
video-game look that makes a render read as unfinished.

```python
import unreal
ELL = unreal.EditorLevelLibrary

# Sun — rotation from scripts/sun.py (unreal_light_rotation_deg)
sun = ELL.spawn_actor_from_class(unreal.DirectionalLight,
                                 unreal.Vector(0, 0, 1000),
                                 unreal.Rotator(0, -52.7, 341.32))
sun.set_actor_label("Sun")
sun_comp = sun.directional_light_component
sun_comp.set_intensity(8.0)                    # lux multiplier, 5-12 daylight
sun_comp.set_editor_property("source_angle", 0.53)   # real sun size = soft shadows
sun_comp.set_editor_property("use_temperature", True)
sun_comp.set_editor_property("temperature", 5500.0)  # 3200 golden hour, 6500 midday

ELL.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))

sky = ELL.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
sky.sky_light_component.set_editor_property("real_time_capture", True)

ELL.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
```

The Rotator argument order is `(roll, pitch, yaw)`, which does not match how the
values are usually written or spoken. Getting it wrong puts the sun underground
and produces a scene lit only by sky — dim, blue, and shadowless.

`source_angle` is the single highest-value lighting setting in archviz. At the
default the shadows are too sharp; at 0.53 (the sun's real angular diameter) they
soften with distance exactly as photographed shadows do.

Post process settings that separate a render from a screenshot:

```python
ppv = ELL.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
ppv.set_editor_property("unbound", True)
s = ppv.settings
s.set_editor_property("override_auto_exposure_method", True)
s.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
s.set_editor_property("override_auto_exposure_bias", True)
s.set_editor_property("auto_exposure_bias", 11.0)     # EV, tune per scene
s.set_editor_property("override_bloom_intensity", True)
s.set_editor_property("bloom_intensity", 0.4)         # restraint; 1.0 looks cheap
ppv.set_editor_property("settings", s)
```

Manual exposure matters because auto-exposure re-adjusts as the camera moves,
so a dolly through a doorway visibly brightens and darkens. Lock it, and the
sequence reads as one continuous photographed take.

## 4. Cameras

```python
cam = ELL.spawn_actor_from_class(unreal.CineCameraActor,
                                 unreal.Vector(0, 0, 165),      # 165 cm eye height
                                 unreal.Rotator(0, 0, 0))
cam.set_actor_label("CAM_01_approach")

comp = cam.get_cine_camera_component()
comp.set_editor_property("current_focal_length", 28.0)

filmback = comp.get_editor_property("filmback")
filmback.set_editor_property("sensor_width", 36.0)     # full frame
filmback.set_editor_property("sensor_height", 24.0)
comp.set_editor_property("filmback", filmback)

focus = comp.get_editor_property("focus_settings")
focus.set_editor_property("focus_method", unreal.CameraFocusMethod.MANUAL)
focus.set_editor_property("manual_focus_distance", 1200.0)   # centimetres
comp.set_editor_property("focus_settings", focus)

lens = comp.get_editor_property("lens_settings")
lens.set_editor_property("min_f_stop", 1.8)
comp.set_editor_property("current_aperture", 5.6)   # f/5.6 - deep enough for a building
```

Aperture is a trap in architectural work. Shallow depth of field (f/1.8) looks
cinematic on a face and wrong on a building — architecture is photographed at
f/8–f/11 so the whole facade is sharp. Use f/4–f/8, and reserve shallow focus for
a detail shot where a single element is genuinely the subject.

Everything positional in Unreal is centimetres: 165 is eye height, 1200 is a 12 m
focus distance.

## 5. Level Sequence and camera cuts

```python
import unreal

FPS = 24
seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
    "SEQ_Villa", "/Game/Project/Cinematics",
    unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
seq.set_display_rate(unreal.FrameRate(FPS, 1))

cut_track = seq.add_track(unreal.MovieSceneCameraCutTrack)

def add_shot(cam_actor, start_s, dur_s, keys):
    """keys: [(t_seconds, unreal.Vector location, unreal.Rotator rotation), ...]"""
    binding = seq.add_possessable(cam_actor)
    transform_track = binding.add_track(unreal.MovieScene3DTransformTrack)
    section = transform_track.add_section()
    section.set_range(start_s, start_s + dur_s)

    channels = section.get_all_channels()   # X Y Z, roll pitch yaw, scale XYZ
    for t, loc, rot in keys:
        frame = unreal.FrameNumber(int((start_s + t) * FPS))
        for ch, val in zip(channels[:6],
                           [loc.x, loc.y, loc.z, rot.roll, rot.pitch, rot.yaw]):
            ch.add_key(frame, val,
                       interpolation=unreal.MovieSceneKeyInterpolation.CUBIC)

    cut_section = cut_track.add_section()
    cut_section.set_camera_binding_id(seq.make_binding_id(binding))
    cut_section.set_range(start_s, start_s + dur_s)
    return binding
```

Two things about this that matter:

**CUBIC interpolation, always.** Linear keys produce a camera that starts and
stops instantly, which no real camera or crane does. The ease in and out is the
whole difference between a move that feels operated and one that feels scripted.

**Cut sections must not overlap or leave gaps.** A gap renders the level's
default view — usually a black frame or a stray editor camera — and it is easy to
miss until the video is exported.

## 6. Movie Render Queue

```python
import unreal

subsystem = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
queue = subsystem.get_queue()
job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
job.sequence = unreal.SoftObjectPath("/Game/Project/Cinematics/SEQ_Villa")
job.map = unreal.SoftObjectPath("/Game/Project/Maps/Villa")

cfg = job.get_configuration()
cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)

out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
out.output_directory = unreal.DirectoryPath("C:/Renders/Villa")
out.output_resolution = unreal.IntPoint(3840, 2160)
out.file_name_format = "{sequence_name}.{frame_number}"

cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)

aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
aa.spatial_sample_count = 4        # cleans edges
aa.temporal_sample_count = 8       # real motion blur, the thing that sells motion
aa.override_anti_aliasing = True
```

Temporal samples are what make an Unreal render stop looking like a game capture.
Real cameras blur moving edges within a frame; a game engine viewport does not.
8 temporal samples costs 8x the render time and is worth it for a client
deliverable.

Warm-up frames matter too: Lumen and temporal effects need frames to converge, so
the first seconds of a shot render noisy without them. Set
`MoviePipelineGameOverrideSetting` and give it 32 engine warm-up frames.

Render PNG sequences, not MP4 directly — a dropped or corrupted frame is
recoverable, and colour grading afterwards on 8-bit compressed video is not.
Assemble to video with ffmpeg:

```bash
ffmpeg -framerate 24 -i "SEQ_Villa.%04d.png" \
       -c:v libx264 -crf 16 -pix_fmt yuv420p villa.mp4
```

## 7. The walkable build

For the client-explorable deliverable, package rather than shipping the project:
File > Package Project > Windows. Before packaging, set a PlayerStart at the
approach, enable Lumen (Project Settings > Rendering > Dynamic Global
Illumination = Lumen, Reflection Method = Lumen), and cap the frame rate so the
machine does not scream.

A walkable build needs collision, which the import script deliberately skips —
add simple box collision to the walls and floors, or the client walks straight
through the building on first try.

## 8. What breaks

- **Rotator argument order is `(roll, pitch, yaw)`** — not the order anyone says
  them in. A sun that renders as night is almost always this.
- **A gap or overlap in the camera cut track** renders the default view. Verify
  the cut sections tile the whole sequence exactly.
- **Auto exposure** re-adjusts during a move and makes a dolly pulse brighter and
  darker. Lock exposure manually for any moving shot.
- **Lumen needs bounce geometry.** A building on an empty world renders black on
  the shadow side. Ground plane, sky, context — before judging light.
- **Shallow depth of field on a building** reads as a mistake, not a style.
  f/4–f/8 for anything showing a facade or a room.
- **Linear key interpolation** produces instant starts and stops. CUBIC always.
- **Rendering straight to MP4** costs you the ability to grade or to recover one
  bad frame. PNG sequence, then ffmpeg.
- **Python paths with backslashes** hit `\U` and `\n` escapes and fail to parse.
  Forward slashes in every emitted script.
