"""Draws hero.svg, the animation at the top of the README. The words are outlines, so change them here, not in the SVG.

uv run --no-project --with uharfbuzz --with fonttools --with pillow python assets/hero.py Inter.ttf NotoSansHebrew.ttf

Both fonts must be the variable versions. hero-still.png is the first frame, drawn by a browser with the animations removed.
"""
import math, random, re, sys, tempfile
from pathlib import Path
import uharfbuzz as hb
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src/stentor"))
import mark
random.seed(4)
W, H, T, S0 = 1100, 600, 9.4, 5.25
INTER, HEB = sys.argv[1:3]
TMP = tempfile.TemporaryDirectory()
BLUE, BG, PANEL, EDGE, TEXT, MUTED = "#6b80ff", "#0a0a0b", "#17181d", "#3b3e48", "#f1f1ef", "#9a9eaa"

fonts = {}
def font(path, wght):
    if (path, wght) not in fonts:
        f = TTFont(path)
        ax = {a.axisTag: a.defaultValue for a in f["fvar"].axes}; ax["wght"] = wght
        f = instantiateVariableFont(f, ax)
        p = f"{TMP.name}/f{len(fonts)}.ttf"; f.save(p)
        fonts[path, wght] = (f, hb.Font(hb.Face(hb.Blob.from_file_path(p))))
    return fonts[path, wght]

def run(text, x, y, size, path, wght, rtl=False):
    """Outlines of one run; returns (path data, advance)."""
    tt, hf = font(path, wght); gs = tt.getGlyphSet(); k = size / tt["head"].unitsPerEm
    b = hb.Buffer(); b.add_str(text); b.guess_segment_properties(); b.direction = "rtl" if rtl else "ltr"; hb.shape(hf, b)
    out, x0 = [], x
    for i, p in zip(b.glyph_infos, b.glyph_positions):
        pen = DecomposingRecordingPen(gs); gs[tt.getGlyphName(i.codepoint)].draw(pen)
        P = lambda q: f"{x + (q[0] + p.x_offset) * k:.1f} {y - (q[1] + p.y_offset) * k:.1f}"
        for op, a in pen.value:
            if op == "moveTo": out.append("M" + P(a[0]))
            elif op == "lineTo": out.append("L" + P(a[0]))
            elif op == "curveTo": out.append("C" + " ".join(map(P, a)))
            elif op == "qCurveTo":
                for n in range(len(a) - 1):
                    e = a[n + 1] if n == len(a) - 2 else ((a[n][0] + a[n + 1][0]) / 2, (a[n][1] + a[n + 1][1]) / 2)
                    out.append("Q" + P(a[n]) + " " + P(e))
            else: out.append("Z")
        x += p.x_advance * k
    return "".join(out), x - x0

def dots_in(d, n):
    """n points spread over the letters of path d."""
    from PIL import Image, ImageDraw
    nums = [[tuple(map(float, q.split())) for q in re.findall(r"-?[\d.]+ -?[\d.]+", c)] for c in d.split("Z") if c]
    im = Image.new("1", (W, H)); 
    for poly in nums:
        m = Image.new("1", (W, H)); ImageDraw.Draw(m).polygon(poly, fill=1)
        from PIL import ImageChops
        im = ImageChops.logical_xor(im, m)
    pts = [(x, y) for y in range(H) for x in range(W) if im.getpixel((x, y))]
    pts.sort(); return [pts[int((i + random.random()) * len(pts) / n)] for i in range(n)]

css = []
def kf(name, stops, prop):
    """stops: script time -> value, turned into loop percentages. Values at the loop's ends are interpolated."""
    st = sorted((((t - S0) % T) / T * 100, v) for t, v in stops)
    a, b = st[-1], st[0]
    mix = lambda u, v, f: [p + (q - p) * f for p, q in zip(u, v)]
    f = (100 - a[0]) / (100 - a[0] + b[0]) if (100 - a[0] + b[0]) else 0
    end = mix(a[1], b[1], f)
    st = [(0, end)] * (b[0] > 0) + st + [(100, end)]
    css.append(f"@keyframes {name}{{" + "".join(f"{p:.2f}%{{{prop(v)}}}" for p, v in st) + "}")
    return prop(end)
