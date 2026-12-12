# House style — the reference every production must match

> **Status: measured** from 3 reference samples sent by the owner (2026-12-11 screen
> recordings of vertical Reels). Per-sample numbers and method: `styles/house/samples.md`.
>
> Agents: read this file at proposal, edit and compose stages and treat its numbers as
> the quality bar. Deviations need the user's OK.

## The house in one paragraph

Short vertical videos (20–45 s, 9:16) for Instagram Reels / TikTok, in Brazilian
Portuguese, with a voice that talks straight to the viewer and **text that is a design
element, not just a subtitle**. Every second something on screen changes: a new word, a
punch-in, an object, a color block. Kinetic typography with one strong accent color,
keywords huge, connective words tiny. Cuts follow the speech, not the music. Audio is
voice first, with a quiet music bed and short SFX (whooshes, hits, pops) marking each
visual change. Ends on a handle/CTA card.

There are three formats in the samples. Pick one per video and say which in the proposal:

| Format | Sample | When to use |
|---|---|---|
| **A. Talking head + kinetic type** | #1 | Owner/client on camera, real footage |
| **B. Motion design explainer** | #2 | No footage; voice-over + 3D objects + type on a set |
| **C. Full-screen type cards** | #3 | Punchy, humorous, meme-like; text carries the story |

## Rhythm
- **Visual change interval: ≤ 1.0 s.** Something must move/appear at least every second
  (word reveal, punch-in, object, block slide). Dead frames > 1.5 s are a defect.
- Average shot length (hard camera/scene changes): **A ≈ 3.9 s** (range 0.9–6.9),
  **B ≈ 2.4 s**, **C ≈ 3.0 s**. Inside long shots use punch-ins (scale 110–130 %) and
  angle changes (wide ↔ medium ↔ close) every 3–6 s.
- **Cuts land on speech/SFX onsets, not on the music beat.** Measured: 64 % of cuts are
  within 80 ms of a speech/SFX onset, only 28 % on a beat. Use `beat_detect` only for
  montage sections without voice; otherwise cut on word starts / phrase ends.
- Jump cuts: remove all breaths and pauses > 0.25 s in talking-head speech.
- **Hook (first 3 s):** a bold statement on screen in the first second with the voice
  (e.g. "Eu sou O PIOR VIDEOMAKER…", "ATENÇÃO", "TU JURA QUE FOI NO AFTER"). No logo
  intro, no slow fade-in. Format A starts mid-sentence, Format B/C start with a big red
  or green headline + object pop.
- Transitions used: hard cut (default), zoom punch-in/out, blur-in/blur-out of text and
  objects, slide/push of color blocks, light-speed/radial burst (C). **No dissolves,
  no stock "spin" transitions.**

## Captions / typography
Two-tier system (all formats):
1. **Running subtitle** — small, white, regular/medium geometric sans (Poppins / Montserrat
   family), no box, soft shadow. Word-by-word reveal that accumulates into the phrase.
   Size ≈ **2.5–3 % of frame height**. Position: lower-middle, ≈ 55–65 % from the top
   (chest height in Format A, never over the face, clear of the UI safe zones).
2. **Power words** — 1–3 keywords per phrase in **heavy/extra-bold sans, all caps or
   Title**, size **6–10 % of frame height** (hero words up to 20 %, edge to edge).
   Placed in the upper third near the head (A) or centered (B/C). Connective words
   ("com", "e com cortes", "jeito", "é uma") in **small italic serif** stacked
   above/below the keyword. Mixing bold sans + italic serif is the signature.
- Hero-word trick (A): giant word repeated 3–4× stacked with fading opacity **behind the
  subject** (subject cut-out / rotoscope mask) — use once or twice per video.
- Animation: scale-pop (0.8→1.0, 6–8 frames, ease-out back), blur-in, letter reveal,
  slight vertical slide. Exit: blur-out or cut. Text must change with the speech,
  never sit static for > 2 s.
- Accent colors (pick one per video, plus white/neutral):
  - Mint green **#48FF91 / #6DFF91** with darker green drop shadow (Format A on footage)
  - Deep green **#0E5D43** blocks + red **#B60024** headings on light gray **#E3E5E5**
    (Format B)
  - Red **#DA0000 → #910024** with glow, on dark red/black or white cards (Format C)
- Condensed bold display (Anton / Bebas Neue style) for red headlines in B/C.

## Color
- **Closest look: `warm_film` at 60–70 % intensity** (Format A footage). The footage has
  slightly lifted blacks (2nd pct luma 0.06), protected highlights (98th pct 0.86),
  moderate saturation (0.21), warm overall balance (R−B +0.09) and warm, not teal,
  shadows — that matches `warm_film` (lifted blacks, warm mids, softer saturation).
  Do **not** use `teal_orange` (it pushes shadows to blue; samples have none) or
  `bleach_bypass`/`mono_contrast`.
- Lighting/skin: warm practical lamps in background, neutral-cool key on face; skin
  natural, never orange. Background darker than subject (≈ 1 stop).
- Motion graphics (B/C) have no LUT: use the brand palette above; B uses a soft window
  shadow (gobo) over the light gray set and shallow depth of field on 3D objects;
  C uses glow/bloom on red type.
- Texture: no visible grain on footage; light halftone/dot texture allowed on color
  blocks (B). Vignette: subtle or none.

## Audio
- Voice always on top, clear, close, dry (no room). Run `speech_denoise` on raw voice.
- Music: modern electronic/lo-fi bed, ~120–125 BPM in A/B; **ducked 18–24 dB under
  voice** (bed audible only in gaps). Format C can drop music almost entirely and live on
  voice + SFX.
- Integrated loudness: samples measured −20.5, −20.5 and −15.2 LUFS (screen-recorded,
  so platform-attenuated). **Master to −14 LUFS integrated, true peak −1 dBTP**
  (`finishing_pass`), LRA 3–6 LU.
- SFX: whoosh on every text/object entrance, pop/click on word reveals, impact/hit on
  hero words, riser before the reveal; kept 6–10 dB under the voice.

## Format
- Aspect ratio: **9:16 vertical, 1080×1920**, 30 fps (samples are 30 fps).
- Duration: **20–45 s** (samples 21, 30, 42 s). Default target 30 s.
- Keep text inside the Reels/TikTok safe area: top 12 % and bottom 20 % free of key text.
- End: handle/CTA card (e.g. "@handle" on black, 1–1.5 s) or loop back to the hook line.

## Do / Don't
- **Do** make text the main design element; one accent color; keywords huge, connectors
  small italic serif.
- **Do** change something on screen every second; punch-in instead of long static shots.
- **Do** cut on speech; remove every pause; start on the hook in frame 1.
- **Do** use 3D objects/props as visual metaphors (brain = memory, eye = attention,
  chess queen = strategy, diamond = decoration) in Format B.
- **Don't** use generic yellow/white karaoke captions with thick black stroke.
- **Don't** use dissolves, slow fades, logo intros or more than 2 accent colors.
- **Don't** over-grade: no teal shadows, no crushed blacks, no orange skin.
- **Don't** leave music competing with the voice.
