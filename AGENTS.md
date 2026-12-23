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
   collections ("subfolders"). Example: `traffic_light/` → `pole/`, `head/`, `wire/`. The categories are in section 4.
   More can be added when needed; record each addition in section 4.
3. **Traffic-light heads (partially done):**
   - Positions: `components/traffic_lights/heads_map_xyz.csv` (MAP frame) and the artifact "Mcity Traffic Lights",
     https://claude.ai/artifact/R7VrC8urk5up94DWLErqGS. Both are approximate, so **refine every head against the
     photos** (section 3.4).
   - **All lamps are off for now.**
4. **Three stages, in order:**
   - **Stage 1:** mesh and basic material (geometry, layout, flat or simple materials).
   - **Stage 2:** detail geometry (damaged, bended, etc), lighting (sun, sky, exposure and colour matched to the photos).
   - **Stage 3:** photo-realism (PBR materials, wear, dirt, scratches, cracks, stains, decals, fine detail).

   Wait for the user's approval before starting the next stage.
5. **Evaluate every stage from the SfM backbone cameras** (section 5): render from the real camera poses and
   intrinsics, and compare with the real photos.
   - While developing, use the fixed sample **S-iter**: every 5th backbone instant × 5 cameras = 123 instants =
     **615 images**.
   - For the December 17 road review, supplement S-iter with the 13 requested instants in
     `layout/review.json` across all five cameras. g4166 already belongs to S-iter. Keep the original
     615 views first, then append the 60 unique additions for 675 views at 135 instants.
   - Append all six views at the 48 instants in `layout/n24_review.json`. The shared evaluation sample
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
    - Markings lie on the road mesh itself, lifted 1 cm, so the road never shows through.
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
- Apply `layout/n24_registration.json` to November poses and points once. The two survey origins differ and
  a vertical bias remains after geographic conversion alone. Refit with `scripts/register_n24.py` and
  validate with `scripts/check_n24.py` if either SfM solution changes. Keep July coordinates fixed.
- `layout/n24_grade.json` stores local adjustments to the July ground grid. `scripts/n24_grade.py` measures
  them from registered camera heights and SfM ground points. No November files are needed to use these values.
- Generate the shared sample with `.venv/bin/python scripts/review_sample.py`. Keep each view's camera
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

- **`components/traffic_lights/heads_map_xyz.csv`:** the 73 heads in the MAP frame.
  - Columns: `page_head` (id 0–72, as in the artifact), `search_head`, `map_x`, `map_y`, `map_z`,
    `height_above_road_m`, `facing_deg` (compass bearing, 0 = north, 90 = east; empty when unknown), `seen_lit`,
    `position_from`.
  - **Approximate.** For example, head 50 is listed at (89.175, 160.088, 10.223) facing 284°, while its photo fit
    (`references/head050_blender`) is (89.27, 160.08, 10.21) facing 272.5°. Refine every head's position and yaw
    against its photos.
- **Refined poses:** `layout/placements/traffic_light_heads.json` is the source of truth. The initial estimates from
  `scripts/s0_refine_heads.py` are superseded for five heads by matched views. Preserve rows with `matched_views`
  when re-estimating poses. `eval/stage0/heads_fit.md` records the initial fits.
- **Head types found in the photos** (stage 0):
  - **cluster heads:** 37, 47, 52 and 54, on the y ≈ 195 span wire, are 3-lens cluster heads, not the vertical
    3-section head. They need their own component.
  - **backplates:** the mast-arm heads carry backplates with a yellow border (e.g. 4, 11, 15, 49, 53). The fit
    chooses the backplate variant where it explains the photos better.
- **Artifact** https://claude.ai/artifact/R7VrC8urk5up94DWLErqGS (`data.json`): the same 73 heads, with per-head notes
  and photo lists. Its facing sources (`fs`: lit, lens, pole, several, unknown) are cached in
  `work/artifact_heads_meta.json`.
  - Its `x`/`y` are pixels on a satellite image, not map coordinates; use the CSV for positions.
  - Notes worth knowing:
    - heads 2, 3, 57, 60 and 61 are pedestrian signals;
    - 58/70/71 and 65/72/62 are each one pole with 3 heads facing N/E/S;
    - 59/63 are one pole with 4 heads.
