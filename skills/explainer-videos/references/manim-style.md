# Visual style, layout, and Manim gotchas

This is Sam's style guide from his `making-explainer-videos` skill, kept verbatim apart from the Read tool line.

## Look

- Background `#0e1117` (near-black blue). White primary text, `GREY_B` secondary text.
- Give each entity one color for the whole video and never reuse it for something else (e.g. subject A `BLUE_C`, subject B `GOLD_C`, success `GREEN_C`, failure `RED_C`). Fill shapes at ~0.12 opacity with the stroke in the same color.
- Fonts: one sans for labels (Pango default or Inter), one monospace for code and identifiers (`Noto Sans Mono` if installed; check `fc-list`). Labels 24 to 36 pt, titles 48 to 72 pt. Nothing below ~20 pt; it is unreadable after compression.
- Motion: `Write`/`Create` for first appearance, `Transform`/`ReplacementTransform`/`.animate` to change state, `FadeIn(shift=...)` for supporting items, `Indicate`/`Circumscribe` to point at something while it is named. Most animations 0.6 to 1.5 s; let the narration carry the pace and hold still frames while a point lands.
- Build up, don't dump: reveal list items or diagram parts on their cue words.
- End each section on a clean, legible "summary" frame; end the video on the one image you want remembered.

## Layout rules

- Frame is 14.2 × 8 units. Keep content inside x ∈ [-6.5, 6.5], y ∈ [-3.4, 3.4]. Reserve the bottom ~0.8 units if captions might be burned in later.
- Build each visual state as one `VGroup`, lay it out with `arrange`/`arrange_in_grid`/`next_to`, then `scale_to_fit_width(13)` if it is too wide. Avoid hand-tuned absolute coordinates.
- Clear the previous state before building the next (`FadeOut` everything, or transform it). Stale objects from earlier segments are the most common defect.
- Multi-line text in boxes: build one `Text` per line and `VGroup(...).arrange(DOWN, buff=0.1)`, so lines centre. `Text("a\nb")` left-aligns.
- Bullets with wrapped lines: bullet only the first line; indent continuation lines by shifting them.
- Size boxes from their content: `width=max(w, text.width + 0.4)`.
- Code: `Code(code_string=src, language=..., formatter_style="monokai", add_line_numbers=False, background="window", paragraph_config={"font": MONO, "font_size": 22})`. Keep snippets ≤ 12 lines; highlight the line being discussed rather than showing more.
- Arrows between boxes: `Arrow(a.get_right(), b.get_left(), buff=0.1)`; put arrow labels `next_to(arrow, UP, buff=0.1)` and check they clear neighbouring boxes.

## Gotchas seen in practice

| Symptom | Cause / fix |
|---|---|
| `pip install manim` fails on pycairo (NixOS) | Use `nix build nixpkgs#manim` and call its `bin/manim`. |
| `ValueError: setting an array element with a sequence` | A loop variable shadowed a numeric coordinate (e.g. `for x in items` inside code that uses `x` as a position). Rename. |
| Render log contains "Error" but the render succeeded | Grep matched on-screen text. Check the exit code and `^SYNC` lines instead. |
| The Read tool shows an old image | The file was still being written or the path was reused. Wait for ffmpeg to exit; use a new filename per round. |
| A reveal fires before or after its word | Use `self.at("word")`, not a fraction of the clip duration. Allow alternate spellings in a tuple. |
| Segment overruns (`SYNC ... overran`) | Too many animations for the clip. Shorten run_times, use `remaining()` for the last one, or split the segment's narration. |
| Pauses feel dead between segments | Keep `PAD` at ~0.35 s and transitions ≤ 0.8 s; put the next segment's first animation at its start. |
| Music fights the voice | Use `finish.py` ducking; music mean ~14 dB below narration. Check with `volumedetect`. |
| Scribe STT mishears names | Prefer TTS timestamps (exact script text). If you must transcribe, pass repeated `keyterms` multipart fields (not one JSON string); `additional_formats` needs `diarize=true` and `timestamps_granularity=word`. |
| Partial rerender needed | `--disable_caching` keeps renders deterministic; for long videos split into chapter scenes so only one re-renders. |

## Review checklist (per frame)

1. Can every word be read at 480p?
2. Does anything overlap, touch the frame edge, or sit under another object?
3. Is anything on screen that the narration has moved past?
4. Does the frame show what is being said at that timestamp?
5. Is there a single obvious focal point?
