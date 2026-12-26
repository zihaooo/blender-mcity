# AGENTS.md: Mcity in Blender

Instructions for any agent (Claude Code, Codex, …) working in this repository. Read this file in full before starting
work. If anything here conflicts with a newer user instruction, the user wins; then update this file.

## 1. Goal

Rebuild **Mcity** (the University of Michigan test facility, Ann Arbor) in **Blender** as a scene that is
**photo-realistic** and **game/simulation-ready**:

- Clean, separate, real-scale meshes. Do not build one merged photogrammetry blob.
- Objects are organised by function (section 4).
- The scene is checked against the real camera images from the drive.

**Scope and target:**

- **Scope:** the **whole facility**, built site-wide from the start, not area by area.
- **Target for now: Blender itself** (the user views the scene in Blender). Unreal Engine 5 is a possible later
  target and is deferred (user, 2026-12-16): no export work or LODs for now. Keep real scale and clean UVs, so that an
  export stays possible later.

**Inputs.** The July 2026 drive and its SfM in `data/mcity_fns/` define the scene date and Blender world.
The November 24 drive in `data/mcity_n24/` adds a six-camera rig. Use all registered inputs to refine one scene.
Keep both drives read-only. Check permanent features across dates and keep the July state of movable objects.
One exception (user): `hydrant_005` stays upright, because Mcity has repaired it since.

## 2. User rules and tentative plan

1. **Rendering: always Cycles, always OptiX.** Every render (preview, evaluation, final) uses the Cycles engine on the
   GPU with the OptiX backend. Never EEVEE or Workbench, never CUDA, never CPU. Set it explicitly in every render
   script; do not rely on a .blend's saved settings, because the reference .blends were saved with EEVEE or a CPU device:
   ```python
   scene.render.engine = 'CYCLES'
   prefs = bpy.context.preferences.addons['cycles'].preferences
   prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
   for d in prefs.devices: d.use = (d.type == 'OPTIX')
   scene.cycles.device = 'GPU'
   ```
2. **Mesh hierarchy by function.** Split every object into parts by what they do, and nest the parts in Blender
   collections ("subfolders"). Example: `traffic_control/signal/` → `support/`, `head/`, `wire/`. The categories are in section 4.
   More can be added when needed; record each addition in section 4.
3. **Traffic-light heads (partially done):**
   - Positions: `layout/placements/traffic_light_heads.json`, every head refined against the photos (section 3.4). The artifact
     "Mcity Traffic Lights", https://claude.ai/artifact/R7VrC8urk5up94DWLErqGS, shows the approximate ones it started from.
   - **All lamps are off for now.**
4. **Three stages, in order:**
   - **Stage 1:** mesh and basic material (geometry, layout, flat or simple materials).
   - **Stage 2:** detail geometry (damaged, bended, etc), lighting (sun, sky, exposure and colour matched to the photos),
     photo-realistic material (PBR materials, wear, dirt, scratches, cracks, stains, decals, fine detail).
   - **Stage 3:** environment control (section 7).

   Wait for the user's approval before starting the next stage.
5. **Evaluate every stage from the SfM backbone cameras** (section 5): render from the real camera poses and
   intrinsics, and compare with the real photos.
   - While developing, use the fixed sample **S-iter**: every 5th backbone instant × 5 cameras = 123 instants =
     **615 images**.
   - For the December 17 road review, supplement S-iter with the 13 requested instants in
     `layout/review/review.json` across all five cameras. g4166 already belongs to S-iter. Keep the original
     615 views first, then append the 60 unique additions for 675 views at 135 instants.
   - Append all six views at the 48 instants in `layout/review/n24_review.json`. The shared evaluation sample
     has 963 views at 183 instants. Use one review, inventory, metric set and uncertainty map per version.
   - During individual Stage 1 component corrections, render only the related views. Check each type
     separately with matching photo and render crops. Judge geometry and graphics independently of lighting.
   - The full 615 instants × 5 cameras (3,075 images) is not needed for now.
6. **References are for reference only:**
   - `references/E3_wd6copcol/overview.blend` is a mesh made from a 3DGS scene of the same data. Its quality is low and
     it is one merged mesh. **Never build on it** (no copying or remeshing its geometry). Its positions and heights are
     roughly right, so use it to check scale, layout, slopes and placements. But you can definitely use it as a reference.
   - **Do not use its sky.**
7. **Sky:** use the equirectangular maps in `sky/mcity_sky.blend` directly. Start simple: one map (P05) plus a Sun
   lamp at the sun position computed from the drive's date, time and place (section 3.5).
8. **Textures: only procedural textures (Blender nodes) and textures made from our own photos.** Do not download
   textures, materials, HDRIs or models, and do not use satellite imagery.
9. **Roads are not level.** Model the real grades and cross-slopes (crown, superelevation) from the drive's SfM
   and calibrated photos. Check against the reference mesh. Never use a flat plane.
10. **What not to model:**
    - the ego car (mask its hood out of the photos);
    - people and vehicles (the scene has none).
11. **Do not use LiDAR data.** Previous trials shown that LiDAR data only bring chaos. 
12. **Smooth, engineered geometry**:
    - Assume every boundary and line is smooth: road edges, curbs, medians, islands and markings are engineered curves
      (straight lines, arcs, smooth splines), never pixel-traced "coastlines".
    - Surfaces are smooth at metre scale, keeping the real grades and crowns.
    - Markings lie on the road mesh itself, lifted 3 mm (user, 2026-12-25), so the road never shows through. All such heights stand in
      `components/road/lifts.py`.
    - Terrain is grass unless an area is large and clearly different.
    - e.g., The Big M logo in the the roundabout, you have some prior that is a Michigan M. 
13. **Validate objects against the reference mesh:**
    - Use the reference mesh's bird's-eye view (its top-down colour and the height of what stands above our DTM) to
      find what really exists above the ground, and drop any object it does not support. Thin things (poles, wires)
      blur in it, so they get a looser test.
    - The bird's-eye view may also inform the layout (boundaries, markings). Never copy or remesh its geometry, and
      never use its colours as textures.
14. **Vegetation is handled by two dedicated agents** (user, 2026-12-23). Other agents leave it to them.
    - **"tree builder":** trees and shrubs seen in the July data, with the photos as reference, in
      `components/vegetation/tree/`.
    - **"grass builder":** all grass, both the lawn and the tall grass, in `components/vegetation/tall_grass/`.
15. **Look before showing.** Before reporting a stage, look at a top-down render of the scene yourself, not only at the
    metrics.
