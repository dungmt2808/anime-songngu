---
name: subsync
description: Align Japanese broadcast subtitles (SRT/ASS) to CM-cut anime videos and output paired files like Doraemon-0002.mp4 + Doraemon-0002.ja.srt. Use when the user wants subtitles matched/synced/khớp/căn chỉnh to videos for Doraemon, Maruko (Chibi Maruko-chan), Shin (Crayon Shin-chan) or any other series in this folder, when adding new episodes or a new series, or when a subsync report shows CHECK / "no subtitle found" episodes.
---

# subsync: khớp phụ đề Nhật với video

The tool lives in `tools/subsync/` (relative to this `anime/` folder). Read `tools/subsync/README.md` first:
it explains the method and the lessons learned. **Do not re-try VAD-only or cross-correlation alignment.**
It was tested and fails on anime: dialogue is too dense, and caption times are rounded to whole seconds.

Always use `python3.11` (the default `python3` is 3.10 and has no packages). Run commands from `tools/subsync`.

## New episodes of an existing series

1. Put the videos and subtitles into the folders that the series config points to (`configs/*.json`).
2. `python3.11 -m subsync configs/<series>.json asr` is slow, about 1 min per 23-min episode. Use `run_in_background`, tell the user the ETA, and tell them the CPU will show 100% at nice 15. Already-transcribed episodes are skipped.
3. `python3.11 -m subsync configs/<series>.json align` is fast.
4. Read `<work_dir>/report.md` and report back to the user, in Vietnamese:
   - how many episodes are `ok`;
   - which are `CHECK` (lines lost, or a long part no anchor confirms);
   - which are `no subtitle found` (the library lacks them; the user must download them).

5. `python3.11 -m subsync configs/<series>.json refine [--only ids]` listens again to the start of each story and to unconfirmed parts, then re-aligns (1-2 min per episode). Run it before translating: the sparse pass misses 3-5 s cuts even in `ok` episodes. Never run it beside another Whisper job (both starve).

## New series (Maruko, Shin, ...)

1. Look at the real file names in the video folder and the subtitle folder first.
2. Copy `configs/TEMPLATE-maruko.json` or `configs/TEMPLATE-shin.json`. Set:
   - `video_id_regex`: its first group is the episode id;
   - `sub_include_regex` and `sub_extensions` (add `.ass` when the library is ASS);
   - `output_name`.
3. Check the config before any long run:
   `python3.11 -c "import sys; sys.path.insert(0,'.'); from subsync import config as C; c=C.load('configs/X.json'); print(len(C.videos(c)), len(C.subtitle_files(c)))"`
   Both counts must be > 0. Watch for `[ ]` in folder names: globs are escaped for the folder, not for `video_glob`.
4. Run `asr --only <2-3 ids>`, then `align --only ...`. Check the report before running the whole series.
5. Then run everything as above.

## Never assume episode numbers match

Video numbering and subtitle numbering diverge. Doraemon video `Broadcast 0084` is subtitle `Doraemon_(2007.03.16)`, not shincaps 084.
The tool picks the subtitle by dialogue content. Only use `overrides` in the config when the user knows the right file.

## After changing the code

Run `python3.11 -m unittest discover -s tests -v` (about 15 s, includes a real-data regression test) before re-running `align` on a whole series.

## Later steps (not part of this skill yet)

- Vietnamese translation `*.vi.srt`: see the `translate-vi` skill (`tools/translate`).
- Vocabulary and grammar extraction.