op = lambda v: f"opacity:{v[0]:.3g}"
base = {}   # element id -> what it looks like at the first frame, for viewers that don't animate
def anim(i, stops, prop):
    base[i] = kf("k" + i, stops, prop); css.append(f"#{i}{{{base[i]};animation:k{i} {T}s linear infinite}}")

ONS = [(0.5, 2.4), (4.3, 6.2)]          # keys held
FLY = [2.95, 6.75]; CLEAR = 8.85

# --- the voice, and the pill's bars as overlay.qml moves them ---
def level(t):
    for a, b in ONS:
        if a + .15 < t < b - .1:
            u = t - a
            return max(0, .95 * abs(math.sin(u * 7.3 + a)) ** .7 * (.65 + .35 * math.sin(u * 2.9 + 1))) + .05
    return 0
N, HALF = 19, 10
hist, hts, env = [0] * (HALF + 1), [.035] * N, 0
seed = [.7 + .3 * abs(math.fmod(math.sin(i * 12.9898) * 43758.5453, 1)) for i in range(N)]
bars = [[] for _ in range(N)]; dt = 1 / 60
for f in range(int(T * 60)):
    t = f * dt; env += (level(t) - env) * min(1, (30 if level(t) > env else 9) * dt)
    for k in range(HALF, 0, -1): hist[k] += (hist[k - 1] - hist[k]) * min(1, 16 * dt)
    hist[0] = env; trans = next((t - b for a, b in ONS if b < t < b + .6), None)
    for i in range(N):
        d = abs(i - 9); tp = 1 - (d / 9) ** 2 * .7
        rest = .08 * tp * .65 * seed[i]
        if trans is not None: target = .035 + max(rest * .45, .55 * math.exp(-((i - (trans * 1.9 - .1) * N) / 1.7) ** 2))
        else: target = .035 + max(rest, min(1, 1.8 * hist[min(HALF, round(d * HALF / 9))]) * tp * seed[i] * (.78 + .22 * math.sin(t * 9 + i * 1.7)) * .97)
        hts[i] += (target - hts[i]) * min(1, 20 * dt)
        if f % 5 == 0 and any(a - .1 < t < b + .8 for a, b in ONS): bars[i].append((t, [max(.09, hts[i])]))

body = []
# --- helmet ---
HS, HX, HY = 2.75, 14, -8
head = (f'<g transform="translate({HX} {HY}) scale({HS})"><g id="head"><path fill="{BLUE}" d="M{mark.HELMET.strip().replace(" ", "L")}ZM{mark.CREST.strip().replace(" ", "L")}Z"/>')
for n, (x0, y0, x1, y1) in enumerate(mark.VOICE):
    head += f'<g transform="translate({x0} {y0})"><g id="v{n}"><path d="M0 0L{x1 - x0:.1f} {y1 - y0:.1f}" stroke="{BLUE}" stroke-width="{mark.VOICE_WIDTH}" stroke-linecap="round"/></g></g>'
    st = [(t / 100, [.35 + min(.95, .95 * level(t / 100 - .05 * (n == 1))), .28 + min(.72, 1.5 * level(t / 100))]) for t in range(0, int(T * 100), 9) if any(a - .1 < t / 100 < b + .3 for a, b in ONS)]
    anim(f"v{n}", st, lambda v: f"transform:scale({v[0]:.3g});opacity:{v[1]:.3g}")