16. **Git:** remote `git@github.com:zihaooo/blender-mcity.git`. Commit **docs and code only** (plus the small text
    layout and placement files the scene is rebuilt from). Never commit large files: no .blend, meshes, images,
    renders, data or references (see `.gitignore`).

## 3. Inputs (what exists and what it means)

### 3.1 Tools and machine

- Blender **5.3.0** at `/opt/blender-5.3.0-linux-x64/blender`. Run it headless:
  `blender -b [file.blend] --python script.py -- args`. Blender's bundled Python has numpy.
- GPU: NVIDIA RTX PRO 6000 Blackwell Max-Q (96 GB), with OptiX. It is free to use, including long unattended jobs.
  The machine also has 32 CPU threads and 123 GB RAM.
- The system `python3` has no numpy. Use `uv` (at `~/.local/bin/uv`) for any non-Blender Python environment.

### 3.2 Drive data: `data/mcity_fns/` (266 GB, read-only; read `data/mcity_fns/README.md`)

- **The drive:** recorded 2026-07-02, 11:06–11:16 EDT (15:06:02 UTC start), 614.5 s, 4.7 km. Sunny, with scattered
  cumulus.
- **Instants:** 6,122 at 10 Hz, indexed g = 0 … 6121. `index/frames.csv` gives each instant's chunk, local frame,
  front-camera stamp, INS pose, `held_out` and `backbone`.
- **Chunks:** `chunks/fns_<a>_<b>/` covers [a, b) s.
  - `processed/native/000/` holds:
    - `images/<frame:03d>_<cam>.png`
    - `camera_pose/<frame>_<cam>.txt`: 4×4 world_from_camera, OpenCV axes, INS-based
    - `intrinsics/<cam>.txt`
    - `timestamps.csv`
    - `lidar/*.bin` (deskewed) and `lidar_pose/`
    - `sky_masks/`, `semantic_dynamic_masks/{all,human,vehicle}/` and `ego_masks/`
  - The raw frames are in `cameras/arenacam*/`.
- **Cameras:** 5 of them, each 1920×1200 at 10 Hz.

  | cam id | name | sensor | NCore id | ego (hood) mask |
  |---|---|---|---|---|
  | 0 | front | arenacam1 | camera_front | yes |
  | 1 | front_left | arenacam2 | camera_front_left | no |
  | 2 | front_right | arenacam3 | camera_front_right | no |
  | 3 | back_left | arenacam4 | camera_back_left | no |
  | 5 | back | arenacam6 | camera_back | yes |

  There is no camera 4. The SfM image folders are `cam0 cam1 cam2 cam3 cam5`.
- **Intrinsics:** OpenCV pinhole plus distortion (k1, k2, p1, p2), with k1 ≈ −0.235 (strong barrel distortion).
  - `intrinsics/<cam>.txt` holds 9 values: fx, fy, cx, cy, k1, k2, p1, p2, k3.
  - `chunks/*/calibration/camera_arenacam*.yaml` holds the same values, plus the extrinsics to `lidar_roof`.
- **SfM backbone** (`sfm/`):
  - `backbone.csv`: the **615 backbone instants**, training instants only, spread evenly along the path.
  - `backbone/sfm_backbone.npz`: `g` (615), `world_from_cam0` (615×4×4, front camera, OpenCV axes, map frame),
    `xyz`/`rgb` (610,610 SfM points).
  - `backbone/sfm_full.npz`: `world_from_cam0` for all 6,122 instants.
  - `backbone/refined/` is the COLMAP model (`cameras/images/frames/rigs/points3D.bin`). It has the rig, so the poses of
    cameras 1, 2, 3 and 5 follow from camera 0's pose.
  - `backbone/images/cam*/` are symlinks to the native images.
  - `backbone/sfm_points_world_filtered.ply`: the 610,313 filtered points.
  - Accuracy: front-camera centres are 3.3 cm RMS from RTK-INS.
- **Semantic labels (please avoid to use this, better to infer from images):** `ncore_ins/mcity_fns.aux.sseg.zarr.itar`, a plain POSIX tar holding a zarr v2 store.
  - Member path: `aux/semantic_segmentation/<ncore cam id>/<camera stamp in µs>/0`.
  - Each member is the raw bytes of a 1920×1200 **RGB PNG** encoding class k as (R, G, B) = (3k, 3k + 1, 3k + 2),
    one per frame per camera (6,122 per camera). `src/mcity/sseg.py` decodes it (`labels(g, cam)`).
  - Model: Mask2Former (DINOv2), 20 classes (the 19 Cityscapes classes plus egocar), in this order: road, sidewalk,
    building, wall, fence, pole, traffic light, traffic sign, vegetation, terrain, sky, person, rider, car, truck, bus,
    train, motorcycle, bicycle, egocar. The class colours are in `…/<cam>/.zattrs`.
  - Read it with Python's `tarfile` (build a member index once); no zarr library is needed.
  - LiDAR semantics are in `mcity_fns.aux.lidar-sseg.zarr.itar`, but as range-image PNGs in NCore's ray order, not
    in the native scans' point order. Do not use them; `scripts/s0_lidar_map.py` labels the native points itself.
- **Held-out rule:** instant g is held out when (g + 2) % 10 == 0. Backbone instants are never held out.
- **Whole-drive NCore scenes:** `ncore_ins/` and `ncore_sfm/` are NVIDIA NuRec formats. Read them only if a simpler
  source does not exist.

### 3.2.1 November 24 drive

- Read `data/mcity_n24/README.md`. Use its final `sfm/backbone_r3/` poses and six camera YAMLs through
  `src/mcity/n24.py`. Index camera PNGs by timestamps. The rear-right camera is id 4. The front and rear
  mountings changed between scans. Held-out instants have `g % 10 == 0`. Always qualify frame ids by drive.
- Apply `layout/fitted/n24_registration.json` to November poses and points once. The two survey origins differ and
  a vertical bias remains after geographic conversion alone. Refit with `scripts/measure/register_n24.py` and
  validate with `scripts/measure/check_n24.py` if either SfM solution changes. Keep July coordinates fixed.
- `layout/fitted/n24_grade.json` stores local adjustments to the July ground grid. `scripts/measure/n24_grade.py` measures
  them from registered camera heights and SfM ground points. No November files are needed to use these values.
- Generate the shared sample with `.venv/bin/python scripts/score/review_sample.py`. Keep each view's camera
  calibration, image path and masks. Use `mcity.review.instant` and `stem` for unique files and links.
  Frame numbers repeat across drives. Account for scene changes when checking geometry.

### 3.3 Coordinates and units

