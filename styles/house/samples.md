# House style samples — per-sample measurements

Source: owner's folder "Pasta para edição" (3 screen recordings, 2026-12-11). The recordings
include the web player UI (search bar, progress bar), so frames were cropped to the video
area before measuring. Resolution below is the recording, not the original (originals are 9:16).

Method: `ffmpeg` scene score on cropped frames (thresholds 0.2/0.3, manual check on contact
sheets), `ebur128` loudness, librosa tempo/onsets/HPSS, spectrogram inspection, per-frame
luma/saturation/warmth stats at 1 fps, `lib/looks.py` looks applied to a test set to compare
their effect on black level, saturation, warmth and shadow tint.
Transcription was not run (model host blocked in the analysis environment); text below is read
from the burned-in captions.

## Sample 1 — talking head + kinetic type (Gravação de Tela 220457)
- 31.7 s, 30 fps, vertical. Man on camera in a home studio, warm lamps, white tee.
- Cuts (hard/angle changes): 0.9, 3.9, 7.1, 13.6 (punch-in close-up), 16.1, 23.0, 25.4 s →
  mean shot ≈ 3.9 s. Caption/word changes every 0.3–1 s.
- Captions: small white sans subtitle word-by-word at chest height; keywords in mint green
  extra-bold ("O PIOR VIDEOMAKER", "QUALQUER", "sem roteiro", "Edição", "Mensagem", "Ritmo")
  with italic serif connectors; giant stacked "AGORA" behind the subject.
- Color: luma 0.40, sat 0.21, warmth +0.087, black p2 0.057, white p98 0.864 → `warm_film`.
- Audio: −20.4 LUFS, LRA 2.7 LU, tempo ~123 BPM bed under voice, 5/7 cuts on speech onsets,
  2/7 on beats.

## Sample 2 — motion design explainer (Gravação de Tela 220617)
- 21.2 s, vertical. Light gray set (#E3E5E5) with window-shadow gobo, deep green blocks
  (#0E5D43), red headings (#B60024). 3D brain, eye, TV, hand, chess queen, diamond, horse.
- Scene changes ≈ every 1.3–2.5 s (mean ≈ 2.4 s), continuous motion in between: blur-in/out,
  block slides, mirrored text reflection ("PALAVRA"), neon script word ("Mágica").
- Type: Poppins-like bold + condensed red display; ends on black card "@oluiz.editor".
- Audio: −20.5 LUFS, LRA 2.7 LU, voice-over + music bed (~123 BPM) + whoosh/ping SFX;
  7/8 scene changes on speech/SFX onsets.

## Sample 3 — full-screen type cards (Gravação de Tela 220907)
- 42.4 s, vertical, filmed TV in a room (deliberately lo-fi framing) with app icons
  (Ae ✗, CapCut ✗, Claude ✓) overlaid at the bottom.
- Cards: red/dark-red glowing condensed caps type, white cards with dark text and red
  accents, radial light-speed bursts, 3D cube/particles, mock chat window. Card changes
  ≈ every 2–3 s, text builds line by line inside a card.
- Color: luma 0.33, sat 0.53, warmth +0.22 (red-dominant palette #DA0000/#910024).
- Audio: −15.2 LUFS, wide dynamics (34 dB p95−p10, gaps between phrases), voice + SFX
  hits, almost no music bed.