body.append(head + "</g></g>")
anim("head", [p for a, b in ONS for p in ((a, [0]), (a + .22, [-4]), (b, [-4]), (b + .3, [0]))], lambda v: f"transform:rotate({v[0]:.3g}deg)")
css.append("#head{transform-origin:50px 105px}")

# --- keys ---
KY = 452
def key(x, w, label, n):
    d, adv = run(label, 0, 0, 34, INTER, 560)
    body.append(f'<rect x="{x}" y="{KY + 10}" width="{w}" height="82" rx="17" fill="{EDGE}"/><g id="key{n}"><rect x="{x + 1}" y="{KY + 1}" width="{w - 2}" height="78" rx="16" fill="{PANEL}" stroke="{EDGE}" stroke-width="2"/>'
                f'<rect id="lit{n}" x="{x}" y="{KY}" width="{w}" height="80" rx="17" fill="#3f57f0"/><path transform="translate({x + (w - adv) / 2:.1f} {KY + 52})" fill="{TEXT}" d="{d}"/></g>')
    anim(f"key{n}", [p for a, b in ONS for p in ((a - .06, [0]), (a + .05, [9]), (b, [9]), (b + .1, [0]))], lambda v: f"transform:translateY({v[0]:.3g}px)")
    anim(f"lit{n}", [p for a, b in ONS for p in ((a - .02, [0]), (a + .05, [1]), (b, [1]), (b + .12, [0]))], op)
key(30, 104, "Alt", 0); key(152, 208, "Space", 1)

# --- two apps ---
X, WW = 420, 660
def label(text, x, y, size=25, fill=MUTED, w=480):
    body.append(f'<path fill="{fill}" d="{run(text, x, y, size, INTER, w)[0]}"/>')
body.append(f'<rect x="{X + 1}" y="21" width="{WW - 2}" height="190" rx="22" fill="{PANEL}" stroke="{EDGE}" stroke-width="2"/><path d="M{X + 2} 84H{X + WW - 2}" stroke="{EDGE}" stroke-width="2"/>')
label("Email to Maya", X + 32, 62)
body.append(f'<rect x="{X + 1}" y="241" width="{WW - 2}" height="190" rx="22" fill="{PANEL}" stroke="{EDGE}" stroke-width="2"/><path d="M{X + 2} 304H{X + WW - 2}" stroke="{EDGE}" stroke-width="2"/>')
label("Team chat", X + 32, 282)
BA, BB, SZ = 160, 380, 40
ta, aw = run("Move the launch to Thursday.", X + 32, BA, SZ, INTER, 480)
right, x, tb = X + WW - 32, X + WW - 32, ""
for s, fo, rtl in (("אני עושה ", HEB, True), ("deploy", INTER, False), (" מחר בבוקר", HEB, True)):
    adv = run(s, 0, 0, SZ, fo, 480, rtl)[1]; x -= adv; tb += run(s, x, BB, SZ, fo, 480, rtl)[0]
texts = [(ta, BA, X + 32, X + 32 + aw + 7), (tb, BB, right, x - 7)]
for n, (d, y, c0, c1) in enumerate(texts):
    f = FLY[n]
    body.append(f'<path id="t{n}" fill="{TEXT}" d="{d}"/>')
    anim(f"t{n}", [(f + .36, [0]), (f + .6, [1]), (CLEAR, [1]), (CLEAR + .25, [0])], op)
    on = (CLEAR + .3 - T, 3.85) if n == 0 else (3.85, CLEAR + .3)
    body.append(f'<g id="c{n}"><rect id="b{n}" x="-2" y="{y - 36}" width="4" height="46" rx="2" fill="{BLUE}"/></g>')
    e = .001
    mv = [(f + .5, [c0]), (f + .5 + e, [c1]), (CLEAR + .2, [c1]), (CLEAR + .2 + e, [c0])]
    anim(f"c{n}", mv, lambda v: f"transform:translateX({v[0]:.1f}px)")
    anim(f"b{n}", [(on[0], [0]), (on[0] + e, [1]), (on[1], [1]), (on[1] + e, [0])], op)