- **Blender world = the drive's MAP frame, in metres, Z up.** The map frame is a local ENU plane; its origin (0, 0, 0)
  is at WGS84 42.29945165, −83.69891266, 267.33 m (`index/mcity_fns_map_georef.json`; rotation to true ENU < 0.002°).
  X = east, Y = north.
- **Extents:**
  - drive camera positions: x −29…183, y −33…358, z −0.9…12.7;
  - overview mesh: x −69…222, y −73…398, z −5…73.
  - The site is not flat: roads range over several metres of height.
- **Camera axes:** the poses are OpenCV camera→world (x right, y down, z forward). A Blender camera looks down its −Z
  with +Y up, so: `matrix_world = world_from_cam_cv @ diag(1, −1, −1, 1)`.
- **Intrinsics in Blender** (as `references/head050_blender` does it):
  - `sensor_fit = 'HORIZONTAL'`, `lens = fx * sensor_width / W`;
  - shift_x and shift_y set from cx and cy;
  - Blender renders an ideal pinhole, so distortion is handled outside it: either undistort the photo onto a padded
    pinhole grid (head050 uses 1920+2·400 × 1200+2·400 = 2720×2000), or render that padded pinhole and distort the
    render onto the original 1920×1200 image. The head050 setup matches our projection to within 0.003 px.
  - We render the padded pinhole and warp it onto the photo (`src/mcity/camera.py`: `pinhole(cam)`, about
    2368×1504, and `render_to_photo`), so photos, labels and masks are never resampled.
  - Our Blender cameras reproduce our own projection to within 0.003 px. The head050 reference's camera poses differ
    from our SfM-plus-rig chain by 1–2.4 cm and under 0.1° (it used another pose source); ours match COLMAP's 3,075
    image poses to about 1 cm.
- **Render passes:** Cycles' Depth pass is planar depth along the optical axis, not distance along the ray. The
  Normal pass is in world space.

### 3.4 Traffic lights

- **Poses:** `layout/placements/traffic_light_heads.json` holds the 73 heads in the MAP frame and is the only source: `id` (0–72, as
  in the artifact), `kind`, `xyz`, `facing_deg` (compass bearing, 0 = north, 90 = east). Preserve rows with `matched_views` when
  re-estimating poses. `eval/stage0/heads_fit.md` records the initial fits. The approximate list they started from,
  `heads_map_xyz.csv`, was taken out with v27 and is in git up to commit b9f091b.
- **Head types found in the photos** (stage 0):
  - **cluster heads:** 37, 47, 52 and 54, on the y ≈ 195 span wire, are 3-lens cluster heads, not the vertical
    3-section head. They need their own component.
  - **backplates:** the mast-arm heads carry backplates with a yellow border (e.g. 4, 11, 15, 49, 53). The fit
    chooses the backplate variant where it explains the photos better.
- **Artifact** https://claude.ai/artifact/R7VrC8urk5up94DWLErqGS (`data.json`): the same 73 heads, with per-head notes
  and photo lists. Its facing sources (`fs`: lit, lens, pole, several, unknown) are cached in
  `work/artifact_heads_meta.json`.
  - Its `x`/`y` are pixels on a satellite image, not map coordinates.
  - Notes worth knowing:
    - heads 2, 3, 57, 60 and 61 are pedestrian signals;
    - 58/70/71 and 65/72/62 are each one pole with 3 heads facing N/E/S;
    - 59/63 are one pole with 4 heads.
- **Head mesh** `components/traffic_control/signal/head/model.py`: the 12 in polycarbonate head, built by code alone since v27.
  - Our own model (user, 2026-12-25: no copyright issue): housing measured on our photos, visors and lenses from the makers' data sheets.
    The earlier files are kept in `work/archive/signal_head/`, outside git.
  - Head frame: origin at the middle lens centre on the door face, x = facing, y = right as seen from the front, z = up.
    So the Blender yaw is `90° − facing_deg`.
  - The lamps are materials `lit_red`, `lit_amber` and `lit_green`, with node `lamp_strength`: 1.5 = on, 0 = off.
  - Lamp colours (linear Rec.709): red (1, 0, 0), amber (1, 0.197, 0), green (0, 1, 0.362).
- **Reference placement** `references/head050_blender/` (read its README):
  - head 50 at its fitted MAP-frame pose (empty `head_050`);
  - 12 drive cameras with undistorted background photos (`undistorted/`), plus renders and comparison sheets;
  - this is the template for camera setup and photo comparison.
  - Use the Standard view transform: AgX makes the lamps look pastel.

### 3.5 Sky and sun: `sky/mcity_sky.blend`

- 15 worlds, `mcity sky P01` … `P15`. Each is an equirectangular map (2048×1024, packed in the .blend) made at a drive
  instant (e.g. P05 = g455, P10 = g3783). P05 is the active world.
- The lower hemisphere of each map is a flat ground colour: the scene geometry must cover the ground and the horizon.
- The sun in the maps is a soft, clipped glow, not a sharp sun. Add a **Sun lamp**:
  - compute its position from the date, time and place: 2026-07-02, 15:06–15:16 UTC, at the map origin;
  - with a standard solar-position algorithm (NOAA/SPA), it comes to about 53° elevation, azimuth about 110° (ESE);
  - give it the sun's angular size, 0.53°.
- Append or link the worlds from this file. Do not use the world in `overview.blend`.

### 3.6 Other references (see rules 6 and 13)

- `references/E3_wd6copcol/`:
  - `overview.blend`: 15 M faces in one vertex-coloured mesh, MAP frame. Reference only, see rule 6.
  - `overview.ply`: the same mesh.
  - `wholedrive_top.png`: a top-down orthophoto of the 3DGS scene, useful for tracing the road layout and markings.
- There is **no HD map, survey or CAD** of Mcity, and none is needed. The layout comes from the drive photos
  and SfM, with the reference mesh for checking.
- `~/Projects/mcity-rec/` is the upstream pipeline repo: NuRec, the simulation tools, and the scripts that made the
  head mesh and the sky. Read it for provenance; do not write to it.

## 4. Scene hierarchy (Blender collections)

The groups say only **what an object is**. Place, season, variant and evidence are properties of the object.
`layout/classes.json` is the one list of object types: group, scoring row and other properties of each type. The build, the
checks and the scores all read it; none has a list of its own. A new type is added there first.

The finish of an object material (metal, roughness, coat, transparency, pattern) stands in `src/mcity/blender/finish.py`; its table
`PLACES` says which material a colour word means at which place.

