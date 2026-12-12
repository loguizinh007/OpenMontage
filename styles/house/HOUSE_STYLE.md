# House style — the reference every production must match

> **Status: waiting for reference samples.** The owner will provide a folder of sample
> videos that show the editing level they want. Until it is filled in, use
> `skills/creative/professional-finishing.md` defaults.
>
> Agents: when this file has measured values, read it at proposal, edit and compose
> stages and treat its numbers as the quality bar. Deviations need the user's OK.

## How this file gets filled

For each sample in the reference folder run the reference workflow
(`skills/meta/video-reference-analyst.md`): `video_analyzer`, `scene_detect`,
`frame_sampler`, `transcriber`, plus `beat_detect` on the music and a loudness read
(`ffmpeg -af ebur128`). Record the measured values below, then summarize the common
denominator across samples. Keep per-sample notes in `styles/house/samples.md`.

## Rhythm
- Average shot length: _TBD_ s (min _TBD_, max _TBD_)
- Cuts on beat: _TBD_ % · typical rhythm: _TBD_ (beat / half_bar / bar)
- Hook (first 3 s): _TBD_
- Transitions used: _TBD_ (hard cut / whip / zoom punch / dissolve ...)

## Captions
- Style: _TBD_ (word-by-word / phrase, highlight color, font, stroke, position)
- Size relative to frame height: _TBD_ %

## Color
- Look: _TBD_ (closest `lib/looks.py` look + intensity, or custom .cube)
- Contrast / saturation / skin: _TBD_
- Texture: grain _TBD_, vignette _TBD_

## Audio
- Music genre / BPM range: _TBD_
- Integrated loudness: _TBD_ LUFS · music bed under voice: _TBD_ dB
- SFX usage: _TBD_ (whooshes, risers, impacts, UI pops)

## Format
- Aspect ratio(s): _TBD_ · duration: _TBD_ · fps: _TBD_

## Do / Don't
- _TBD_