- **Head mesh** `components/traffic_lights/head/`: the Econolite 3-section 12 in polycarbonate head (built by
  `econolite_head.py`).
  - Files: `.blend`, `.glb` and `.npz`; a `_backplate` variant for heads 22 and 25; the old flat-lens version.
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

Scene collections use singular lower_snake names. Each physical instance is a parent Empty, `<type>_<id>`, at its real
pose, with its parts as children, so that it can be moved and exported as a unit. Traffic-light heads keep the CSV's
ids (`head_050`). Reusable assets live in `components/<category>/<type>/` with plural category names (existing:
`components/traffic_lights/`).

- `road/`
  - `intersection/`, `roundabout/`, `crossing/` (western railway crossing near −19, 133 m), `segment/` (plain road),
    `highway/`
  - `pad/`: the large paved test areas (the north-east circle pad, the south-east lot)
  - `bridge/`: the steel-grate bridge deck on the east-west road at x ≈ 89–97
  - `sidewalk/`, `curb/`, `marking/` (lane lines, stop bars, crosswalks, arrows, text, the "M" logo)
  - `guardrail/` (highway guardrail), `barrier/`: concrete jersey barriers and steel crash cushions
- `building/`: fake buildings and facades, fake tunnel, highway gantry (structure), bus station, fence
- `street_lamp/`: per lamp: `pole/`, `arm/`, `luminaire/`
- `traffic_light/`: `pole/` (with mast and sensor arms), `head/` (vehicle and pedestrian heads), `wire/` (span wires, hangers and service loops)
- `traffic_sign/`:
  - signs, by kind: `stop/`, `warning/`, `regulatory/`, `guide/`, `construction/`, `overhead/` (on the gantries),
    `info/`, `other/`. Railway signs (crossbuck) go under `other/` until one is found.
  - `post/`: sign posts.
  - `channelizer/`: orange drums, cones, sand barrels and barricades (component: `components/traffic_signs/`)
- `misc/`: cabinets, snowmaking machine, banners, roadside V2X units (RSU), hydrants, manholes, benches, bollards, pails,
  utility poles, other posts, street furniture (racks, dispensers, bins, tables and chairs), unclassified small objects
- `vegetation/`: `tree/`, `shrub/` (shrubs, tall grass and cattails, hedges)
- `terrain/`: grass, gravel shoulders, dirt lots, ditches (everything that is ground but not road)
- `background/`: tree line and terrain beyond the fence, distant buildings, the water tower
- `_eval/` (never exported): evaluation cameras, the Sun lamp, helpers

### 4.1 Layout files (all in MAP metres)

| File in `layout/` | What it holds |
|---|---|
| `edges.json` | design outlines ("rings") of the road perimeter and the city blocks |
| `road_edges.json` | the measured pavement edge as a smooth offset from each ring, curb-and-gutter widths (one value, or `[station, width]` knots where the gutter pan tapers), curb-top widths (also one value or knots), shoulder widths; read by `components/roads/surface/edges.py` |
| `roads.json` | paved stubs, concrete areas, gravel track, beds and patches, walks, roundabouts, medians, intersections; `refuge_tactile`: the red plates in the paths through the medians |
| `pedestrian.json` | curb ramps, red pads (given as an axis and size or as an outline, with the flush curb strip in front), median openings. `lift` is the measured height of a plate or path above street level, in metres |
| `markings.json` | stripes, stencils, crosswalks, hatches |
| `road_grade.json` | correction of the height under roads, gravel and walks on a 1 m grid. Fitted by `scripts/road_grade.py` from three sources: the camera tracks of both drives (constant camera height above the lane, about 1 cm), the agreement of the photos at trial heights along the edges, and tight groups of SfM points. Edge heights that contradict the lane beside them are left out. `--posts FILE` keeps the slow edge measurements for a refit |
| `terrain_grade.json` | correction of the grass height on a 1 m grid; zero on pavement, curbs and walks. It also covers sloping gravel shoulders and beds. Fitted by `scripts/terrain_grade.py` from the lowest SfM points of both drives and the fence feet |
| `hill.json` | the grassed hill behind the north-east fence, on a 6 m grid; fitted to its skyline in the July photos. `src/mcity/ground.py` adds it to the terrain |
| `placements/site.json` | buildings, barriers, furniture, signs, lamps; guardrail runs with their measured rail height (`top_z`) |
| `placements/vegetation.json` | trees and shrubs inside the site, measured in the July photos, and the woodland outside it. Written by `scripts/vegetation.py`, which rewrites only the `outside` group |
| `placements/facades.json` | openings, panels and trim of the building fronts |
| `placements/fences.json` | fence posts and rails, gates, banners |
| `placements/signal_supports.json`, `placements/traffic_light_heads.json` | signal posts, arms, span wires; the 73 heads |
| `placements/devices.json`, `placements/equipment.json` | radios, cameras and sensors on poles; yard equipment |

