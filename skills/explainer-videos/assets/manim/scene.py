"""Starter Manim scene. Copy next to narrated.py and script.json, then run from that folder:

    manim -ql --disable_caching scene.py Explainer > review/render.log 2>&1 || { tail -30 review/render.log; false; }
"""
from narrated import *

BG = "#0e1117"
SANS = "Avenir Next"   # pick fonts that exist: fc-list : family
MONO = "Menlo"
ENTITY_A = BLUE_C      # one colour per entity for the whole video, never reused
ENTITY_B = GOLD_C
OK = GREEN_C
BAD = RED_C


def T(s, size=28, color=WHITE, font=SANS, weight=NORMAL):
    return Text(s, font=font, font_size=size, color=color, weight=weight)


def box(lines, color, width=None, title_size=32, line_size=24, pad=0.35):
    texts = [T(lines[0], title_size, color, weight=BOLD)] + [T(l, line_size, GREY_B) for l in lines[1:]]
    col = VGroup(*texts).arrange(DOWN, buff=0.14)
    w = max(width or 0, col.width + 2 * pad)
    rect = RoundedRectangle(corner_radius=0.18, width=w, height=col.height + 2 * pad,
                            stroke_color=color, fill_color=color, fill_opacity=0.12)
    col.move_to(rect)
    return VGroup(rect, col)


def chip(s, color, size=22):
    t = T(s, size, color)
    r = RoundedRectangle(corner_radius=0.15, width=t.width + 0.4, height=t.height + 0.3,
                         stroke_color=color, fill_color=color, fill_opacity=0.12)
    t.move_to(r)
    return VGroup(r, t)


def header(s):
    return T(s, 40, WHITE, weight=BOLD).to_corner(UL, buff=0.5)


class Explainer(NarratedScene):
    def construct(self):
        self.camera.background_color = BG
        for part in (self.intro, self.core, self.outro):
            part()

    def clear(self, run_time=0.5):
        if self.mobjects:
            self.play(*[FadeOut(m) for m in self.mobjects], run_time=run_time)

    def intro(self):
        self.say("intro1")
        title = T("One question", 64, weight=BOLD)
        self.play(Write(title), run_time=1.2)
        self.at("ours")
        self.play(title.animate.to_edge(UP), FadeIn(chip("What does this video answer?", ENTITY_A), shift=UP),
                  run_time=min(1.0, self.remaining()))
        self.done()
        self.clear()

    def core(self):
        self.say("core1")
        h = header("Two ideas")
        a = box(["Narration", "recorded first"], ENTITY_A)
        b = box(["Picture", "timed to words"], ENTITY_B)
        VGroup(a, b).arrange(RIGHT, buff=2.0)
        self.play(FadeIn(h), FadeIn(a, shift=UP), FadeIn(b, shift=UP))
        self.at("arrow")
        arrow = Arrow(a.get_right(), b.get_left(), buff=0.1, color=GREY_B)
        self.play(GrowArrow(arrow), run_time=min(0.8, self.remaining()))
        self.done()
        self.clear()

    def outro(self):
        self.say("outro1")
        steps = VGroup(*[chip(s, c) for s, c in (("script", ENTITY_A), ("voice", ENTITY_A), ("picture", ENTITY_B), ("mp4", OK))])
        steps.arrange(RIGHT, buff=0.5)
        self.play(LaggedStart(*[FadeIn(s, shift=UP) for s in steps], lag_ratio=0.2), run_time=min(1.5, self.remaining()))
        self.done()
