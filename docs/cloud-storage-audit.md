# Where everything lies: storage audit

Read-only audit of December 27, 2026. Nothing was moved, changed or deleted for it. Sizes were measured that day, except those of Google Drive.

## In one minute

- **GitHub is the only truth** for code, tables, finished models, specifications and the state of jobs. If a place below disagrees with it, GitHub is right.
- **Claude's project files** (`/mnt/project-files/`) hold what is too large or too raw for GitHub: map and laser scan sources, work data, pictures, old versions.
- **Google Drive** is a vault for Peter's own sources and for old versions. No tool reads it, and nobody searches it while coding.
- Peter plays from Git (`C:\BNA\game`), not from Drive.

## GitHub: `MechatronicsBeginner/bna-airport-simulator`

| Part | Size | Remark |
| --- | --- | --- |
| Files of `main` | 733 MB | 723 MB of it is `assets/` |
| Whole history | 1.26 GB packed | Every rebuilt binary stays in it for good |

The largest single files: `assets/buildings/terminal.glb` 44 MB, `assets/ground/photo_mid.jpg` 34 MB, two skies of 34 MB each,
`assets/buildings/buildings.glb` 29 MB, `assets/ground/photo_near.jpg` 25 MB. GitHub refuses files above 100 MB; none comes near.

**Weak point.** The history grows by the full size of each binary whenever a tool writes it anew: one round of the ground and building tools adds up to about 150 MB.
So: no rebuilt `.glb`, `.res` or large texture in `WIP` commits, and new buildings as separate `.glb` files instead of baking everything again.

## Claude's project files: `/mnt/project-files/`

Not on GitHub, not on the laptop. Shared by all of Claude's threads.

| Folder | Size | What it holds | Can it be made again? |
| --- | --- | --- | --- |
| `builds/` | 4.4 GB, 212 files | Versions 1 to 4.2 and the laptop check | Yes, from Git. Peter's archive in Drive has them too |
| `plan/` | 273 MB | `map-data/`: map, laser scans of 2022, wide ground data. `test-scripts/` | **Only by downloading and preparing it again.** The tools for ground, map and terminal need it |
| `uploads/` | 123 MB | Pictures and files that Peter sent | **No** |
| `work/` | 120 MB | Work data for the ground (`version-3/`), stands, satellite | Partly, with hours of work |
| `reference/` | 19 MB | Peter's pictures of the satellite and its bus stop | **No**, but they are also in the chat |
| `look/`, `feasibility/` | 17 MB | Pictures that show how versions looked | Yes |

**Weak point.** `plan/map-data`, `work/` and `uploads/` have no second copy that this audit could confirm. If they were lost, the game would still run and could be
changed, but ground, terminal and vehicle layouts could not be made again. A copy of these 516 MB in Drive under `01_Sources/` would close that hole. That is Peter's
decision; nothing was copied.

## Google Drive: `Airport Simulator/`

As Peter reorganized it on December 25, 2026, from the project instructions. This audit did not open Drive.

| Folder | What it holds |
| --- | --- |
| `01_Sources/` | Sources |
| `02_Reference/` | Reference pictures and documents |
| `03_CAD_737/` | Peter's SolidWorks work on the 737 and `737_import_spec.md` |
| `04_Milestone_Builds/` | Versions 1 to 4.2 and the laptop check |

A version goes there only when Peter asks for a milestone archive, and then into `04_Milestone_Builds/`, never into the root.

## Peter's laptop

| Place | What it holds |
| --- | --- |
| `C:\BNA\game` | The copy of the repository that they play and that Gemini works in. `bna-play` in PowerShell fetches and starts it |
| `C:\BNA\godot` | Godot 4.8-stable |
| `C:\BNA\game\build\` | Results of long tests. Git ignores it |

## Places that keep nothing

Claude's cloud computer and its `/tmp` disappear. What is not pushed or in the project files is gone.