Measure ground edges on the orthophotos of `scripts/edge_ortho.py`. Use road level for asphalt, gravel and paint, and
the version 11.5 cm higher for curb tops and walks. The ground height must be right first: an edge read at a wrong height
lands 2 to 4 cm to the side per centimetre. After any change of
the height grid, move every outline by that slope times the height change, or read it again. Drawn at road level, a curb top is displaced by up to 40 cm.
Upright surfaces (fences, facades) are unrolled with `scripts/face_ortho.py`.
The curb top ends at its joint with the walk, a thin light or dark line that is visible in both drives. Read it on a strip
unrolled along the curb: its distance from the curb face varies by up to 20 cm. Do not infer it from a standard width.
An edge that reads differently from the front than along itself has the wrong height. Views along the edge give its place;
the joints of the slab, compared between photos from many directions, give its height.
A straight edge line beside a shaded pavement edge shows whether the traced edge bulges.
Guardrails, barriers and manholes hide or imitate the edge of a shoulder. Read shoulders on strips that reach 4 to
6 m from the asphalt, in both drives, before trusting a fit.
`work/site.npz` and `work/foundations.npy` hold the bare ground. The height of curbs, walks, ramps and the lawn beside curbs comes on top of it, from
`components/roads/sidewalk/profile.py`. The lawn lies level with the curb top at the curb and falls back to the ground within 1 m.
The height grid `work/foundations.npy` starts at (−75, −48) with 25 cm cells. Rebuild it with `scripts/mesh.py` when
`src/mcity/ground.py`, `road_grade.json`, `terrain_grade.json` or `n24_grade.json` changes.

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
    `scripts/ortho.py --n24 --resolution 20` before `scripts/reference.py`;
  - audit visible outlines across the full camera sample and inspect matched photo and render crops for
    each assembly. Check multiple angles and retain low-confidence cases. See [object review](docs/detail-review.md).
  - compute metrics suited to the stage: geometry and placement in stage 1, colour and light in stage 2, perceptual
    realism in stage 3.
  - The numbers are guides; the user also judges by eye.
- **Stage 1 scorecard** (user, December 2026): score every version on completeness, surface kind, base colour and position,
  with `scripts/stage1_score.py`. Always state how much of the scene each score was measured on.
  - Surface kind and colour: `scripts/material_check.py`.
  - Position: curbs, road and ground edges against `layout/edge_reference_final.json`; markings with
    `scripts/position_lines.py`; place and facing of objects with `scripts/position_objects.py`.
  - `scripts/evaluate_stage1.py --scene FILE --version vNN --output eval/stage1/evaluation_vNN` runs every
    measurement on a saved scene and writes the table. It stops once for the surface crops, which are read by eye.
    Compare two versions only when both were scored with the same scripts.
  - `layout/edge_reference_final.json` is the ground-edge ruler since v18: repeated blind readings at the measured surface
    height. `edge_reference.json`, `edge_reference_photo.json` and the `_true` files are earlier rulers, kept for comparison.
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
- **Rebuild from scripts.** Build the scene with scripts run headless, not by hand. Measured inputs (layout,
  placements, poses) live in text or JSON files in the MAP frame, so the .blend files can always be rebuilt.
- **Write files in the scratchpad or the project, never `/tmp`.** Do not leave stray files in the repo root.
- **Report honestly.** Each stage ends with a short report in `eval/<stage>/`: what was built, the metrics, the contact
  sheets, the low-confidence map and the known gaps.
- **--arguments over environment variables.** When creating scripts or program, please make the arguemnts passing 
  explicitly rather than using environment variables.