# --- pill, 1.6 times its real size ---
K, PX, PY = 1.6, X + WW / 2, 520
x0, step = PX - (N * 10 - 2.5) / 2 * K, 10 * K
rows = "".join(f"M{x0 + (i * 4 + k + .5) * 2.5 * K:.1f} {PY + (r - 7.5) * 2.5 * K:.1f}h0" for i in range(N) for k in range(3) for r in range(16))
pill = (f'<mask id="m" maskUnits="userSpaceOnUse" x="{PX - 180}" y="{PY - 45}" width="360" height="90"><path d="{rows}" stroke="#fff" stroke-width="3.3" stroke-linecap="square" transform="translate(0 0)"/></mask>'
        f'<g id="pill"><rect x="{PX - 112 * K:.1f}" y="{PY - 28 * K:.1f}" width="{224 * K:.1f}" height="{56 * K:.1f}" rx="{28 * K:.1f}" fill="{BG}" stroke="{EDGE}" stroke-width="2"/><g mask="url(#m)" fill="{BLUE}">')
pill = pill.replace('stroke-width="3.3" stroke-linecap="square" transform="translate(0 0)"', 'stroke-width="3.2" stroke-linecap="round"')
for i in range(N):
    pill += f'<rect id="p{i}" x="{x0 + i * step - 1:.1f}" y="{PY - 32}" width="{7.5 * K + 2:.1f}" height="64"/>'
    anim(f"p{i}", bars[i], lambda v: f"transform:scaleY({v[0]:.2g})")
css.append(f"#pill rect{{transform-origin:0 {PY}px}}")
body.append(pill + "</g></g>")
css.append(f"#pill{{transform-origin:{PX}px {PY}px}}")
anim("pill", [p for n, (a, b) in enumerate(ONS) for p in ((a, [0, 8, .9]), (a + .14, [1, 0, 1]), (FLY[n] + .1, [1, 0, 1]), (FLY[n] + .24, [0, 8, .9]))], lambda v: f"opacity:{v[0]:.3g};transform:translateY({v[1]:.3g}px) scale({v[2]:.3g})")

# --- the voice's dots become the letters ---
for n, (d, *_ ) in enumerate(texts):
    M = 280; pts = dots_in(d, M); f = FLY[n]
    st = lambda t: f"{((t - S0) % T) / T * 100:.2f}%"
    go = "translate(var(--x),var(--y))"
    css.append(f"@keyframes f{n}{{0%,{st(f - .02)}{{opacity:0;transform:{go};animation-timing-function:step-end}}{st(f)}{{opacity:1;transform:{go};animation-timing-function:cubic-bezier(.5,0,.15,1)}}{st(f + .5)}{{opacity:1;transform:none}}{st(f + .66)},100%{{opacity:0;transform:none}}}}")
    css.append(f".f{n} path{{opacity:0;animation:f{n} {T}s linear infinite}}")
    g = f'<g class="f{n}" stroke="{BLUE}" stroke-width="5" stroke-linecap="round">'
    for i, (px, py) in enumerate(pts):
        # from the bar at the same place along the pill, so the paths don't cross
        b = min(N - 1, int(i * N / M)); sx = x0 + b * step + random.choice((.5, 1.5, 2.5)) * 2.5 * K; sy = PY + random.gauss(0, 7)
        g += f'<path style="--x:{sx - px:.0f}px;--y:{sy - py:.0f}px;animation-delay:{random.random() * .13 - T:.2f}s" d="M{px} {py}h0"/>'
    body.append(g + "</g>")

css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" fill="none"><title>Hold Alt+Space and speak: the words appear at the cursor, in an email and then in a chat</title>'
       f'<style>{"".join(css)}</style>{"".join(body)}</svg>\n')
(HERE / "hero.svg").write_text(svg); print(len(svg))
