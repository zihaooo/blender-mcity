# Scripts

One command builds a scene from the layout and checks it. It runs only what is missing or whose inputs changed:

```
snakemake --config version=v24            # ground, grass, scene, checks, copy of the sources: about two minutes
snakemake --config version=v24 -n         # only say what would run, and why
snakemake evaluation --config version=v24 # measure and score it, about half an hour
```

A version is built once: its scene and libraries become read-only, and the sources lie in `scene/sources/`.
Give every test build a library folder of its own (a private copy of the project, or `build.py --library`). A build puts its plant materials in
the place of the current ones, which all scenes from v28 on link to.
The steps and their limits are in `workflow/`. Snakemake is installed on its own with `uv tool install snakemake`.

| Folder | What its scripts do | Reads | Writes |
|---|---|---|---|
| `measure/` | read the photographs and the SfM points; a person looks at the result | `data/`, `layout/`, `work/` | `layout/fitted/`, `work/` |
| `build/` | turn the layout into the ground, the grass and the scene | `layout/`, `components/`, `work/` | `work/`, `scene/`, four files in `layout/fitted/` |
| `check/` | test a saved scene without rendering | `scene/`, `layout/` | nothing, or a list of findings |
| `score/` | render a scene and compare it with the photographs | `scene/`, `data/`, `layout/rulers/` | `eval/` |
| `archive/` | tools of versions 1 to 16, no longer used | | |

Code that several scripts share lies in `src/mcity/`, code for Blender in `src/mcity/blender/`, one model per object type in `components/`, in
the folders of the collections. `build/equipment.py` places furniture and equipment, `build/roadside.py` calls everything beside the road in order.

## Files that a build needs and that are not in Git

A copy of the project on another machine needs these files besides the repository. Snakemake names each one that is missing.

| File | Made by |
|---|---|
| `layout/fitted/ground.npz` | `python -m mcity.ground` |
| `layout/fitted/lawn_colour.npz` | `measure/lawn_colour.py` |
| `layout/fitted/survey_views.json` | `measure/survey.py` |
| `layout/fitted/s_iter.json` | `score/cameras.py` |
| `layout/fitted/`: `paint_wear.png`, `pavement_sealer_tone.png`, `pavement_tone.jpg`, `scrapes_street.jpg`, `scrapes_apron.jpg` | see section 4.1 of `AGENTS.md` |
| `layout/fitted/prints/*.png`, one for each sheet in `sheets.json` beside them | `measure/cloth_folds.py` for `front_light.png`, then `measure/prints.py --sheet NAME` for every sheet |
| `sky/mcity_sky.blend` | given |
| `data/mcity_fns/sfm/backbone/sfm_full.npz` | given with the drive |

What a build needs in `work/` it makes itself: `site.npz`, `foundations.npy` and `feet.npy` (`build/mesh.py`), `road_details.npz` and
`covers.json` (`build/road_details.py`), `lawn.npz` (`build/lawn.py`). Measuring, scoring and placing tall grass also read `ref_objects.npz`
and `sfm_objects.npz` (`measure/survey.py`), `canopy_limit.npz` (`measure/canopy.py`) and `review.json` (`score/review_sample.py`).

## After a change

| Changed | Do |
|---|---|
| any layout or component file | run the command above with a new version number |
| objects added, moved by more than 5 mm, or removed | `check/verify.py` lists them. If the change is meant, run `check/register.py -- --write` on the new scene |
| a new object type | add it to `layout/classes.json`; the build stops at a type it does not know |
| only the structure of the code | build, then compare with the scene before: `check/same_scene.py` must say THE SAME |
| a script in `score/` | `check/face_order.py --passes eval/stage1/evaluation_vNN/passes --output work/face_order`: mixed faces must give the same numbers |
| the place or number of a cover | `measure/cover_ground.py`, then build: the ground around it follows the casting |
| a colour of a joint or of the paving beside it | the widths in `looks` of `layout/pavement_joints.json` belong to these colours: work them out again |
| a marking or the road below it does not meet the photo | `measure/paint_shift.py` (black-and-white difference of photo and model along every line), `measure/paint_solve.py` (place or height?), first the height with `measure/paving_grade.py`, build the mesh, measure again, then `measure/paint_refit.py --write`; letters and arrows with `measure/stencil_fit.py`; joints beside it with `measure/joint_place.py` |
| any road edge does not meet the photo | the signed error map: `measure/view_positions.py` and the renders of the views, `measure/edge_find.py` (boxes round every shifted edge), `measure/edge_judge.py` (asks the other photos: place or height?), `measure/edge_grade.py` with `--all` readings (heights first), then `measure/edge_look.py` at every place that is left. Nothing is moved before this picture shows it: about two of three single boxes are false |
| a curb or gutter looks too high, too low or too flat | `measure/curb_section.py OUT.json RING AT…` at its open joints, once per drive (`--drive n24`), then `measure/curb_profile.py OUT….json --rings RING` and `build/mesh.py` |
| the rear edge of a curb does not meet the photo | the height of the curb first (row above); then `measure/curb_back.py OUT.json`, once per drive (`--drive n24`) and once more with `--walk` for the joint with a walk; look at the places with `measure/edge_look.py`; enter the shift in `road_edges.json`: width, curb-top width and `crest` grow by the same amount, so that the foot stays; then `measure/curb_profile.py`, `measure/curb_joints.py` and `build/mesh.py` |
| a joint with `kept` in `pavement_joints.json` changed by hand | `measure/joints.py --kept NAME` carries it into the fitted file, then build |
| a marking added, moved or removed | `measure/paint_wear.py photos` and `pack`: its mask belongs to its place |
| `pavement_tone.jpg` or `.json`, `pavement_light_areas.json` | `measure/paint_wear.py pack`: thin paint is measured against the pavement of its place |
| cracks seen in the photos | `measure/pavement_maps.py` (an hour), `measure/pavement_cracks.py`, `measure/pavement_seams.py` (edges without sealer), `measure/pavement_sealer.py`, then build |
| the height of a road changed | `measure/crack_shift.py` (`read` for every area with all cameras, with `--cameras 0 1 2` and with `--cameras 3 5`, each into a `--folder` of its own; `fit --halves` keeps only what front and rear cameras agree on; then `read --as-drawn` to check), `measure/joint_place.py`, and the markings with `measure/paint_solve.py`, then build |
| joints seen in the photos | `measure/joints.py`, then `measure/joint_place.py` where single July photos show an error, then build; for the highway also `measure/groove_dirt.py` |
| outlines or heights of paving | `measure/pavement_tone.py ground` and `picture` on the new `work/site.npz`, then build |
| `riprap.json` or the ground at the south drain | `measure/riprap_top.py`, then build |
| a front, banner or shop window that carries a print (`placements/prints.json`), or its place | `measure/prints.py --sheet NAME`, then build: the picture is unrolled at the place of the object |
| the woodland beyond the fence does not meet the skyline of the photos | on a scene of the present layout `measure/tree_cover_pass.py` (leaf points; pictures without plants), then `measure/tree_cover.py cells`, `fit --steps … --write` and `check --against` an older layout; its head names the order of the steps. Then build |
| the height grid | see section 4.1 of `AGENTS.md` for the order of the fits |

`verify.py` runs all checks and reports everything. Findings that are accepted stand in `layout/known_findings.json` with their reason.
