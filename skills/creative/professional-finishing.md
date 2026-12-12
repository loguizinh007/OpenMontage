# Professional Finishing — the last 10% that makes a video look paid-for

> Read this at the **edit** and **compose** stages of every pipeline, and before
> delivering any final render. It ties together three tools added for this:
> `beat_detect`, `speech_denoise`, `finishing_pass` (plus the procedural looks in
> `lib/looks.py`). If a house style exists (`styles/house/HOUSE_STYLE.md`) its
> numbers override the defaults below.

## Why videos look "amateur" (and the fix for each)

| Symptom | Cause | Fix |
|---|---|---|
| Cuts feel random against the music | cutting on seconds, not beats | `beat_detect` → snap every cut to `cut_points` |
| Voice sounds like a phone call in a kitchen | room noise, no cleanup | `speech_denoise` (DeepFilterNet) → then `audio_enhance` `voice_clarity` |
| Video is quieter/louder than everything else in the feed | no loudness mastering | `finishing_pass` `platform` (two-pass -14 LUFS / -1 dBTP) |
| Footage looks "digital", flat, or mismatched between clips | no grade, no texture | `finishing_pass` `look` at 0.6-0.85 + `finish: subtle` or `cinematic` |
| Smearing/banding after upload | wrong encode | `finishing_pass` always outputs H.264 High, CRF 18, BT.709, faststart |

## Order of operations (do not reorder)

```
1. speech_denoise      (raw dialogue/VO, before any mixing)
2. audio_enhance       (voice_clarity / clean_speech EQ + compression)
3. beat_detect         (on the chosen music bed) -> cut plan
4. edit / compose      (cuts on cut_points, J/L cuts on dialogue, captions)
5. audio_mixer         (ducking music under speech, -18 to -22 dB music bed)
6. finishing_pass      (look -> texture -> loudness master -> delivery encode)
```

Denoise **before** compression: a compressor raises the noise floor you were trying to remove.
Grade **after** compositing so every clip gets the same look (matching beats perfection per clip).
Loudness is mastered **once**, on the final mix — never normalize stems to -14 individually.

## Rhythm and cutting (beat_detect)

- `rhythm: "beat"` for fast hype edits (90-130 BPM → 0.45-0.65 s shots), `half_bar` for
  standard reels, `bar` for storytelling/brand, `two_bars` for cinematic/emotional.
- Always set `min_shot_seconds` (0.4 reels, 0.8 brand, 1.5 cinematic). Faces need ≥ 0.8 s to read.
- Use `downbeats` for the big moments: title reveals, drops, product hero shots.
- Use `onsets` (not beats) for accents: flash frames, zoom punches, whoosh/impact SFX.
- Vary the rhythm: hold 2 bars after 4 fast cuts. Constant cutting on every beat is fatiguing.
- If BPM comes back halved/doubled (e.g. 64 vs 128), re-run with `bpm_hint`.
- Cut **a frame or two before** the beat for perceived sync on phones (players add audio latency).

## Dialogue (speech_denoise)

- `engine: auto` uses DeepFilterNet if `pip install deepfilternet` was done, else FFmpeg `afftdn`.
- `mix: 0.9` is the safe default; use 1.0 only for very noisy street audio, 0.8 if the voice gets thin.
- Listen to the result on headphones. Warbling = too aggressive → lower `mix`.

## Look and texture (finishing_pass)

| Content | look | look_intensity | finish |
|---|---|---|---|
| Ads / product / corporate | `clean_commercial` | 0.6-0.8 | `crisp_social` |
| Vlog / lifestyle / doc | `warm_film` | 0.6-0.8 | `subtle` |
| Trailer / travel / action | `teal_orange` | 0.7-0.9 | `cinematic` |
| Drama / storytelling | `moody_cinematic` | 0.7-0.9 | `cinematic` |
| Sport / urban / gritty | `bleach_bypass` | 0.5-0.7 | `film` |
| Wedding / romance / sunset | `golden_hour` | 0.6-0.8 | `subtle` |
| Editorial / emotional beat | `mono_contrast` | 1.0 | `film` |

Rules:
- Never above 0.9 intensity on footage with faces — check skin first.
- AI-generated footage benefits most from `grain` 0.15-0.3: it hides the plastic look and banding.
- Use one look per video. Different looks per scene reads as a mistake, not a choice.
- The same `.cube` files work in DaVinci Resolve / Premiere / CapCut (`python scripts/generate_luts.py`).

## Loudness targets (finishing_pass `platform`)

| platform | Integrated | True peak |
|---|---|---|
| youtube / instagram / reels / tiktok / shorts | -14 LUFS | -1 dBTP |
| podcast | -16 LUFS | -1 dBTP |
| cinema_web (trailers with big dynamics) | -18 LUFS | -1 dBTP |
| broadcast (EBU R128) | -23 LUFS | -2 dBTP |

The tool reports `loudness_after`; anything more than 1 LU off target is a reviewer finding.

## Captions (pro standard)

- Word-by-word or 2-4 word groups, highlighted active word (`remotion_caption_burn` karaoke).
- Keep captions inside the platform safe zone: bottom 20% is covered by UI on Reels/TikTok —
  place at ~65-75% height for vertical video.
- Max 2 lines, high contrast (white + dark stroke/shadow), one accent color from the look.

## Final review checklist

- [ ] Every cut lands on a beat/onset or on a dialogue pause (no mid-word cuts)
- [ ] First 1-2 seconds have motion + a hook (text, sound, or cut)
- [ ] Dialogue intelligible on phone speakers with music on
- [ ] `loudness_after` within ±1 LU of target, true peak ≤ target
- [ ] Skin tones natural on every face shot after the look
- [ ] No black frames, no frozen last frame, audio ends with a fade (≥ 0.3 s)
- [ ] Matches `styles/house/HOUSE_STYLE.md` if present
