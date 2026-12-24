---
name: translate-vi
description: Translate aligned Japanese anime subtitles (.ja.srt) into Vietnamese .vi.srt in-session, choosing Vietnamese pronouns (tớ/cậu, mẹ/con, tao/mày…) from who speaks to whom by looking at video frames. Use when the user asks to dịch / translate / làm phụ đề tiếng Việt / song ngữ for Doraemon, Maruko, Shin or another series in this folder, or to continue translating more episodes.
---

# translate-vi: dịch phụ đề sang tiếng Việt

Read `tools/translate/README.md` first. Then read the series glossary, for example `tools/translate/glossary/doraemon.md`; for a new series, write a new glossary first.
Always use `python3.11`, and run commands from `tools/translate`.
The user asked to translate **in this session** (no API key, no paid API). Do not switch to an API script unless the user asks.

## Per episode

1. Run `python3.11 prep.py ../../<Series>-SongNgu/<Name>.ja.srt`. It takes about 40 s for 1 episode.
   - `prep.py` takes several files in one command. For a batch of 10 or more episodes use the flow in `tools/translate/batch/README.md` instead: translate per subtitle file, carry over, check, then review sheets (`review_sheets.py` cuts its own frames, no `prep.py` needed).
2. Read `.translate-work/<Name>/lines.tsv`.
3. Look at the `sheet-XX.jpg` files. Each one shows 40 frames labelled `#idx`, one frame per line.
   - Always look where the scene changes, or where speaker and listener are unclear.
   - Pronouns come from the speaker→listener pair (see the glossary table). The tag （のび太） at the start of a line names the speaker; the frame shows the listener.
4. Write `.translate-work/<Name>/vi.tsv`: one line per idx, `idx<TAB>text`.
   - Keep " / " where a cue has two rows or two speakers.
   - Keep the `(Speaker)` tags, ♬, 《 》 and trailing →.
   - Never split one idx into two lines. Never merge two idx into one line.
5. Run `python3.11 apply.py ../../<Series>-SongNgu/<Name>.ja.srt`.
   - If it reports "numbering probably slipped near line N", compare `lines.tsv` and `vi.tsv` around N. Fix the split or merged line, then renumber everything after it.
   - A few isolated "speaker tag on one side only" warnings are fine. Usually the Japanese line uses a tag like ⚟（…）.
   Then run `python3.11 review_sheets.py <Name>` and open EVERY `review-NN.jpg` (frame + Vietnamese text, only the lines that name a person). Fix `vi.tsv`, run `apply.py` again, and log the sheets opened in `.translate-work/PROGRESS-frames.md`. Never log an episode as checked unless all its sheets were opened.
   - What this step usually catches: Shizuka saying tớ (→ mình), Dekisugi saying mình (→ tớ), a boy alone thinking aloud (→ mình), a child talking to an adult or to a small kid with tớ/cậu, a speaker guessed wrong.
   When a `.ja.srt` was re-timed later (`subsync refine` / `align`), run `python3.11 remap.py <ja.srt>` first: it renumbers `vi.tsv` and lists new lines to translate. Then `apply.py`. `prep.py` cuts frames again for lines that moved.
6. After the batch, rebuild the player data from `tools/player`:
   ```
   python3.11 find_broken.py ../../<Series>-SongNgu --series <Series>
   python3.11 build_data.py ../../<Series>-SongNgu --series <Series> --report <subsync report.json> --only-vi
   ```
   `find_broken.py` first: the torrent videos have one part each that cannot be decoded, the player jumps over it.
   Also write name + one-line description of each new episode in `titles/<Series>.tsv` (read the title card and the dialogue, check details against the lines).
   Then run `python3.11 collect_upload.py ../../<Series>-SongNgu ../../Upload-Drive --series <Series>`: it puts everything the user has to upload (videos too) into `Upload-Drive/`. Add `--new` only when the user has uploaded the previous batch: it empties the folder first. Tell them to upload the whole folder, choosing **Replace**.
7. Spot-check: print 2 random JA/VI pairs per episode and confirm they match.

## Style

- Short, natural Vietnamese that can be read in time. Do not translate every particle.
- Use the glossary terms: ひみつ道具 = bảo bối, ドラ焼き = bánh rán.
- Interjections: えっ = Hả?, うん = Ừ, あーあ = Haizz.
- Sound-effect lines: `（ドアの閉まる音）` = `(Tiếng đóng cửa)`.

## Tests

`python3.11 -m unittest discover -s tests -v` (6 tests, under 1 s).
