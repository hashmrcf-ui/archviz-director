# Shot language for architecture

Architectural film has its own grammar, and it is not the grammar of drama. The
subject does not move, does not speak and has no face — so every bit of meaning
has to come from what the camera chooses to reveal and in what order. This is
the vocabulary.

## The governing idea

**A move must reveal something that was hidden.** That is the whole test. A
camera that drifts while the building sits still is a screensaver; a camera that
turns a corner and discloses a courtyard is telling the viewer what the building
is for.

Ask of every shot: *what does the viewer know at the end of this that they did
not know at the start?* If there is no answer, cut the shot. A 40-second film of
six shots that each reveal something beats a 3-minute orbit every time.

## The seven moves

| Move | What it does | Lens | Duration |
|---|---|---|---|
| **Static hold** | States a fact. The establishing frame, the hero facade. | 35–50 mm | 4–6 s |
| **Slow push (dolly in)** | Commits attention. Moves from context to subject. | 35 mm | 6–10 s |
| **Reveal dolly** | Travels past an edge — a wall, a column — so the space opens. | 24–28 mm | 8–12 s |
| **Rise (crane up)** | Discloses the roof, the plan, the relation to the site. | 28–35 mm | 8–12 s |
| **Descent** | Opposite: from context down to human level. Good as an opener. | 28 mm | 8–12 s |
| **Lateral track** | Parallax. The single most effective way to show depth and rhythm in a facade or colonnade. | 35–50 mm | 6–10 s |
| **Threshold walk** | Passing through a doorway, exterior to interior. The most architectural move there is. | 24–28 mm | 8–14 s |

Everything is slow. As a rule of thumb, a camera should travel no faster than a
person walks — about 1.4 m/s — and usually slower. Speed reads as a video game;
slowness reads as attention.

## Never

- **A full orbit around the building.** The archviz cliché. It shows every side
  and reveals nothing, because the viewer is never given a reason to look
  anywhere in particular.
- **A tilted camera.** Verticals stay vertical. Raise the camera or use lens
  shift; a tilt makes the building look like it is falling.
- **Fisheye or sub-18 mm interiors.** The room bows, the proportions the
  architect designed are destroyed, and it reads as a rental listing.
- **A drone shot with no purpose.** Height is a tool for showing the site
  relationship. Height for its own sake distances the viewer from the building.
- **Fast cuts on music beats.** Architecture is read slowly. Cut on the reveal.
- **Snap starts and stops.** Ease in and out of every move.

## Lens and height by shot type

| Shot | Lens | Height | Notes |
|---|---|---|---|
| Site establishing | 35–50 mm | 8–25 m | Shows the building in its context, not alone |
| Approach | 28–35 mm | 1.65 m | The way a visitor actually arrives |
| Hero facade | 35–50 mm | 1.65 m, shifted | Lens shift, never tilt |
| Entry / threshold | 24–28 mm | 1.65 m | Wide enough to hold both sides of the opening |
| Interior room | 24–28 mm | 1.50–1.60 m | Slightly lower than eye height makes a room feel taller |
| Detail | 50–85 mm | varies | Junction, material, handrail, light on a surface |
| Roof / plan read | 28–35 mm | 15–40 m | The only shot that earns real height |

Interior cameras go slightly below standing eye height for the same reason
architectural photographers do it: a lower camera lengthens the wall above and
makes the ceiling feel generous.

## Sequence patterns

**The arrival (45–70 s, 6–8 shots)** — the default for a client presentation.
Site establishing, approach, hero facade, threshold walk, interior sequence,
detail, closing hold on the facade in different light. It follows how a person
actually experiences a building, which is why it needs no narration.

**The section (30–45 s, 5–6 shots)** — for explaining an idea rather than
selling a feeling. One level at a time, bottom to top, each shot the same move
so the repetition itself carries the reading. Ends on the roof.

**The single take (20–40 s, one shot)** — a continuous threshold walk from
outside to the heart of the plan. Very hard, and unmatched when it works, because
it proves the spaces genuinely connect the way the plan claims.

**The light study (30 s, 3–4 shots)** — the same frame at morning, midday and
evening. The most honest thing you can show about a facade, and it needs only one
camera position.

## Light per shot

Sun elevation from `scripts/sun.py` decides more about a shot than the camera
does:

- **Below 15 degrees** — long shadows, warm colour, strong facade relief. Best
  for exterior hero shots.
- **15–40 degrees** — raking light. Reveals texture and depth. The safest
  general-purpose range.
- **40–70 degrees** — flatter facades but clean, readable shadows. Workable.
- **Above 70 degrees** — overhead, weak facade modelling, harsh downward shadows.
  Good for showing a courtyard floor, bad for a facade.
- **Overcast** — no shadows, all form read through ambient occlusion. Honest for
  clay mode, dull for a client film.

Interiors are usually best when the sun is low enough to actually enter the
building through the openings. A midday sun outside a north-facing window gives
an interior no light to work with, which is why the north direction belongs in
the Build Spec rather than being assumed.

## Writing the shot list

One line per shot, in the Build Spec, before anything is built:

```
01 site_establishing — 50mm — static hold — 5s — building in its street context
02 approach          — 28mm — slow dolly in — 9s — the entry becomes readable
03 threshold         — 24mm — walk through — 11s — exterior gives way to courtyard
04 courtyard_lateral — 35mm — lateral track — 8s — the colonnade rhythm
05 interior_main     — 28mm — rise — 9s — double-height volume disclosed
06 detail_light      — 85mm — static hold — 4s — sun across the stone
07 closing_facade    — 50mm — static hold — 6s — same frame as 01, evening light
```

Writing this before modeling changes what gets modeled. If shot 06 is a detail of
the stone at a window junction, that junction has to exist in geometry — and
knowing it in advance is far cheaper than discovering it while framing.
