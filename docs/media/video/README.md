# Portfolio media: narrated project videos, GIFs, thumbnails and covers

Eight narrated walkthroughs (one per SDL project), plus the images used to publish them. Everything is built from what is in this repository: the Power BI report captures in `projects/*/powerbi/screenshots/`, the committed result cards in `projects/*/assets/readme/result-card.png`, and the figures in each project's generated `reports/executive/executive_summary.md`. All data is synthetic; simulation results are not forecasts and the videos claim no realized business impact.

## What is here

| Folder | Content |
|---|---|
| `mp4/` (release asset) | One video per project, 1920x1080, 30 fps, H.264 + AAC, `+faststart`, 77 to 91 seconds, English subtitles burned in. |
| `timing/` | Word level timestamps of each narration (JSON), the source of all sync. |
| `subtitles/` | `NN-sdl-name.en.srt` and `.en.vtt`, the same cues as the burned-in subtitles. |
| `narration/` | `NN-sdl-name.md`: the narration script, the scene plan and the sources of every figure. |
| `audio/` (release asset) | The narration audio (MP3). Generated once with the ElevenLabs voice "Stephany's clone" (model `eleven_v4`, one take per project). |
| `thumbnails/` | 1920x1080 thumbnails per project, for LinkedIn and Peerlist. |
| `covers/` | One cover for the whole Synthetic Decision Lab, for Dev.to (1000x420) and Medium (1400x788): a collage of the eight result cards. |
| `gifs/` | One animated preview per project (800x450): the report pages, then the result card. |
| `src/` | The scripts: `storyboards.py` (narration text and scene plan, the single source of truth) and `build_media.py` (renderer). |

## How each video is built

1. Opening: the business question. 2. Method: step cards (three to four) from synthetic data to a decision, each with a pictogram, a title and an explicit description taken from the narration, appearing when the narrator names the step. 3. The report pages, captured from Power BI, with slow zooms to the relevant region. 4. The one page result card: when the narrator says a figure, a bronze rectangle outlines that figure on the card (the bar and its label, or the figure tile) and the picture moves in toward it, then eases back out. 5. The three figures that matter for the operation. 6. Closing with the project name, "project N of the Synthetic Decision Lab" and the Stephany Alves | Signal & Structure branding.

Sync: every narration was transcribed once with ElevenLabs Scribe (`eleven_scribe_v1`, no credits charged) and the per-word start and end times are stored in `timing/NN-sdl-name.words.json`. The renderer matches each word of the narration text to those times (all words matched in all eight projects), so subtitle cues, scene changes, dashboard page changes and callouts all start from the time of the spoken word, not from an estimate. On screen, each figure the narrator says gets a callout above the subtitles at that word (value, meaning, and a "Synthetic data" or "Simulation on synthetic data" tag), the figure is underlined in the subtitle, and on the result card and the figure tiles the data itself is outlined (positions of the figures on the card are found from the card HTML by `build_media.py regions` and stored in `timing/card_regions.json`). The callout times of each video are listed in `narration/NN-sdl-name.md`. The closing sentence ("project N of the Synthetic Decision Lab") was generated separately with the same voice and spliced onto each narration at the pause before it; the join was checked by transcription timing, not by listening. Checked by extracting frames at spoken figures of project 01; the other seven were not checked frame by frame.

Brand: Stephany Alves Design System 2.0 tokens (forest `#06402B`, sage `#8FAF9E`, ivory `#F6F3E8`, bronze `#C97A3A`), Newsreader and IBM Plex fonts from `templates/readme-result-card/fonts`, and the official SA monogram.

## Where the MP4 and MP3 files are

The videos (`mp4/`) and the narration audio (`audio/`) are not committed, to keep the repository small. They are assets of the GitHub release `media-v1` (16 files, about 79 MB). To use them locally:

```powershell
gh release download media-v1 --pattern "*.mp4" --dir docs/media/video/mp4
gh release download media-v1 --pattern "*.mp3" --dir docs/media/video/audio
```

Both folders are in `.gitignore`. Rebuilding a video needs its MP3 in `audio/`. Everything else (subtitles, GIFs, thumbnails, covers, word timings, narration scripts) is committed.

## Rebuild

Needs the system Python with Playwright (Chromium) and Pillow, and an ffmpeg (on PATH, or `imageio_ffmpeg`). No ElevenLabs account is needed, but the narration audio is not in the repository: the MP3 and MP4 files are release assets (see below).

```powershell
python docs/media/video/src/build_media.py video 01     # one project (01 to 08); omit the number for all
python docs/media/video/src/build_media.py gif 01
python docs/media/video/src/build_media.py thumb 01
python docs/media/video/src/build_media.py covers
python docs/media/video/src/build_media.py scripts       # regenerates narration/*.md
```

To change a narration, edit the text in `src/storyboards.py` and generate new audio for that project with the same voice (the old MP3 no longer matches the cues). Figures are checked against the executive summaries by `tests/integration/test_media_storyboards.py`.

## Limits

- The narration is a clone of the owner's voice (ElevenLabs). Only duration, word timing and the text were checked by the pipeline; no human listened to the full audio before it was committed, so a listen-through is still open.
- Dashboard captures for projects 7 and 8 are lower resolution (800x462 and 995x552 after cropping), so they look soft when zoomed.
- Screenshots are of the report as built; the published Power BI link of each project is in its README.