Each physical instance is a parent Empty, `<type>_<id>`, at its real pose, with its parts as children, so that it can be
moved and exported as a unit. It carries its type as the property `class`. Collections and types use singular lower_snake names.
**Ids are fixed** in `layout/objects.csv` (name and place) and are never used again after an object was removed. Traffic-light
heads keep the ids of the artifact (`head_050`). The pieces of the ground and the woodland trees are numbered in order.

**Code and collections have the same folders** (user, 2026-12-25): an object in the collection `<group>/<family>/` is built by
`components/<group>/<family>/` or `components/<group>/<family>.py`. `scripts/check/verify.py` tests it. Where one builder makes several
types, the field `code` in `classes.json` names its folder. Code that several groups use lies in `components/shared/`. What stands where
is read from `layout/`; `scripts/build/` places it, furniture and equipment in `equipment.py`. The tree has twelve groups:

- `road/`: `surface/` (`intersection/`, `roundabout/`, `segment/`, `highway/`, `pad/`: the large paved test areas, `bridge/`: steel-grate
  deck at x ≈ 89–97, `rail_track/`: near −19, 133 m), `curb/`, `sidewalk/`, `marking/`, `cover/` (manholes, hand holes, valve covers,
  grates, inlets), `detail/` (`crack/`, `joint/`, `dirt/`: stains, tape). The details are thin sheets on the paving; see
  `components/road/lifts.py` for their heights
- `traffic_control/`: `signal/` (`head/`, `support/`: poles, mast arms, brackets, `wire/`, `crossing/`: at the railway),
  `sign/` (`regulatory/` with stop signs, `warning/`, `guide/` with overhead signs, `info/`, `construction/`, `post/`, `other/`),
  `channelizer/` (drums, cones, dividers, delineators, stanchions, sandbags)
- `road_protection/`: `guardrail/`, `barrier/`, `crash_cushion/` (with the sand barrels), `bollard/` (with light bollards, guard posts, post stubs)
- `roadside_unit/` (user, 2026-12-23): everything for V2X and sensing: `sensor/` (`camera_fisheye/`, `camera_dome/`, `camera_bullet/`,
  `camera_detection/`, `lidar/`, `radar/`), `antenna/`, `edge_device/` (the small boxes on poles), `cabinet/`, `mount/`. Nobody has
  confirmed `lidar` and `radar`: they are read from the shape, and their parts carry `type_confirmed = False`.
- `lighting/`: `pole/`, `arm/`, `luminaire/`, `banner/`
- `utility/`: `power/` (transformers, switch racks, meters, power cabinets, risers), `water/` (hydrants, hose block, drain end), `pole/`
  (utility poles, radio mast, poles beyond the fence)
- `street_furniture/`: `seating/` (chairs, tables, benches), `planter/`, `amenity/` (bins, racks, mailbox, parking meters, call posts)
- `structure/`: `town_front/` (the fronts of the town streets), `building/`, `tunnel/`, `frame/` (gantries, cantilever, test frames),
  `foundation/` (footings and slabs that stand alone)
- `enclosure/`: `fence/`, `gate/` (with key pads, light barrier and the `sliding_gate` in the east)
- `terrain/`: `ground/` (grass, gravel, beds, mulch, bare earth), `rock/` (boulders and the broken stone `riprap`), `edging/` (timber)
- `misc/` (user, 2026-12-25): loose things that belong nowhere else: snow maker, pump trailer, covered unit, hoses, pipes, pail, steel
  plates, loose block and board, bowl
- `vegetation/`: `tree/`, `shrub/`, `woodland/` (beyond the fence), each with `wood/`, `leaves/` and `needles/`; `tall_grass/`, `lawn/`.
  `shrub/` also holds the type `vine` (vines on the perimeter fence). Hide every `leaves` collection for the bare trees of winter (section 7).
  - Leaves vary in colour within a plant. The strengths stand in `VARIATION` (`components/vegetation/tree/kinds/__init__.py`), chosen by the
    user on 2026-12-24 ("the stronger version"); the node group `components/vegetation/plant_colour.py` applies them and is shared with the
    grass. With all strengths at 0 a leaf has the plain colour of its kind, and the colour check reads that plain colour. The lilacs have no
    yellowed leaves and a limit for the yellowest ones (user, 2026-12-24).
  - From v28 on, the plants lie in two folders of `scene/library/` (user, 2026-12-25). `src/mcity/blender/library.py` writes them:
    - `vegetation/`: the meshes, one numbered file per class: `tree_v#`, `shrub_v#` with the vines, `woodland_v#` and `grass_v#`. Each shape lies
      in one file only: with the trees or the shrubs if one of them stands inside the site, else with the woodland.
    - `material/`: the materials of all plants, each of them once. `plant_material.blend` is the current version, and all mesh files link to it,
      so a new colour writes no mesh again. Every version is also kept as `plant_material_v#.blend`. No material is ever taken out.
    - `versions.json` lists the versions each scene was built with. Render and check scripts give an older scene its own materials through
      `whole()` in `src/mcity/blender/common.py`. A scene opened by hand in Blender shows the current ones.
  - All other materials stay in the scene.
  - A test build needs a library folder of its own, because a build replaces the current plant materials for all scenes from v28 on.
  - The files directly in `scene/library/` belong to v22 to v27, which load them by that path. Never move, change or delete them.
    `vegetation_v1.blend` there is a link to `tree_v1.blend`, because v22 and v23 load the old name.
- `_eval/` (never exported): evaluation cameras, the Sun lamp, helpers

### 4.1 Layout files (all in MAP metres)

`layout/` and `layout/placements/` hold what was measured and decided by hand. `layout/fitted/` holds what scripts wrote: never
edit it, and never let a script write into a hand-measured file. `src/mcity/plan.py` joins the two where an object has both.
`layout/review/` lists views and sites that were looked at. `layout/rulers/` holds the true edges, for scoring only.

