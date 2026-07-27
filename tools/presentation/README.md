# AEECT 2026 Presentation Pipeline

Regenerates the conference deck (`docs/presentation/AEECT_2026_presentation.pptx`) and the
Blender mission animation from the actual trained MaskablePPO policy.

## Outputs

- `docs/presentation/AEECT_2026_presentation.pptx` — 14-slide deck (15-min talk, speaker notes included)
- `docs/presentation/media/mission_simulation.mp4` — rendered mission (real episode, seed 22: 5/8 cleared, ΔV 11,063 / 12,000 m/s)
- `docs/presentation/media/still_*.png` — key stills used on the slides
- `docs/presentation/media/mission_scene.blend` — full Blender scene (open in Blender to tweak)
- `docs/presentation/episode_seed22.json` — the episode log driving the animation

## Steps

1. **Export an episode** from the trained policy (scans seeds, keeps the best):

   ```powershell
   .venv\Scripts\python.exe tools\presentation\export_episode.py docs\presentation\episode_seed22.json
   ```

2. **Render with Blender** (5.1+, headless). 3D assets are the Meshy-generated GLBs in
   `meshy_output/` (chaser + debris). Mode `stills` = 5 PNGs only, `anim` = 1000 PNG frames,
   `both` = both. ~2 s/frame at 1080p EEVEE:

   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b --factory-startup `
     -P tools\presentation\blender_mission.py -- `
     <abs path>\docs\presentation\episode_seed22.json `
     <abs path>\meshy_output\...chaser...\preview.glb `
     <abs path>\meshy_output\...debris...\preview.glb `
     <abs path>\docs\presentation\media both
   ```

   Use **absolute paths** — Blender resolves relative render paths against the .blend, not the CWD.

3. **Assemble the MP4** (Blender 5.x dropped direct FFmpeg output):

   ```powershell
   $ff = .venv\Scripts\python.exe -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
   & $ff -y -framerate 24 -i docs\presentation\media\frames\frame_%04d.png `
     -c:v libx264 -pix_fmt yuv420p -crf 20 docs\presentation\media\mission_simulation.mp4
   ```

4. **Build the deck** (embeds the video + stills if present):

   ```powershell
   .venv\Scripts\python.exe tools\presentation\build_pptx.py `
     docs\presentation\media docs\presentation\AEECT_2026_presentation.pptx
   ```

## Conference cut (12 slides, 11:50 talk)

`build_pptx.py` produces the full 14-slide deck. The deck actually presented at AEECT
2026 is a 12-slide cut that fits the 15-minute slot (11:50 speaking + ~3 min Q&A). It is
**not** rebuilt from `build_pptx.py` — the shipped
`AEECT_2026_presentation.pptx` was hand-edited in PowerPoint after generation (recoloured
to the light theme, em-dashes flattened to hyphens), so regenerating would revert that
work. The cut is produced by transforming the shipped file instead:

| script | what it does |
|---|---|
| `notes.py` | Single source of truth for the speaker notes: text, per-slide time budget, slide titles. Run it directly to print the word-count-vs-budget table. Edit notes **here**, never in PowerPoint. |
| `make_v2.py` | `<original.pptx> <out.pptx>` — merges slides 3+4, deletes the evaluation slide, adds the condensed methodology caption, fixes the contact handle, drops the stray "Transitions" artifact and the incorrect Zenodo DOI, retitles the conclusion slide, and writes the notes from `notes.py`. Deterministic: same input always yields the same output. |
| `make_script.py` | `<deck.pptx> <out.md>` — emits the backstage rehearsal script with per-slide word counts and cumulative running time. Asserts the deck's stored notes still match `notes.py`. |
| `validate.py` | `<deck.pptx> --original <original.pptx>` — the deck validator (see below). |

Rebuild the whole cut:

```powershell
.venv\Scripts\python.exe tools\presentation\make_v2.py `
  "docs\presentation\AEECT_2026_presentation.pptx" `
  "docs\presentation\(C) AEECT_2026_presentation_v2.pptx"
.venv\Scripts\python.exe tools\presentation\make_script.py `
  "docs\presentation\(C) AEECT_2026_presentation_v2.pptx" `
  "docs\presentation\(C) AEECT_2026_speaker_script.md"
```

### validate.py — the Windows deck validator

**`validate.py` replaces the Linux `pptx` skill validator**
(`/mnt/skills/public/pptx/scripts/office/validate.py`), which does not exist on this
machine — there is no `/mnt/skills`, and LibreOffice/`soffice` is not installed either.
This is the canonical check for the deck; do not delete it.

```powershell
.venv\Scripts\python.exe tools\presentation\validate.py `
  "docs\presentation\(C) AEECT_2026_presentation_v2.pptx" `
  --original "docs\presentation\AEECT_2026_presentation.pptx"
```

It checks slide count, `<p:sldIdLst>` coherence and orphan slide parts, that every media
part (including the 31 MB embedded `media1.mp4`) is byte-identical by CRC, that no
numeric token was lost except the ones in its `INTENDED_NUMBER_REMOVALS` manifest, that
banned strings (`KaramQ5`, `Transitions`, `Zenodo`) are gone and required strings survive,
and that the speaker notes stay under the 1,660-word budget. Exit code 0 = pass.

For rendering and PDF export on Windows, drive PowerPoint over COM
(`New-Object -ComObject PowerPoint.Application`, `$d.SaveAs($pdf, 32)`,
`$s.Export($png,"PNG",1600,900)`) — not `soffice`.

## Notes

- Meshy assets were generated with the `meshy-3d-generation` text-to-3D API
  (`meshy_output/*/metadata.json` has task IDs). The **refine** (texturing) stage repeatedly
  failed service-side ("took too long to process") on 2026-07-12; the untextured previews are
  used. To retry texturing later: `POST /openapi/v2/text-to-3d` with
  `{"mode": "refine", "preview_task_id": <id from metadata.json>, "enable_pbr": true}`.
- The animation is NOT hand-keyed: orbits, hop order, ΔV and fuel figures all come from the
  episode JSON produced by the simulator.