| File in `layout/` | What it holds |
|---|---|
| `classes.json`, `objects.csv` | the object types and their groups; the fixed ids and places of the objects |
| `known_findings.json` | findings of `scripts/check/verify.py` that are accepted, with the reason |
| `edges.json` | design outlines ("rings") of the road perimeter and the city blocks |
| `road_edges.json` | the measured pavement edge as a smooth offset from each ring, curb-and-gutter widths (one value, or `[station, width]` knots where the gutter pan tapers), curb-top widths (also one value or knots), the curb height where it is not 11.5 cm (`height`), shoulder widths; `ends`: where a curb runs down to the road, with length and last height; `section`: the measured cross-sections; an upright curb has a rounded foot, or a sharp one (`square`) where its ring names it; `rolled`: the stretches with the wide rolled one; `returns`: curbs that turn into a walk or a bed and run down, with foot line, back and length of the run-out; `sunk`: hollows of the gutter at inlets, as the depth of the foot of the curb along the ring; read by `components/road/surface/edges.py`; `across`: `joint` where the widths of a curb count from its joint with the road, needed at the nose of a median; `crest`: `[station, width]` knots of the flat top of the curb where it is not 16 cm. When a width of a curb changes, change its top and `crest` by the same amount: the foot stays |
| `roads.json` | paved stubs, concrete areas, gravel track, beds and patches, walks, roundabouts, medians, intersections; `refuge_tactile`: the red plates in the paths through the medians; `ground_steps`: lines where the ground breaks (timber edge, sunken pad). The height fit and the mesh do not smooth across them |
| `pedestrian.json` | curb ramps, red pads (given as an axis and size or as an outline, with the flush curb strip in front), median openings. `lift` holds the measured height of the front and back edge of each plate above street level, in metres; plates lie flush with the concrete around them. `flare`: for each side of a ramp the foot line and the top line between which concrete, curb and lawn rise to their full height, 0.2 to 0.4 m apart beside a lawn and 2 to 3 m on the paved corners of the town |
| `ground_beds.json` | mulch and bare earth under trees and in lawns: outline, height, photos, how sure |
| `markings.json` | stripes, stencils, crosswalks, hatches, black borders. A long line is one smooth curve through readings of both drives. `yellow_tones`: which rows are lemon or orange. `wear`: look of the worn paint; `solid`: colour of the paint film where it differs from the palette |
| `placements/covers.json` | manhole covers, hand holes, valve covers, grates and inlets: place, size, model, direction, height against the paving. `left_out`: places that turned out to be something else |
| `pavement_cracks.json`, `fitted/pavement_cracks.json`, `fitted/pavement_sealer.json`, `fitted/pavement_sealer_tone.png` | sealed and open cracks. The first file is made by hand: lines added, areas dropped. The second holds the lines, the third the outline of the sealer as the July photos show it, the fourth its light and dark places. Written by `scripts/measure/pavement_maps.py`, `pavement_cracks.py` and `pavement_sealer.py`, in this order |
| `fitted/paint_wear.json`, `fitted/paint_wear.png` | how much paint is left on every marking in July, as masks. Written by `scripts/measure/paint_wear.py`; run it again after a change of `markings.json`, the build stops until then. The look of worn paint stands in `wear` of `markings.json` |
| `fitted/crack_shift.json` | how far the cracks are moved from their traces, on a 2 m grid. The traces belong to the ground they were drawn on: after every change of the height run `scripts/measure/crack_shift.py`. Empty its `shift` before the cracks are traced again |
| `pavement_joints.json`, `fitted/pavement_joints.json` | joints of slabs, walks and curbs, seams and dark borders. The first file is made by hand: rules, places, looks; `invented` marks joints not seen in a photo. The second holds the places read by `scripts/measure/joints.py`; `placed` marks those that `scripts/measure/joint_place.py` moved onto single July photos. The widths belong to the colours of joint and paving: work them out again after a change of one of these colours |
| `surface_look.json`, `fitted/surface_average.json` | grain, stones, scrapes and bricks of the pavement materials, and the measured average colour of their texture, written by `scripts/build/surface_average.py`. The build stops when the average is older than the look |
| `fitted/scrapes.json` with `scrapes_street.jpg`, `scrapes_apron.jpg` | pale scrapes on the stamped street and on the apron, read from July photos. Written by `scripts/measure/concrete_scrapes.py`. The pictures are not in git |
| `pavement_light_areas.json` | outlines of parts of a surface that are clearly lighter or darker and end at a straight edge, such as the ground lane of the highway |
| `fitted/pavement_tone.json`, `fitted/pavement_tone.jpg` | light and dark areas of the paving; each material has an average of 1. Written by `scripts/measure/pavement_tone.py` from photos of both drives. The picture is not in git |
| `pavement_dirt.json` | stains, dirt and temporary tape on the paving. `show_temporary` switches the tape (on since 2026-12-25, user) |
| `fitted/groove_dirt.json` | dirt in the grooves of the rumble strips. Written by `scripts/measure/groove_dirt.py`; run it again after a change of the joints of the highway or of `rumble_strip` in `roads.json` |
| `gravel.json`, `fitted/edge_dust.json`, `fitted/gravel_average.json` | look of the crushed stone by place, dust and loose stone beside it, and the measured average colour of its texture. Written by `scripts/measure/edge_dust.py` and `scripts/build/gravel_average.py`; run both again after a gravel outline or its look changed |
| `riprap.json`, `fitted/riprap_top.json` | broken stone round the drain pipe in the south: large stones by place, sizes, colour, pipe; and the measured top of the pile |
| `weeds_in_pavement.json` | lines and points where plants stand in cracks and joints; read by the grass scripts. `tall` at a point: height and width of one tall stem in metres |
| `fitted/cover_ground.json` | height of the ground close around the covers, on top of the other corrections. Objects do not follow it: they stand on `work/feet.npy`, the ground without it. Written by `scripts/measure/cover_ground.py` |
| `fitted/road_grade.json` | correction of the height under roads, gravel and walks on a 1 m grid. Fitted by `scripts/measure/road_grade.py` from three sources: the camera tracks of both drives (constant camera height above the lane, about 1 cm), the agreement of the photos at trial heights along the edges, and tight groups of SfM points. Edge heights that contradict the lane beside them are left out. `--posts FILE` keeps the slow edge measurements for a refit |
| `fitted/paving_grade.json` | second, smooth correction of the paving in mm on the same grid, on top of `road_grade.json`. Written by `scripts/measure/paving_grade.py` from July photos alone, and only for whole areas in which three things agree: the camera track, the texture and lines seen from different directions, and the road edges. Empty it before a refit of `road_grade.json` |
| `fitted/edge_grade.json` | third correction of the paving in mm on the same grid, on top of the two above: what all edges of paint, cracks, joints and borders within 2.5 m have in common when July photos look at them from both sides. Written by `scripts/measure/edge_grade.py` from the readings of `scripts/measure/edge_judge.py`. An area is corrected only where two passages agree; areas that the camera track, photos kept out of the fit or the texture between the edges contradict are named in `DOUBT` of the script and stay as they were. The script adds to the present file, because the readings were taken on ground that contains it: remove the file only before a repetition on ground built without it. Empty it, too, before a refit of `road_grade.json` or `paving_grade.json`. After every change of it run `crack_shift.py` and `paint_wear.py` again for the cracks and strokes on the moved ground |
| `fitted/curb_section.json` | the real cross-section of the curbs, as read at the open joints between their castings: how far the gutter falls to the foot of the curb (`fall`), height of the top above the gutter joint (`height`, goes before `road_edges.json`), shift of the face (`face`), in metres along each ring. Read by `scripts/measure/curb_section.py` in the photos of each drive on its own, written by `scripts/measure/curb_profile.py`. On these rings gutter and curb are level across the street and all heights count from the joint with the road. The values are heights of the real curb: they stay when the ground is corrected |
| `review/july_camera_height.json` | the July instants whose camera height is wrong by 3 to 8 cm. The road there is right to 1 to 2 cm under three or four November passages. Never read places or heights from these photos; `steady()` in `scripts/measure/edge_ortho.py` leaves them out |
| `fitted/terrain_grade.json` | correction of the grass height on a 1 m grid; zero on pavement, curbs and walks. It also covers sloping gravel shoulders and beds. Fitted by `scripts/measure/terrain_grade.py` from the lowest SfM points of both drives and the fence feet |
| `fitted/ground_corrections.json` | local correction on top of the two grades, in mm on a 0.25 m grid: banks, ditches, narrow lawns and a few walks where the fits above were off by more than 4 cm. Curbs do not move; the lawn of medians does; pavement moves only inside the boxes `pavement` of `ground_heights.json`. Under the cast curbs of the roundabouts it runs straight (`--curbs` does only this). Written by `scripts/measure/ground_correction.py` from readings of `scripts/measure/ground_height.py` (heights where photos of one drive agree, each drive on its own) |
| `fitted/ground.npz`, `fitted/lawn_colour.npz`, `fitted/survey_views.json`, `fitted/s_iter.json` | inputs that every build needs and that are not in git (user, 2026-12-25): the first height grid of the ground, from the SfM points; the lawn colour in the July photos; the 3,075 July camera views; the 615 views of S-iter. Written by `src/mcity/ground.py`, `scripts/measure/lawn_colour.py`, `scripts/measure/survey.py` and `scripts/score/cameras.py`. `scripts/README.md` lists all files that another machine needs besides the repository |
| `fitted/n24_registration.json`, `fitted/n24_grade.json` | rigid move of the November drive into the July frame, and local height changes measured in it |
| `ground_heights.json` | ground heights read by hand (`heights`: the surface as drawn; `bare`: the ground below curbs and walks), boxes whose readings are wrong (`ignore`), and boxes where the pavement itself is corrected (`pavement`); input of `scripts/measure/ground_correction.py`. A pavement box may name its own limit in metres as a sixth value |
| `hill.json` | the grassed hill behind the north-east fence, on a 6 m grid; fitted to its skyline in the July photos. `src/mcity/ground.py` adds it to the terrain |
| `placements/site.json` | buildings, barriers, furniture, signs, lamps; guardrail runs with their measured rail height (`top_z`), the state of every post and block in `guardrail_notes`. Street lamps, by lamp number: `lamp_footings` (MAP height of the top of the footing; the ground does not move it), `lamp_footing_radius`, `lamp_lean` (metres the cap stands off the foot), `lamp_tilt` (degrees the head points up), `lamp_outlets` (height of the socket above the footing where it is not 0.425 m), `lamp_sockets` (a second socket on the back), `lamp_socket_colours`; the same for the globe lamps with `globe_`, and `north_globes`: socket on the north side. `sleeve_footings`: MAP height of the footings of the bollards with sleeves. `gates`: each barrier gate with named, measured fields. `guy_anchors`: fields in `guy_fields`. `corner_walls`, `corner_screens`: the walls between the shop fronts. Signs: `post_ends` (metres the post ends below or above the upper edge of the plate, read from behind), `tube_joints` (height and widths of a post in two tubes), `plates_aside`, `back_labels`, `curve_makes`, `slim_keep_right` (makes of the symbols). `globe_ribs`: ribs of the cage per globe lamp. `ballast_makes`: shapes of the sandbags. `drum_tyre_radius_m`: one value per drum. `divider.posts`, `posts_stand`: place, turn and lean of each yellow post. `gantry_frames.truss.seat_plate`. `guardrail_profiles.*.terminals`: the ends of the rail as place:splice:rise:radius:angle:centre[:square]. The last field of a row of `facade_sections` may be a table of bends. `planters` (place, planting, turn) with `plantings` (the plants of each kind), `tall_pots`, `leaning_furniture`, `creased_plates`, `office.door`, `garage.overhang`, `far_gate`; `bare_sign_posts` with "coupled": a post on a breakaway coupling |
| `placements/vegetation.json`, `placements/limbs/` | trees and shrubs inside the site and single trees beyond the fence, measured in the July photos; limbs traced in the November photos; `outline` in a file of limbs: edges of the July crown in metres, which the leaves then follow. `leaning`: metres the top of a tree moves against the upright model; `corrections`: rows of `fitted/woodland.json` corrected by hand, never in that file itself; `vines`: vines on the fence, by run and station of `fences.json` and their cover in cells of 10 cm, read on July photos unrolled onto the fence |
| `fitted/woodland.json` | the woodland beyond the fence. Written by `scripts/measure/vegetation.py` and `tree_skyline.py`; since v29 `scripts/measure/tree_cover.py` fits all plants at once to the open sky of the July photos. Fit from the present rows; running the first two again would lose the fit |
| `fitted/camera_paths.json` | places where the cameras of both drives passed, one for every four metres. Written by `scripts/measure/camera_paths.py`. The rows of the woodland name the plain kind; `seen_near` in `components/vegetation/tree/kinds/__init__.py` takes the kind with `_near` (small folded leaves, same crown) where a camera comes so close that a leaf would look longer than about 8 pixels |
| `fitted/plant_tint.json` | colour of single woodland plants against their kind, by leaf material and place. Written by `scripts/measure/plant_tint.py` from July photos and a lit render |
| `placements/tall_grass.json` | stands of tall grass, reeds and weeds: outline, kinds, height range; stands with `stone` are weeds in crushed stone. `edge`: a small kind beside paving, which also closes gaps; `fill`: closes gaps only; `lean_over`: metres the plants reach over the paving |
| `fitted/grass_clumps.json` | the clumps in these stands. Written by `scripts/build/tall_grass.py` |
| `fitted/gravel_plants.json` | share of the gravel hidden by plants, in cells of a quarter metre, from July photos. Written by `scripts/measure/gravel_plants.py`; run it again when a gravel outline changes |
| `fitted/fence_plants.json` | height of the plants at the foot of the screened fences, every half metre, from July photos; null = not seen. Written by `scripts/measure/fence_plants.py`. Single plants are too thin for it: they are entered by hand under `single` in `placements/tall_grass.json` |
| `placements/lawn.json` | mown lawns: blade height (6 to 8 cm, set by the user on 2026-12-23), lower blades beside paving, colours, mowing lines |
| `fitted/lawn_average.json` | the measured average colour of the lawn texture. Written by `scripts/build/lawn_average.py` |
| `placements/facades.json` | openings, panels and trim of the building fronts, printed panes and signs; `rears`: panels, posts and rails on the back |
| `placements/prints.json` | the pictures on cloths, banners and shop windows: per panel its place, the photos, places of known colour and places to fill |
| `fitted/prints/` | the picture sheets, one material each (`front_print`, `window_print`, `banner_print`), and `sheets.json`: place of every panel on its sheet and the average colour. Written by `scripts/measure/prints.py`. `front_folds.json` and `front_light.png`: folds of the cloth of facade_003, written by `scripts/measure/cloth_folds.py`. The PNGs are not in git, but the build needs them |
| `placements/fences.json` | fence posts and rails, gates; `banners` and `torn_banners` by the name of their picture; `bands`: heights of the tension bands per end post, the other end posts follow the rule named there |
| `placements/signal_supports.json`, `placements/traffic_light_heads.json` | signal posts, arms, span wires; `pedestals`: base and slab of each pedestal post; `feet`: slabs of the steel posts, with a slope where one slopes with the walk; `traced`: cable coils as measured curves; the 73 heads (section 3.4) |
| `placements/devices.json`, `placements/equipment.json` | radios, cameras and sensors on poles; yard equipment |
| `placements/water_tower.json` | the water tower north of the site: profile, painted outlines, letters (`words.pen`: stroke width), antennas (`frames`, `panels`, `pipes`, `stubs`, `ports`); `about` names what is guessed |
| `placements/covered_unit.json` | shape and painted marks of the blue foam block, from its silhouettes in the photos of both drives |
| `placements/far_buildings.json` | three buildings outside the fence that show above the trees; guessed sides are named in the file |

Devices on street lamps: rows in `devices.json` keep the place of an upright column. `plumb()` and `follow()` in
`components/lighting/pole/model.py` move them onto the measured, leaning one.

Measure ground edges on the orthophotos of `scripts/measure/edge_ortho.py`. Use road level for asphalt, gravel and paint, and
the version 11.5 cm higher for curb tops and walks. The ground height must be right first: an edge read at a wrong height
lands 2 to 4 cm to the side per centimetre. After any change of
the height grid, move every outline by that slope times the height change, or read it again; the cracks too (`scripts/measure/crack_shift.py`).
Compare photo and render one feature at a time, with a threshold of its own for paint, sealer and concrete: paint that fits hides cracks that do not. Drawn at road level, a curb top is displaced by up to 40 cm.
Upright surfaces (fences, facades) are unrolled with `scripts/measure/face_ortho.py`.
The curb top ends at its joint with the walk, a thin light or dark line that is visible in both drives. Read it on a strip
unrolled along the curb: its distance from the curb face varies by up to 20 cm. Do not infer it from a standard width.
An edge that reads differently from the front than along itself has the wrong height. Views along the edge give its place;
the joints of the slab, compared between photos from many directions, give its height.
A straight edge line beside a shaded pavement edge shows whether the traced edge bulges.
Guardrails, barriers and manholes hide or imitate the edge of a shoulder. Read shoulders on strips that reach 4 to
6 m from the asphalt, in both drives, before trusting a fit.
`work/site.npz` and `work/foundations.npy` hold the bare ground. The height of curbs, walks, ramps and the lawn beside curbs comes on top of it, from
`components/road/sidewalk/profile.py`. The lawn lies level with the curb top at the curb and falls back to the ground within 1 m.
The height grid `work/foundations.npy` starts at (−75, −48) with 25 cm cells. Snakemake rebuilds it, and places the grass again, when a
file changes that it depends on.
Do not refit `road_grade.json` or `terrain_grade.json` under the present `ground_corrections.json`: empty it first, then measure and
fit it again. The readings behind it are in `work/ground_height/`. `scripts/measure/ground_correction.py` compares the hand heights with the
mesh in `work/`, so run `scripts/build/mesh.py` after each fit. After a small change fit again with `--only X0 Y0 X1 Y1`: a new fit
of the whole site moves uncertain places by some centimetres. Leave out readings on footings, boulders and shrubs (`--objects`).
`scripts/measure/edge_place.py` finds the place and the height error of whole edges from many photos at once.
`scripts/measure/lawn_colour.py` reads the photos and is needed only when its inputs change. The lawn blades and the wire mesh of the fences carry the property
`hide_in_measurement_passes`: the scoring passes leave them out, so they measure the ground below the blades and the cloth behind the wire.

## 5. Evaluation protocol (every stage)

- **Cameras:** evaluate the full shared sample in rule 5. Each pose and lens comes from its own calibrated rig.
  Pool observations across inputs before computing scores, ranking objects or mapping uncertainty.
  Keep calibration and registration diagnostics with the result. Organize outputs by version and purpose.
- **Render:** Cycles + OptiX (rule 1), Standard view transform unless a stage decides otherwise.
  Use lossless PNG compression for the padded camera renders. Keep the calibrated grid for the lens warp.
  The native review and matched crops use the 1920 × 1200 photo grid.
- **Compare against the photos:**
  - mask out the ego hood (cameras 0 and 5) and, where relevant, the sky;
  - make side-by-side and overlay contact sheets;
  - include registered imagery for the eastern gravel return in the reference map. Use
    `scripts/measure/ortho.py --n24 --resolution 20` before `scripts/measure/reference.py`;
  - audit visible outlines across the full camera sample and inspect matched photo and render crops for
    each assembly. Check multiple angles and retain low-confidence cases. See [object review](docs/detail-review.md).
  - compute metrics suited to the stage: geometry and placement in stage 1; colour, light and perceptual realism in
    stage 2; in stage 3 check that dry July still equals the picture without the system (section 7).
  - The numbers are guides; the user also judges by eye.
- **Stage 1 scorecard** (user, December 2026): score every version on completeness, surface kind, base colour and position,
  with `scripts/score/stage1_score.py`. Always state how much of the scene each score was measured on.
  - Surface kind and colour: `scripts/score/material_check.py`.
  - Position: curbs, road and ground edges against `layout/rulers/edge_reference_final.json`; markings with
    `scripts/score/position_lines.py`; place and facing of objects with `scripts/score/position_objects.py`.
  - Brightness of every material against the July photos: a table beside the score, for information only. It reads the page views in
    `eval/<stage>/photo_render_vNN/raw`, so render these before the evaluation.
  - `scripts/score/evaluate_stage1.py --scene FILE --version vNN --output eval/stage1/evaluation_vNN` runs every
    measurement on a saved scene and writes the table. It stops once for the surface crops, which are read by eye.
    Compare two versions only when both were scored with the same scripts. With `--readings` of an earlier version its
    surface readings are used again: the scene's material at each of these photo pixels is read anew.
  - A score depends on the shapes of the scene alone. Never sample faces by their place in a list: use
    `scripts/score/surface_points.py` (even points, or a draw that belongs to a place). After a change of a measurement run
    `scripts/check/face_order.py`, which mixes the faces and must get the same numbers.
  - `layout/rulers/edge_reference_final.json` is the ground-edge ruler since v18: repeated blind readings at the measured surface
    height. Since v24 every kind of surface counts as an edge partner, the distance is taken at the point itself, and four edges have
    corrected names (user, 2026-12-24). Compare v24 with v23 only by a table of v23 made with the same rules. `edge_reference.json`, `edge_reference_photo.json` and the `_true` files are earlier rulers, kept for comparison.
    All of these, and the sets in `eval/stage1/edges_*`, are for scoring only. Never use them to correct the layout.
- **Low-confidence heatmap:** a top-down map of the whole site, coloured by how uncertain the model is there. It
  combines:
  - camera coverage (views, distance, angle);
  - SfM ground point density in accordance with rule 11;
  - the render-vs-photo error of the stage;
  - layout tracing ambiguity.

  List the worst regions with their map coordinates, so the user can re-scan them.
- **Records:** keep each evaluation run's renders, metrics and sheets under `eval/<stage>/<run>/`, together with the
  exact sample, the script versions and the render settings. Keep everything under `eval/` local, including
  Markdown reports, inventories and rebuild notes. Never commit files from this directory.
  Keep only the newest two versions of each folder type under `eval/stage1/`. Check the retained
  results and their links before pruning older versions. Preserve unversioned resources.

## 6. Working conventions

- **Never modify** `data/`, `references/` or `~/Projects/mcity-rec/`. Treat `sky/mcity_sky.blend` and the existing
  `components/` assets as user-owned inputs: copy them before changing them.
- **One command.** `snakemake --config version=vNN` builds and checks a scene; see [scripts](scripts/README.md). Each version is
  built once, becomes read-only and keeps its sources in `scene/sources/`.
- **One writer per file.** Agree with the other agents before editing a file of theirs. Do not edit code or layout while a
  build runs. After a change of structure only, the new scene must equal the old one (`scripts/check/same_scene.py`).
- **One queue for heavy work** (user, 2026-12-24). The session "resource manager" looks after the workstation. Start every Blender
  render, build, evaluation and any command above 4 GB or 4 threads through `workflow/jobs.py`, in the background, because it may
  have to wait: `python3 workflow/jobs.py run --kind render --name "tree crops" -- blender -b …`. It starts a job when its memory,
  graphics memory, threads and GPU share are free, and stops only that job when it takes far more memory than it asked for.
  `kinds` lists the measured costs, `status` says what runs and what waits. Render many views in one Blender as an animation
  (`render.py --batch`): single stills cost 6 s of preparation each.
- **Rebuild from scripts.** Build the scene with scripts run headless, not by hand. Measured inputs (layout,
  placements, poses) live in text or JSON files in the MAP frame, so the .blend files can always be rebuilt.
- **Write files in the scratchpad or the project, never `/tmp`.** Do not leave stray files in the repo root.
- **Report honestly.** Each stage ends with a short report in `eval/<stage>/`: what was built, the metrics, the contact
  sheets, the low-confidence map and the known gaps.
- **--arguments over environment variables.** When creating scripts or program, please make the arguemnts passing 
  explicitly rather than using environment variables.

## 7. Environment control system

**Status (2026-12-24): design, not built.** A trial on v23 worked; its script and picture are in `work/conditions_trial/`.
Update this section when a part is built.

One scene shows every season and weather. Never copy the scene, a Blender scene or a view layer for one combination.

**Four independent choices.** No two choices control the same value, so every combination works.

| Choice | Options | Controls |
|---|---|---|
| `season` | `summer`, `autumn`, `winter` (`spring` later) | leaves shown or hidden, leaf colour, grass colour |
| `ground` | `dry`, `wet`, `snow` | wetness, puddles, snow depth |
| `falling` | `nothing`, `rain`, `snow` | the layer of raindrops or snowflakes |
| `sky` | `clear`, `overcast`, `fog` | sky, sun strength, fog |

**Presets** name one option of each choice and nothing else. They stand in `layout/conditions.json`, with the values behind each
option:

```json
"winter_snow": {"season": "winter", "ground": "snow", "falling": "snow",    "sky": "overcast"},
"after_snow":  {"season": "winter", "ground": "snow", "falling": "nothing", "sky": "clear"},
"autumn_rain": {"season": "autumn", "ground": "wet",  "falling": "rain",    "sky": "overcast"}
```

**Effects of two choices** stand as rules in one place in the code, never in a preset. Example: the lawn blades disappear when the
snow is deeper than they are high (6 to 8 cm); tall grass still sticks out. No season hides the grass by itself.

**In Blender:**

- The scene holds the state as custom properties (`wetness`, `snow`, `leaf_age`, `grass_age`, …), all 0 for dry July.
- One shared node group in every material reads them with Attribute nodes of type View Layer. Each material states only its own
  reaction, such as how porous it is. A new material gets the node group too, also in the plant libraries.
- Snow, rain and snowflakes are layers of their own. They are not parts of any object.
- Blender 5.3 cannot drive or animate the visibility of a collection. An add-on therefore hides the leaves. Its panel offers the
  presets, the four choices and sliders. The same code runs from the command line for renders.
- Skies follow rules 7 and 8: our own maps or procedural nodes, no downloads. A sky other than `clear` needs a weaker sun.

**Rules:**

- **Dry July is the default** and the only state that is scored against the July photos. Every version is saved in it.
- With all values at 0 the picture must equal that of the same build without the system.
- Snow does not lie under roofs or in the tunnel. Puddles follow the measured road heights.
- The tree builder and the grass builder own the plant materials: agree with them before changing these (rule 14).
