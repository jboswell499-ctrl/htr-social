#!/usr/bin/env python3
"""HTR scenes: every swipe set is a different THING, not a different colour of the same poster.

Justin, 2026-12-24: "Styles all still look the same. Be more creative."  He was right. fresh.py had
58,000 designs, but every one was the same layout: a sentence on a flat colour, a progress bar on
top, the byline bottom left. Here each scene is its own object with its own composition: a text
thread, a receipt, a ransom note, a fight poster, a highway sign, and so on.

pick() rules
  - a scene never comes back until at least 10 other scenes have run (all swipe slots together);
  - when it does come back it uses the colourway it used least recently;
  - "want" (tiktok_slides.py --want) puts the scenes that match today's trend scan first, as long as
    they are not among the last 6 sets; the fresh check still applies and the rotation is the fallback;
  - Sunday (motif="cross") uses the Sunday scenes, which are built around a cross.
Every scene keeps the words inside the safe area (top 15% and bottom 22% clear, clear of TikTok's
right-hand buttons). Artwork may run past it. Called by tiktok_slides.py.

  scenes.py --sheet OUT_DIR --json slides.json [--scene NAME]     preview scenes (no history written)
"""
import argparse, glob, hashlib, json, os, random, re, subprocess, sys, urllib.parse

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1920
X, Y, BW, BH = 84, 288, 846, 1210            # the safe box: left, top, width, height
REST = 10                                    # other scenes that must run before one returns
MINPX = 58                                   # smallest main type allowed
MINSMALL = 38                                # smallest supporting type allowed

FONTS = {  # css family: (package, weight)
    "anton": ("anton", 400), "archivo": ("archivo-black", 400), "inter5": ("inter", 500), "inter7": ("inter", 700),
    "inter9": ("inter", 900), "dmserif": ("dm-serif-display", 400), "elite": ("special-elite", 400),
    "caveat": ("caveat", 700), "marker": ("permanent-marker", 400), "bebas": ("bebas-neue", 400),
    "slab": ("alfa-slab-one", 400), "abril": ("abril-fatface", 400), "oswald": ("oswald", 700),
    "playfair": ("playfair-display", 900), "vt": ("vt323", 400), "neon": ("tilt-neon", 400), "rye": ("rye", 400),
    "overpass": ("overpass", 800), "gochi": ("gochi-hand", 400), "grace": ("covered-by-your-grace", 400),
    "ultra": ("ultra", 400), "rubik": ("rubik-mono-one", 400), "bungee": ("bungee", 400),
    "black": ("unifrakturcook", 700), "barcode": ("libre-barcode-39", 400), "saira": ("saira-extra-condensed", 800),
    "bangers": ("bangers", 400), "mono": ("chivo-mono", 700), "sketch": ("cabin-sketch", 700),
}


def _file(fd, fam):
    p, w = FONTS[fam]
    return os.path.join(fd, p, "files", "%s-latin-%d-normal.woff2" % (p, w))

def ensure_fonts(work=os.path.expanduser("~/htr-engine")):
    fd = os.path.join(work, "node_modules", "@fontsource")
    miss = lambda: sorted({FONTS[f][0] for f in FONTS if not os.path.isfile(_file(fd, f))})
    if miss():
        os.makedirs(work, exist_ok=True)
        if not os.path.isfile(os.path.join(work, "package.json")):
            subprocess.run(["npm", "init", "-y"], cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["npm", "i", "--silent", "--no-audit", "--no-fund"] + ["@fontsource/" + p for p in miss()],
                       cwd=work, timeout=300, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return fd, miss()


# ---------------------------------------------------------------- helpers
def esc(t): return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
def mk(t): return re.sub(r"\*(.+?)\*", r"<em>\1</em>", esc(t))
def plain(t): return re.sub(r"\s+", " ", re.sub(r"[*|]", " ", t)).strip()
def lines_of(s): return [x.strip() for x in s["text"].split("|") if x.strip()]
def words_of(s):
    """[(word, is accent)] with the punctuation after an accent left outside it."""
    out, hot = [], False
    for w in s["text"].replace("|", " ").split():
        st = w.startswith("*"); hot = hot or st; core = w.replace("*", "")
        out.append((core, hot))
        if w.count("*") == 2 or (w.count("*") == 1 and not st): hot = False
    return out
def _join(ws):
    out = ""; k = 0
    while k < len(ws):
        if ws[k][1]:
            j = k
            while j < len(ws) and ws[j][1]: j += 1
            run = " ".join(w for w, _ in ws[k:j]); m = re.match(r"(.*?)([.,!?]*)$", run)
            out += (" " if out else "") + "*%s*%s" % (m.group(1), m.group(2)); k = j
        else: out += (" " if out else "") + ws[k][0]; k += 1
    return out
def reflow(s, w, h, cw, lh, kmax=6, grow=None):
    """Break the sentence so the type comes out as big as possible in w x h. cw and lh are the average
    letter width and the line height in em. grow: line lengths to aim for instead (an eye chart)."""
    ws = words_of(s); L = [len(x) for x, _ in ws]; n = len(ws); best = None
    def cuts(a, k):
        if k == 1: yield [n]; return
        for b in range(a + 1, n - k + 2):
            for rest in cuts(b, k - 1): yield [b] + rest
    for k in range(2, min(kmax, n) + 1):
        for c in cuts(0, k):
            parts = list(zip([0] + c[:-1], c)); lens = [sum(L[a:b]) + b - a - 1 for a, b in parts]
            brk = sum(1 for a, b in parts for q in range(a, b - 1) if ws[q][0][-1] in ".?!")
            if grow: score = -sum(abs(x - g) for x, g in zip(lens, grow)) - 3 * abs(k - min(4, n)) - brk
            else: score = min(w / (max(lens) * cw), h / (k * lh)) * (1 - .07 * brk) * (.93 if lens[-1] <= 3 else 1)
            if best is None or score > best[0]: best = (score, [_join(ws[a:b]) for a, b in parts])
    return best[1] if best else lines_of(s)
def accent_of(s):
    m = re.search(r"\*(.+?)\*", s["text"]); return m.group(1).strip(" .,!?") if m else ""
def svg(body, w, h, vb=None):
    return "url(\"data:image/svg+xml,%s\")" % urllib.parse.quote(
        "<svg xmlns='http://www.w3.org/2000/svg' width='%s' height='%s' viewBox='%s'>%s</svg>" % (w, h, vb or "0 0 %s %s" % (w, h), body))
def noise(freq, alpha, seed=1, size=600, dark=True):
    c = "0 0 0 0 0  0 0 0 0 0  0 0 0 0 0" if dark else "0 0 0 0 1  0 0 0 0 1  0 0 0 0 1"
    return svg("<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='%s' numOctaves='4' seed='%d' stitchTiles='stitch'/>"
               "<feColorMatrix values='%s  %.2f 0 0 0 %.2f'/></filter><rect width='100%%' height='100%%' filter='url(#n)'/>" % (freq, seed, c, alpha * 3, -alpha * 1.25), size, size)
def box(inner, x=X, y=Y, w=BW, h=BH, css="", cls=""):
    return "<div class='%s' style='position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;%s'>%s</div>" % (cls, x, y, w, h, css, inner)
def fit(inner, mx, w, h, css=""):
    """Shrinks its font size from mx until everything inside fits w x h."""
    return "<div class='fit' data-max='%d' style='width:%dpx;height:%dpx;%s'><div class='in'>%s</div></div>" % (mx, w, h, css, inner)
def just(lines, w, h, mx, css="", gap=0):
    """Every line blown up to the full width, like a letterpress bill."""
    return "<div class='just' data-w='%d' data-h='%d' data-max='%d' data-gap='%d' style='width:%dpx;%s'>%s</div>" % (
        w, h, mx, gap, w, css, "".join("<div class='jl'><span>%s</span></div>" % x for x in lines))
def by(x, y, color, css=""):
    return "<div class='by' style='left:%dpx;top:%dpx;color:%s;%s'>JUSTIN BOSWELL</div>" % (x, y, color, css)
def small_of(s): return mk(s["small"]) if s.get("small") else ""


# ---------------------------------------------------------------- scenes
# each takes (slide, i, n, variant, rnd) and returns (css, html)

def texts(s, i, n, v, r):
    bg, me, met, them, themt, bar = [("#FFFFFF", "#1F6BFF", "#fff", "#E9E9EC", "#111", "#F4F4F6"),
                                     ("#0B0B0D", "#E2B04A", "#141007", "#26262A", "#F3F1EA", "#161618"),
                                     ("#EFE4D4", "#0F6B4B", "#fff", "#fff", "#1b1b1b", "#E2D3BD")][v]
    ls = reflow(s, 800, (620 if s.get('small') else 760), 0.6, 1.75, 5); out = ""
    for k, l in enumerate(ls):
        last = k == len(ls) - 1
        out += "<div class='b me%s'>%s</div>" % (" tail" if last else "", mk(l))
    sm = small_of(s)
    if sm: out += "<div class='b th tail'>%s</div>" % sm
    else: out += "<div class='b th tail dots'><i></i><i></i><i></i></div>"
    css = """.card{background:%s}.hd{position:absolute;left:0;top:0;width:100%%;height:350px;background:%s}
    .av{position:absolute;left:480px;top:150px;width:120px;height:120px;border-radius:60px;background:linear-gradient(#A9ADB8,#7E8390)}
    .av:before{content:'';position:absolute;left:40px;top:24px;width:40px;height:40px;border-radius:50%%;background:#fff}
    .av:after{content:'';position:absolute;left:24px;top:70px;width:72px;height:40px;border-radius:40px 40px 14px 14px;background:#fff}
    .in{display:flex;flex-direction:column;gap:.17em;font-family:inter7;letter-spacing:-.025em;line-height:1.14}
    .b{white-space:nowrap;padding:.24em .42em .28em;border-radius:.52em;max-width:none;position:relative}
    .me{align-self:flex-end;background:%s;color:%s}.me.tail{border-bottom-right-radius:.1em}
    .th{align-self:flex-start;background:%s;color:%s;margin-top:.35em;font-size:.5em;white-space:normal;max-width:88%%;line-height:1.25;border-radius:.7em;padding:.5em .7em}
    .th.tail{border-bottom-left-radius:.15em}.dots{display:flex;gap:.35em;padding:.75em .8em}.dots i{width:.5em;height:.5em;border-radius:50%%;background:currentColor;opacity:.45}
    em{font-style:normal;text-decoration:underline;text-decoration-thickness:.07em;text-underline-offset:.12em}""" % (bg, bar, me, met, them, themt)
    body = "<div class='hd'><div class='av'></div></div>" + box(fit(out, 230, BW, 990, "display:flex;align-items:center"), y=420, h=990)
    return css, body + by(X, 1462, themt, "opacity:.45")

def receipt(s, i, n, v, r):
    desk = ["#C8372D", "#20443A", "#E9B23C"][v]
    rows = "".join("<div class='r'>%s</div>" % mk(l) for l in reflow(s, 740, (430 if s.get('small') else 690), 0.6, 1.16, 6))
    sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    greek = "".join("<div class='g'><i style='width:%d%%'></i><i style='width:%d%%'></i></div>" % (r.randint(26, 52), r.randint(9, 15)) for _ in range(3))
    zig = "polygon(0 14px," + ",".join("%.2f%% %s" % (k * 100 / 44., "0" if k % 2 else "14px") for k in range(45)) + ",100% calc(100% - 14px)," + \
          ",".join("%.2f%% %s" % (100 - k * 100 / 44., "100%" if k % 2 else "calc(100% - 14px)") for k in range(45)) + ")"
    css = """.card{background:%s}.card:before{content:'';position:absolute;inset:0;background:%s;opacity:.55}
    .wrap{position:absolute;left:70px;top:-60px;width:880px;height:1640px;transform:rotate(%.1fdeg);filter:drop-shadow(0 30px 34px rgba(0,0,0,.45))}
    .pap{position:absolute;inset:0;background:linear-gradient(90deg,#e9e6de,#fbfaf5 12%%,#fdfcf8 60%%,#e8e4da);clip-path:%s}
    .g{display:flex;justify-content:space-between;margin:20px 0}.g i{height:16px;background:#8b8880;opacity:.55}
    .dash{border-top:6px dashed #3b3a37;margin:26px 0}
    .in{font-family:mono;text-transform:uppercase;letter-spacing:-.06em;line-height:1.16;color:#1b1b1a}.r{white-space:nowrap}
    .sm{font-family:mono;font-size:.42em;line-height:1.35;letter-spacing:-.03em;margin-top:.9em;text-transform:none}
    em{font-style:normal;position:relative;display:inline-block}
    em:after{content:'';position:absolute;left:-.22em;right:-.22em;top:-.1em;bottom:-.12em;border:.085em solid #D3202A;border-radius:50%% 46%% 52%% 48%%;transform:rotate(-4deg)}
    .bc{font-family:barcode;font-size:150px;line-height:1;color:#1b1b1a;white-space:nowrap;overflow:hidden}""" % (
        desk, noise(.012 if v == 1 else .7, .5, 4), [-2.4, 1.8, -1.2][i % 3], zig)
    inner = "<div class='wrap'><div class='pap'></div><div style='position:absolute;left:70px;top:330px;width:740px'>%s<div class='dash'></div>%s<div class='dash'></div><div class='bc'>HARDTOREPLACE</div></div></div>" % (
        greek, fit(rows + sm, 230, 740, 690, "display:flex;align-items:center"))
    return css, inner + by(X + 70, 1512 - 20, "#77736a")

def ransom(s, i, n, v, r):
    css = """.card{background:%s}.card:before{content:'';position:absolute;inset:0;background:%s;mix-blend-mode:multiply}
    .in{line-height:1.2;text-align:center}.w{white-space:nowrap}.c{display:inline-block;margin:.03em .015em;padding:0 .1em;box-shadow:.03em .045em .07em rgba(0,0,0,.4)}
    .sp{display:inline-block;width:.32em}.sm{font-family:elite;font-size:.44em;line-height:1.3;margin:.9em auto 0;background:#f4f1e8;color:#111;padding:.35em .6em;display:inline-block;transform:rotate(-1deg);box-shadow:3px 5px 8px rgba(0,0,0,.35)}""" % (
        ["#C7A06B", "#D9D5CB", "#7C1F1F"][v], noise(.9, .55, 7))
    fams = ["anton", "abril", "slab", "playfair", "archivo", "elite", "ultra", "bebas", "oswald", "dmserif", "rubik", "bungee"]
    cols = [("#F6F2E7", "#111"), ("#111", "#F6F2E7"), ("#D42A2A", "#fff"), ("#F2C230", "#111"), ("#fff", "#C21F1F"),
            ("#1E4E8C", "#fff"), ("#E9DDC3", "#2a2118"), ("#2F7D57", "#fff"), ("#F29BB2", "#111")]
    out = ""; prev = None
    for l in reflow(s, 846, (800 if s.get('small') else 1130), 0.7, 1.25, 6):
        t = ""; hot = False
        for ch in l:
            if ch == "*": hot = not hot; continue
            if ch == " ": t += "<span class='sp'></span>"; continue
            if ch in ".,'’!?":
                t += "<span style='font-family:archivo;color:%s'>%s</span>" % ("#fff" if v == 2 else "#111", esc(ch)); continue
            c = ("#D42A2A", "#fff") if hot and v != 2 else (("#F2C230", "#111") if hot else r.choice([x for x in cols if x != prev and x[0] not in ("#D42A2A",)]))
            prev = c; f = r.choice(fams)
            fs = {"rubik": .7, "bungee": .78, "ultra": .74, "slab": .84, "archivo": .84, "bebas": 1.12}.get(f, 1)
            up = ch.upper() if r.random() < .6 or f in ("rubik", "bungee", "bebas") else ch
            t += "<span class='c' style='font-family:%s;font-size:%.2fem;background:%s;color:%s;transform:rotate(%.1fdeg) translateY(%.2fem);line-height:1.12'>%s</span>" % (
                f, fs * r.uniform(.92, 1.08), c[0], c[1], r.uniform(-7, 7), r.uniform(-.05, .05), esc(up))
        out += "<div class='w'>%s</div>" % t
    if s.get("small"): out += "<div class='sm'>%s</div>" % small_of(s)
    return css, box(fit(out, 300, BW, 1130, "display:flex;align-items:center;justify-content:center")) + \
        by(X, 1462, "#fff" if v == 2 else "#2a2118", "background:%s;padding:4px 10px" % ("#111" if v == 2 else "#F6F2E7"))

def fight(s, i, n, v, r):
    g, ink, rule = [("linear-gradient(#F8C61E 8%,#F47A20 50%,#D6202B 92%)", "#121212", "#121212"),
                    ("linear-gradient(#7FD6C2 8%,#F7E7C6 48%,#F2726A 92%)", "#14213A", "#14213A"),
                    ("linear-gradient(#F4F0E4,#F4F0E4)", "#C3161C", "#15110F")][v]
    fams = ["slab", "anton", "ultra", "bebas", "rye"]; r.shuffle(fams)
    ls = [("<span style='font-family:%s'>%s</span>" % (fams[k % 5] if "*" not in l else "slab", mk(l))) for k, l in enumerate(reflow(s, 840, (860 if s.get('small') else 1040), 0.5, 1.05, 6))]
    sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s}.card:after{content:'';position:absolute;inset:0;background:%s;mix-blend-mode:screen;opacity:.8}
    .fr{position:absolute;left:36px;right:36px;top:60px;bottom:60px;border:14px solid %s}.fr:after{content:'';position:absolute;inset:12px;border:4px solid %s}
    .just{text-transform:uppercase;color:%s;line-height:1}.jl{white-space:nowrap}em{font-style:normal;%s}
    .st{position:absolute;left:0;width:100%%;text-align:center;font-family:inter9;font-size:64px;letter-spacing:.5em;text-indent:.5em;color:%s}
    .sm{margin-top:34px;font-family:oswald;text-transform:uppercase;font-size:52px;line-height:1.2;text-align:center;color:%s;border-top:8px solid;border-bottom:8px solid;padding:18px 0}""" % (
        g, noise(.55, .5, 3, dark=False), rule, rule, ink,
        ["color:#FFF9E3", "color:#C2203A", "color:#15110F"][v], rule, rule)
    h = 860 if s.get("small") else 1040
    return css, "<div class='fr'></div><div class='st' style='top:180px'>★★★★★</div>" + \
        box("<div style='display:flex;flex-direction:column;justify-content:center;height:100%%'>%s%s</div>" % (just(ls, 840, h, 560, gap=18), sm), x=120 - 18, w=840, h=1140) + \
        "<div class='st' style='top:1600px'>★★★★★</div>" + by(X + 40, 1458, rule)

def news(s, i, n, v, r):
    paper = ["#F1EBDC", "#F6C9B0", "#E4E6E0"][v]
    def col(k): return "".join("<i style='width:%d%%'></i>" % (100 if r.random() < .82 else r.randint(35, 85)) for _ in range(k))
    head = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 900, (470 if s.get('small') else 740), 0.52, 1.0, 5))
    sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s;color:#171512}.card:after{content:'';position:absolute;inset:0;background:%s;mix-blend-mode:multiply;opacity:.8}
    .mast{position:absolute;left:0;width:1080px;top:120px;text-align:center;font-family:black;font-size:112px;line-height:1}
    .ru{position:absolute;left:50px;right:50px;border-top:5px solid #171512;border-bottom:2px solid #171512;height:12px}
    .in{font-family:playfair;letter-spacing:-.025em;line-height:1.0}.in>div:not(.sm){white-space:nowrap}
    em{font-style:normal;background:linear-gradient(transparent 12%%,#FFE23B 12%% 92%%,transparent 92%%);margin:0 -.06em;padding:0 .06em}
    .sm{font-family:inter5;font-size:.4em;line-height:1.32;letter-spacing:-.01em;margin-top:.8em}
    .cols{position:absolute;left:50px;top:%dpx;width:980px;height:1100px;display:grid;grid-template-columns:repeat(4,1fr);gap:34px}
    .cols i{display:block;height:11px;margin-bottom:15px;background:#171512;opacity:.42}
    .ph{grid-column:span 2;height:400px;background:radial-gradient(circle at 50%% 50%%,#171512 34%%,transparent 36%%) 0 0/16px 16px,linear-gradient(200deg,#cfc8b8,#6f6a5f);filter:contrast(1.1)}""" % (paper, noise(.8, .35, 9), 1120)
    return css, "<div class='mast'>The Daily Standard</div><div class='ru' style='top:258px'></div>" + \
        box(fit(head + sm, 260, 900, 740, "display:flex;align-items:center"), x=60, y=310, w=900, h=740) + \
        "<div class='ru' style='top:1072px'></div><div class='cols'><div>%s</div><div class='ph'></div><div>%s</div></div>" % (col(34), col(34)) + \
        by(445, 1540, "#171512", "background:%s;padding:2px 10px" % paper)

def hazard(s, i, n, v, r):
    word, c, ink, wall = [("WARNING", "#F7B500", "#111", "#8C9196"), ("DANGER", "#D8121B", "#fff", "#4A4F55"), ("CAUTION", "#FF6A13", "#111", "#B9B4A8")][v]
    css = """.card{background:%s}.card:before{content:'';position:absolute;inset:0;background:%s,linear-gradient(120deg,rgba(255,255,255,.25),rgba(0,0,0,.35))}
    .sg{position:absolute;left:44px;top:215px;width:930px;height:1310px;border-radius:44px;background:#F7F5EE;border:12px solid #111;box-shadow:0 26px 50px rgba(0,0,0,.55),inset 0 0 0 8px #F7F5EE;overflow:hidden}
    .tp{position:absolute;left:0;top:0;width:100%%;height:260px;background:%s;border-bottom:12px solid #111;display:flex;align-items:center;justify-content:center;gap:34px;color:%s;font-family:archivo;font-size:118px;letter-spacing:-.01em}
    .st{position:absolute;left:0;bottom:0;width:100%%;height:150px;background:repeating-linear-gradient(-45deg,#111 0 60px,%s 60px 120px);border-top:12px solid #111}
    .bo{position:absolute;width:44px;height:44px;border-radius:50%%;background:radial-gradient(circle at 35%% 30%%,#eee,#777 60%%,#333);box-shadow:0 3px 5px rgba(0,0,0,.6)}
    .in{font-family:anton;text-transform:uppercase;line-height:1.08;color:#111}.in>div:not(.sm){white-space:nowrap}em{font-style:normal;color:%s}
    .sm{font-family:inter7;text-transform:none;font-size:.36em;line-height:1.28;margin-top:.7em}""" % (wall, noise(.35, .5, 12), c, ink, c, {"#F7B500": "#C8161D", "#FF6A13": "#D5480A"}.get(c, c))
    tri = "<svg width='130' height='116' viewBox='0 0 130 116'><path d='M65 6 124 110H6Z' fill='%s' stroke='%s' stroke-width='10' stroke-linejoin='round'/><rect x='58' y='42' width='14' height='34' fill='%s'/><circle cx='65' cy='91' r='8.5' fill='%s'/></svg>" % (c, ink, ink, ink)
    body = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 810, (500 if s.get('small') else 760), 0.45, 1.08, 6)) + ("<div class='sm'>%s</div>" % small_of(s) if s.get("small") else "")
    bolts = "".join("<div class='bo' style='left:%dpx;top:%dpx'></div>" % p for p in [(74, 246), (900, 246), (74, 1452), (900, 1452)])
    return css, "<div class='sg'><div class='tp'>%s%s</div><div style='position:absolute;left:50px;top:300px'>%s</div><div class='st'></div></div>%s" % (
        tri, word, fit(body, 300, 810, 760, "display:flex;align-items:center"), bolts) + by(108, 1316, "#6b6a66")

def eyechart(s, i, n, v, r):
    wall = ["linear-gradient(120deg,#9FC9C0,#6FA398)", "linear-gradient(120deg,#E7B7A3,#C98974)", "linear-gradient(120deg,#33415C,#1B2438)"][v]
    ls = reflow(s, 1, 1, 1, 1, 5, grow=[4, 7, 9, 11, 13]); k = len(ls); ws = [1] * 6; top = (820 if s.get('small') else 1020) // k + 90
    rows = "".join("<div class='row'><b>%d</b><div class='just' data-w='%d' data-h='%d' data-max='400' data-gap='0' style='width:%dpx'><div class='jl'><span>%s</span></div></div></div>" % (
        q + 1, int(700 * ws[q]), max(120, top - 50 * q), int(700 * ws[q]), mk(l)) for q, l in enumerate(ls))
    sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s}.ch{position:absolute;left:64px;top:-40px;width:890px;height:1560px;background:#FBF9F1;box-shadow:0 34px 60px rgba(0,0,0,.4);border-bottom:26px solid #22201d}
    .rows{position:absolute;left:64px;top:%dpx;width:890px;height:1130px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:34px}
    .row{position:relative;display:flex;justify-content:center;width:100%%}.row b{position:absolute;left:26px;top:50%%;transform:translateY(-50%%);font-family:inter7;font-size:30px;color:#9b968a}
    .jl{white-space:nowrap;text-align:center;font-family:slab;text-transform:uppercase;letter-spacing:.02em;line-height:1;color:#151412}
    em{font-style:normal;color:#C6202A}.bar{height:14px;width:700px;border-radius:7px}
    .sm{font-family:inter7;font-size:46px;line-height:1.3;text-align:center;width:700px;color:#151412}""" % (wall, 300)
    return css, "<div class='ch'></div><div class='rows'><div class='bar' style='background:#1F8A5B'></div>%s<div class='bar' style='background:#C6202A'></div>%s</div>" % (rows, sm) + by(374, 1455, "#8b867a")

def lockscreen(s, i, n, v, r):
    bg = ["radial-gradient(circle at 20% 15%,#FF9A5A,transparent 45%),radial-gradient(circle at 85% 30%,#E0458B,transparent 50%),radial-gradient(circle at 40% 85%,#3A2C8F,transparent 60%),#6b2f86",
          "radial-gradient(circle at 80% 10%,#8FE3FF,transparent 45%),radial-gradient(circle at 15% 45%,#2E7DF0,transparent 50%),radial-gradient(circle at 70% 90%,#0B2A6B,transparent 60%),#1c4fa8",
          "radial-gradient(circle at 25% 20%,#F6E08A,transparent 42%),radial-gradient(circle at 85% 45%,#4FA36C,transparent 52%),radial-gradient(circle at 30% 90%,#123C2F,transparent 60%),#2f7a55"][v]
    cards = "".join("<div class='nt%s'><i></i><span>%s</span></div>" % (" hot" if "*" in l else "", mk(l)) for l in reflow(s, 700, (640 if s.get('small') else 900), 0.56, 1.9, 5))
    if s.get("small"): cards += "<div class='nt sm'><span>%s</span></div>" % small_of(s)
    css = """.card{background:%s}.tm{position:absolute;left:0;width:1080px;top:120px;text-align:center;font-family:inter5;font-size:250px;letter-spacing:-.05em;line-height:1;color:#fff;opacity:.95}
    .in{width:100%%;display:flex;flex-direction:column;gap:.24em;font-family:inter7;letter-spacing:-.03em;line-height:1.12;color:#fff}
    .nt{display:flex;align-items:center;gap:.32em;background:rgba(255,255,255,.24);border:2px solid rgba(255,255,255,.3);border-radius:.42em;padding:.3em .36em;white-space:nowrap;box-shadow:0 14px 34px rgba(0,0,0,.18)}
    .nt i{flex:none;width:.72em;height:.72em;border-radius:.2em;background:rgba(255,255,255,.85)}.hot{background:#fff;color:#15131a}.hot i{background:#E5322D}
    em{font-style:normal}.nt.sm{white-space:normal;font-size:.55em;line-height:1.28;border-radius:.7em;padding:.6em .7em}""" % bg
    t = ["5:47", "6:02", "4:58", "5:15", "6:30", "5:00", "4:45"][i % 7]
    return css, "<div class='tm'>%s</div>" % t + box(fit(cards, 200, BW, 960, "display:flex;align-items:center"), y=450, h=960) + by(X, 1460, "#fff", "opacity:.75")

def _letterboard(s, w, h, mx):
    rows = "".join("<div class='rl'>%s</div>" % mk(l) for l in reflow(s, w, h - (260 if s.get("small") else 0), .40, 1.16))
    if s.get("small"): rows += "<div class='sm'>%s</div>" % small_of(s)
    return fit(rows, mx, w, h, "display:flex;align-items:center;justify-content:center")

LB_CSS = """.in{font-family:saira;text-transform:uppercase;text-align:center;line-height:1.02;letter-spacing:.015em;color:#141414}
    .rl{white-space:nowrap;border-bottom:.028em solid rgba(0,0,0,.28);padding:.03em .1em 0;margin-bottom:.07em}em{font-style:normal;color:#C4161C}
    .sm{font-size:.42em;line-height:1.15;margin-top:.5em}"""

def marquee(s, i, n, v, r):
    sky, metal = [("linear-gradient(#0B0F2A,#1C1240 60%,#3B1640)", "#C4161C"), ("linear-gradient(#07181C,#0C3038)", "#E0A32E"), ("linear-gradient(#1B0A0A,#3A0F12)", "#1F6E8C")][v]
    bulbs = ""
    for k in range(17): bulbs += "".join("<i style='left:%dpx;top:%dpx'></i>" % (14 + k * 57, y) for y in (12, 1082))
    for k in range(1, 19): bulbs += "".join("<i style='left:%dpx;top:%dpx'></i>" % (x, 12 + k * 57) for x in (14, 926))
    css = LB_CSS + """.card{background:%s}.fr{position:absolute;left:44px;top:330px;width:966px;height:1120px;background:%s;border-radius:26px;box-shadow:0 0 160px rgba(255,214,130,.35),0 40px 60px rgba(0,0,0,.6)}
    .fr i{position:absolute;width:28px;height:28px;border-radius:50%%;background:#FFF3C4;box-shadow:0 0 22px 7px rgba(255,205,96,.85)}
    .pn{position:absolute;left:112px;top:398px;width:830px;height:984px;background:repeating-linear-gradient(90deg,transparent 0 274px,rgba(0,0,0,.10) 274px 277px),radial-gradient(ellipse at center,#FFFDF2,#F3E6BE);box-shadow:inset 0 0 60px rgba(180,130,30,.35)}
    .top{position:absolute;left:220px;top:150px;width:614px;height:180px;background:%s;border-radius:300px 300px 0 0;box-shadow:inset 0 0 0 12px #FFE7A6}
    .top b{position:absolute;left:0;width:100%%;top:62px;text-align:center;font-family:bungee;font-size:62px;color:#FFF3C4;text-shadow:0 0 24px #FFC94D;font-weight:400;letter-spacing:.04em}""" % (sky, metal, metal)
    return css, "<div class='top'><b>TONIGHT</b></div><div class='fr'>%s</div><div class='pn'></div>" % bulbs + \
        box(_letterboard(s, 800, 920, 330), x=127, y=425, w=800, h=920) + by(X + 330, 1490, "#FFE7A6", "opacity:.8")

def flipboard(s, i, n, v, r):
    bg, tile, on, hot = [("#FFC400", "#17181B", "#F7F4EA", "#FFC400"), ("#12B5A6", "#10222B", "#FFFFFF", "#FFD84A"), ("#D9D6CC", "#1B1B1B", "#F7F4EA", "#FF5A4F")][v]
    words = []
    for w, _ in words_of(s): words.append(w)
    hotw = set(accent_of(s).lower().split()); cols = max([8] + [len(w) for w in words]); rows = [""]; flags = [[]]
    for w in words:
        h = w.lower().strip(".,!?") in hotw
        add = (" " if rows[-1] else "") + w
        if len(rows[-1]) + len(add) > cols: rows.append(""); flags.append([]); add = w
        rows[-1] += add; flags[-1] += [h] * len(add)
    tw = (BW - (cols - 1) * 8) // cols; cap = 1110 - (240 if s.get("small") else 0)
    th = min(int(tw * 1.5), (cap - 12 * len(rows)) // len(rows)); out = ""
    for row, fl in zip(rows, flags):
        out += "<div class='rw'>" + "".join("<b style='color:%s'>%s</b>" % (hot if k < len(fl) and fl[k] else on, esc(row[k]) if k < len(row) else "") for k in range(cols)) + "</div>"
    css = """.card{background:%s}.q{display:flex;flex-direction:column;justify-content:center;height:100%%;gap:12px}.rw{display:flex;gap:8px}
    .rw b{width:%dpx;height:%dpx;border-radius:9px;background:linear-gradient(%s 49.2%%,#000 49.2%% 50.8%%,%s 50.8%%);box-shadow:0 5px 8px rgba(0,0,0,.5),inset 0 2px 0 rgba(255,255,255,.14);display:flex;align-items:center;justify-content:center;font-family:bebas;font-weight:400;font-size:%dpx;line-height:1;padding-top:.08em;text-transform:uppercase}
    .sm{font-family:inter7;font-size:48px;line-height:1.28;color:%s;margin-top:30px}""" % (bg, tw, th, tile, tile, min(int(th * .86), int(tw * 1.75)), "#1B1B1B")
    sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    px = min(int(th * .86), int(tw * 1.75))
    return css, box("<div class='q' data-px='%d'>%s%s</div>" % (px, out, sm), h=1140) + by(X, 1462, "#1B1B1B", "opacity:.55")

def stickies(s, i, n, v, r):
    wall = [("#C99A61", noise(.55, .9, 5)), ("#E8E6E1", noise(.9, .12, 5)), ("#24506B", noise(.9, .3, 5))][v]
    pal = [["#FFE75E", "#FF9EC4", "#8FE0F5", "#B9F28A", "#FFB65C"], ["#FF6F91", "#FFD84A", "#5FD3BC", "#FF9A5A", "#9BB7FF"], ["#FFE75E", "#FFE75E", "#FFC94D", "#FFF2A0", "#FFE75E"]][v][:]
    r.shuffle(pal)
    ls = reflow(s, 690, (900 if s.get('small') else 1130), 0.66, 1.5, 4); k = len(ls) + (1 if s.get("small") else 0); ch = 1150 // max(k, 2); out = ""; ch = min(ch, 380); hgt = ch + 40; y0 = Y - 10 + (1170 - ch * k) // 2
    for q in range(k):
        isl = q < len(ls); t = mk(ls[q]) if isl else small_of(s); hot = isl and "*" in ls[q]
        w = 760 if isl else 700; x = X + (0 if (q + i) % 2 else BW - w) + r.randint(-14, 14)
        out += "<div class='sk' style='left:%dpx;top:%dpx;width:%dpx;height:%dpx;background:linear-gradient(170deg,%s,%s);transform:rotate(%.1fdeg);z-index:%d'>%s</div>" % (
            x, y0 + q * ch, w, hgt, pal[q % 5], pal[q % 5] + "E6", r.choice([-1, 1]) * r.uniform(1.4, 4.2), q + 1,
            fit("<div class='%s'>%s</div>" % ("one" if isl else "sml", t), 250 if isl else 64, w - 70, ch - 66, "display:flex;align-items:center;justify-content:center"))
    css = """.card{background:%s}.card:before{content:'';position:absolute;inset:0;background:%s}
    .sk{position:absolute;padding:34px 35px 26px;box-shadow:0 26px 30px -10px rgba(0,0,0,.42)}.sk:before{content:'';position:absolute;left:0;right:0;top:0;height:44px;background:rgba(0,0,0,.05)}
    .one{font-family:marker;white-space:nowrap;line-height:1;color:#1c1a17}.sml{font-family:marker;line-height:1.16;color:#1c1a17;text-align:center}
    em{font-style:normal;color:#C4161C;border-bottom:.07em solid #C4161C}""" % wall
    return css, out + by(X, 1488, "#fff" if v != 1 else "#333", "opacity:.8")

def swiss(s, i, n, v, r):
    bg, shape, ink, hot = [("#E4002B", "#F7F4EC", "#111", "#F7F4EC"), ("#F4EFE3", "#6F9BFF", "#111", "#6F9BFF"), ("#FFC9DE", "#E8372B", "#1A1030", "#E8372B")][v]
    shapes = [
        "<div style='position:absolute;left:-330px;top:900px;width:1300px;height:1300px;border-radius:50%%;background:%s'></div>",
        "<div style='position:absolute;left:480px;top:-300px;width:420px;height:2600px;background:%s;transform:rotate(24deg)'></div>",
        "<div style='position:absolute;left:540px;top:0;width:540px;height:960px;background:%s;border-radius:0 0 0 540px'></div>",
        "<div style='position:absolute;left:0;top:1180px;width:1080px;height:740px;background:%s;clip-path:polygon(0 60%%,100%% 0,100%% 100%%,0 100%%)'></div>"]
    word = esc(accent_of(s)).upper()
    ls = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 846, (740 if s.get('small') else 1100), 0.58, 0.96, 6)); sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s}.gh{position:absolute;left:1070px;top:40px;transform-origin:0 0;transform:rotate(90deg);width:1840px;font-family:anton;line-height:.82;color:%s;white-space:nowrap}
    .in{font-family:inter9;letter-spacing:-.055em;line-height:.96;color:%s}.in>div:not(.sm){white-space:nowrap}em{font-style:normal;%s}
    .sm{font-family:inter7;letter-spacing:-.02em;font-size:.36em;line-height:1.25;margin-top:.8em}""" % (bg, "rgba(0,0,0,.0)", ink, "text-decoration:underline;text-decoration-thickness:.09em;text-underline-offset:.1em")
    return css, shapes[(i + v) % 4] % shape + box(fit(ls + sm, 290, BW, 1100, "display:flex;align-items:%s" % ["flex-start", "center", "flex-end"][i % 3])) + by(X, 1462, ink)

def led(s, i, n, v, r):
    c, c2, fr = [("#FFB000", "#FF3B1F", "#2B2E33"), ("#39FF88", "#F7FF5A", "#12281C"), ("#FF4A3D", "#FFFFFF", "#7A1218")][v]
    ls = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 830, (740 if s.get('small') else 1080), 0.42, 0.86, 6)); sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:linear-gradient(#0d1117,#1b2430)}.lt{position:absolute;top:60px;width:150px;height:110px;border-radius:12px;background:#fff;box-shadow:0 0 120px 60px rgba(220,235,255,.55)}
    .fr{position:absolute;left:34px;top:250px;width:1000px;height:1290px;background:%s;border-radius:22px;box-shadow:0 30px 60px #000,inset 0 0 0 6px rgba(255,255,255,.14)}
    .sc{position:absolute;left:68px;top:284px;width:932px;height:1222px;background:#070707;overflow:hidden}
    .in{font-family:vt;text-transform:uppercase;line-height:.86;color:%s;text-shadow:0 0 .12em %s}.in>div:not(.sm){white-space:nowrap}em{font-style:normal;color:%s;text-shadow:0 0 .12em %s}
    .sm{font-size:.46em;line-height:.98;margin-top:.7em}
    .dt{position:absolute;inset:0;background:radial-gradient(circle,transparent 3.6px,rgba(7,7,7,.86) 5px) 0 0/10px 10px}""" % (fr, c, c, c2, c2)
    return css, "<div class='lt' style='left:150px'></div><div class='lt' style='left:465px'></div><div class='lt' style='left:780px'></div><div class='fr'></div><div class='sc'><div style='position:absolute;left:36px;top:40px'>%s</div><div class='dt'></div></div>" % \
        fit(ls + sm, 480, 830, 1080, "display:flex;align-items:center") + by(X + 20, 1450, c, "opacity:.8")

def _brick(a, b, c):
    return svg("<rect width='240' height='120' fill='%s'/><rect x='4' y='4' width='232' height='52' rx='3' fill='%s'/><rect x='-116' y='64' width='232' height='52' rx='3' fill='%s'/><rect x='124' y='64' width='232' height='52' rx='3' fill='%s'/>" % (a, b, c, b), 240, 120)

def neon(s, i, n, v, r, cross=False):
    a, b = [("#FF3D81", "#35E0FF"), ("#FFB02E", "#FF4B3A"), ("#4DFFB0", "#C77DFF")][v]
    ls = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 800, (740 if s.get('small') else 1000) - (300 if cross else 0), .55, 1.08, 6)); sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    glow = lambda c, k=1: "0 0 .03em #fff,0 0 .1em %s,0 0 .26em %s,0 0 .6em %s" % (c, c, c)
    css = """.card{background:%s}.card:before{content:'';position:absolute;inset:0;background:radial-gradient(ellipse at 45%% 47%%,%s33,rgba(0,0,0,.72) 68%%)}
    .in{font-family:neon;line-height:1.08;color:#FFF6FA;text-align:center;text-shadow:%s}.in>div:not(.sm){white-space:nowrap}em{font-style:normal;color:#F4FFFF;text-shadow:%s}
    .sm{font-size:.42em;line-height:1.3;margin-top:.8em;text-shadow:0 0 .3em %s}
    .tube{position:absolute;border:12px solid #fff;border-radius:60px;box-shadow:0 0 20px %s,0 0 60px %s,inset 0 0 20px %s,inset 0 0 50px %s;opacity:.93}
    .cb{position:absolute;width:5px;background:#0a0a0a}
    .cv,.ch2{position:absolute;background:#fff;border-radius:12px;box-shadow:0 0 24px %s,0 0 70px %s}""" % (
        _brick("#120b0d", "#2c1b1e", "#33201f"), a, glow(a), glow(b), a, b, b, b, b, b, b)
    top = "<div class='tube' style='left:56px;top:%dpx;width:%dpx;height:%dpx'></div><div class='cb' style='left:300px;top:0;height:240px'></div><div class='cb' style='left:700px;top:0;height:240px'></div>" % (240, 896, 1290)
    y, h = 330, 1080
    if cross:
        top = "<div class='cv' style='left:519px;top:150px;width:18px;height:440px'></div><div class='ch2' style='left:398px;top:290px;width:260px;height:18px'></div>"; y, h = 650, 790
    return css, top + box(fit(ls + sm, 280, 800, h, "display:flex;align-items:center;justify-content:center"), x=107, y=y, w=800, h=h) + by(X + 325, 1478 if not cross else 1462, "#fff", "opacity:.6")

def comic(s, i, n, v, r):
    bg, dot, burst, hot = [("#FFDD00", "#F2542D", "#fff", "#E5191F"), ("#19B5FE", "#0A5FB8", "#FFF04A", "#E5191F"), ("#FF5DA2", "#B0186B", "#fff", "#1B3FD6")][v]
    import math
    pts = []; N = 26; cx, cy = 507, 880
    for k in range(N * 2):
        ang = math.pi * k / N; R = 1 if k % 2 == 0 else .83
        R *= r.uniform(.96, 1.05); pts.append("%.0f,%.0f" % (cx + 560 * R * math.cos(ang), cy + 720 * R * math.sin(ang)))
    rays = "".join("<path d='M%d %d L%.0f %.0f L%.0f %.0f Z' fill='%s'/>" % (cx, cy, cx + 1900 * math.cos(q * math.pi / 12), cy + 1900 * math.sin(q * math.pi / 12), cx + 1900 * math.cos((q + .5) * math.pi / 12), cy + 1900 * math.sin((q + .5) * math.pi / 12), dot) for q in range(24))
    ls = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 700, (560 if s.get('small') else 820), 0.47, 1.05, 6)); sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s}.d{position:absolute;inset:0;background:radial-gradient(circle,%s 30%%,transparent 33%%) 0 0/34px 34px;-webkit-mask:linear-gradient(200deg,#000,transparent 60%%)}
    .in{font-family:bangers;text-align:center;line-height:1.02;letter-spacing:.02em;color:#111;transform:rotate(%ddeg)}.in>div:not(.sm){white-space:nowrap}
    em{font-style:normal;color:%s;-webkit-text-stroke:.035em #111;paint-order:stroke fill;font-size:1.16em;text-shadow:.045em .05em 0 #111}
    .sm{font-size:.42em;line-height:1.2;margin-top:.5em}""" % (bg, dot, [-4, 3, -2][i % 3], hot)
    art = "<svg style='position:absolute;inset:0' width='1080' height='1920'>%s<polygon points='%s' fill='#111' transform='translate(16,20)'/><polygon points='%s' fill='%s' stroke='#111' stroke-width='14' stroke-linejoin='round'/></svg>" % (rays if (i + v) % 2 == 0 else "", " ".join(pts), " ".join(pts), burst)
    return css, "<div class='d'></div>" + art + box(fit(ls + sm, 330, 700, 860, "display:flex;align-items:center;justify-content:center"), x=157, y=450, w=700, h=860) + by(X, 1470, "#111", "background:#fff;padding:5px 12px;border:4px solid #111")

def roadsign(s, i, n, v, r):
    panel, ink, sky = [("#00704A", "#fff", "linear-gradient(#5FB4E8,#CDE9F5 62%)"), ("#F58220", "#111", "linear-gradient(#F9C27B,#FBE7C6 62%)"), ("#0B4EA2", "#fff", "linear-gradient(#2B1B4E,#E0637A 45%,#F9B26B 64%)")][v]
    ls = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 820, (480 if s.get('small') else 740), 0.57, 1.08, 5)); sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s}.pn{position:absolute;left:40px;top:300px;width:940px;height:960px;border-radius:52px;background:%s;box-shadow:inset 0 0 0 10px %s,inset 0 0 0 26px %s,0 22px 40px rgba(0,0,0,.35)}
    .po{position:absolute;width:44px;top:240px;height:1290px;background:linear-gradient(90deg,#7c8288,#d6dade 40%%,#6c7278)}
    .in{font-family:overpass;line-height:1.08;letter-spacing:-.03em;color:%s}.in>div:not(.sm){white-space:nowrap}
    em{font-style:normal;%s}.sm{font-size:.42em;line-height:1.22;letter-spacing:-.01em;margin-top:.7em}""" % (
        sky, panel, panel, ink, ink, "background:#FFD100;color:#111;padding:0 .14em;border-radius:.12em" if ink == "#fff" else "background:#111;color:#F58220;padding:0 .14em;border-radius:.12em")
    road = "<svg style='position:absolute;left:0;top:1300px' width='1080' height='620'><path d='M0 200Q300 90 560 170T1080 130V620H0Z' fill='%s'/><path d='M500 160 580 160 1040 620 40 620Z' fill='#3A3D42'/><path d='M536 180h8l6 60h-20zM528 280h24l8 90h-40zM514 420h52l16 200h-84z' fill='#FFD100'/></svg>" % ["#5C8F4E", "#B98B4F", "#2A2340"][v]
    arrow = "<svg style='position:absolute;left:%dpx;top:1130px' width='90' height='90' viewBox='0 0 90 90'><path d='M45 84V20M45 14 18 44M45 14l27 30' stroke='%s' stroke-width='15' fill='none' stroke-linecap='round'/></svg>" % (820, ink)
    return css, road + "<div class='po' style='left:180px'></div><div class='po' style='left:800px'></div><div class='pn'></div>" + arrow + \
        box(fit(ls + sm, 220, 820, 760, "display:flex;align-items:center"), x=100, y=350, w=820, h=760) + by(102, 1166, ink, "opacity:.85")

def chalk(s, i, n, v, r):
    bd, fr = [("#24473A", "#A9743F"), ("#1D1F22", "#C79A62"), ("#1C3553", "#6B4426")][v]
    ls = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 846, (680 if s.get('small') else 1000), 0.52, 1.0, 6)); sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    def x(a, b): return "<path d='M%d %dl46 50M%d %dl-46 50'/>" % (a, b, a + 46, b)
    def o(a, b): return "<circle cx='%d' cy='%d' r='28'/>" % (a, b)
    play = [x(120, 120) + x(280, 96) + o(470, 150) + o(640, 120) + "<path d='M340 150C420 280 600 260 820 110M820 110l-46 4M820 110l-22 42'/>" + x(860, 190),
            o(140, 140) + o(300, 200) + x(520, 100) + x(720, 160) + "<path d='M170 160C260 40 420 40 500 110' stroke-dasharray='22 18'/><path d='M760 210c80 60 120 0 150-90M910 120l-34 24M910 120l12 40'/>",
            o(480, 150) + x(200, 110) + x(740, 110) + "<path d='M250 170C330 240 400 220 444 172M740 170C660 240 580 220 518 172'/>"][i % 3]
    low = [x(150, 1610) + o(420, 1650) + "<path d='M460 1650h330M790 1650l-34-24M790 1650l-34 24'/>", o(240, 1660) + x(560, 1620) + x(800, 1650), "<path d='M120 1660C300 1560 420 1760 600 1650S860 1600 930 1660' stroke-dasharray='24 18'/>"][i % 3]
    css = """.card{background:%s}.card:before{content:'';position:absolute;inset:0;background:%s,radial-gradient(ellipse at 60%% 30%%,rgba(255,255,255,.16),transparent 60%%)}
    .f{position:absolute;inset:0;border:34px solid %s;box-shadow:inset 0 0 40px rgba(0,0,0,.6)}
    svg.p{position:absolute;inset:0;stroke:#F3EFE2;stroke-width:9;fill:none;stroke-linecap:round;opacity:.72;filter:url(#rough)}
    .in{font-family:sketch;line-height:1.0;color:#F6F2E6}.in>div:not(.sm){white-space:nowrap}em{font-style:normal;color:#FFD84F}
    .sm{font-family:gochi;font-size:.5em;line-height:1.12;margin-top:.55em}""" % (bd, noise(.011, .13, 21 + i, dark=False), fr)
    return css, "<svg class='p' width='1080' height='1920'>%s%s</svg><div class='f'></div>" % (play, low) + \
        box(fit(ls + sm, 320, BW, 1040, "display:flex;align-items:center"), y=340, h=1040) + by(X, 1462, "#F6F2E6", "opacity:.6")

def torn(s, i, n, v, r):
    cols, bgc = [(["#F4EBDD", "#E4572E", "#F4EBDD", "#F3A712", "#F4EBDD"], "#1E2A33"), (["#111", "#F7F4EC", "#111", "#F7F4EC", "#111"], "#E33B2E"), (["#FFF", "#2E9E8F", "#FFF", "#F2B5C4", "#FFF"], "#6A3FA0")][v]
    ls = reflow(s, 826, (900 if s.get('small') else 1130), 0.46, 1.3, 5); k = len(ls) + (1 if s.get("small") else 0); step = min(330, 1120 // k); y0 = Y + (1130 - step * k) // 2; out = ""
    for q in range(k):
        isl = q < len(ls); c = cols[(q + i) % 5]; dark = c in ("#111", "#E4572E", "#2E9E8F"); hot = isl and "*" in ls[q]
        t = "<div class='l'>%s</div>" % mk(ls[q]) if isl else "<div class='sml'>%s</div>" % small_of(s)
        out += "<div class='sp' style='top:%dpx;height:%dpx;transform:rotate(%.1fdeg)'><div class='pp' style='background:%s;filter:url(#tear%d) drop-shadow(0 12px 12px rgba(0,0,0,.45))'></div><div style='position:absolute;left:154px;top:18px;color:%s'>%s</div></div>" % (
            y0 + q * step, step + 14, r.uniform(-2.6, 2.6), c, q % 3, "#fff" if dark else "#141414",
            fit(t, 270 if isl else 60, 826, step - 26, "display:flex;align-items:center;justify-content:%s" % ["flex-start", "center", "flex-end"][(q + i) % 3]))
    css = """.card{background:%s}.card:before{content:'';position:absolute;inset:0;background:radial-gradient(circle,rgba(255,255,255,.17) 28%%,transparent 31%%) 0 0/26px 26px}
    .sp{position:absolute;left:-60px;width:1200px}.pp{position:absolute;inset:0}
    .l{font-family:anton;text-transform:uppercase;white-space:nowrap;line-height:1.12}.sml{font-family:inter7;line-height:1.25}
    em{font-style:normal;text-decoration:underline;text-decoration-thickness:.06em;text-underline-offset:.08em}""" % bgc
    return css, out + by(X, 1492, "#fff", "opacity:.85;transform:translateY(-14px)")

def vhs(s, i, n, v, r):
    bg = ["linear-gradient(#1717C9,#0F0FA8)", "linear-gradient(#0c0c0f,#23232b)", "linear-gradient(#8A0F5C,#3A0B5E)"][v]
    ls = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 846, (720 if s.get('small') else 1040), 0.42, 0.88, 6)); sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s}.card:after{content:'';position:absolute;inset:0;background:repeating-linear-gradient(rgba(0,0,0,.20) 0 4px,transparent 4px 9px)}
    .in{font-family:vt;text-transform:uppercase;line-height:.88;color:#fff;text-shadow:-.028em 0 0 rgba(255,0,80,.85),.028em 0 0 rgba(0,240,255,.85)}.in>div:not(.sm){white-space:nowrap}
    em{font-style:normal;background:#fff;color:%s;text-shadow:none;padding:0 .08em}.sm{font-size:.46em;line-height:1;margin-top:.7em}
    .hud{position:absolute;font-family:vt;font-size:92px;line-height:1;color:#fff;text-shadow:-3px 0 0 rgba(255,0,80,.8),3px 0 0 rgba(0,240,255,.8)}
    .tr{position:absolute;left:0;width:100%%;background:repeating-linear-gradient(90deg,rgba(255,255,255,.75) 0 40px,transparent 40px 58px,rgba(255,255,255,.4) 58px 150px,transparent 150px 190px)}""" % (bg, ["#1212B0", "#111", "#6A0E5D"][v])
    tr = "".join("<div class='tr' style='top:%dpx;height:%dpx;opacity:%.2f;transform:translateX(%dpx)'></div>" % (1560 + k * 26 + r.randint(0, 10), r.randint(4, 14), r.uniform(.25, .8), r.randint(-60, 60)) for k in range(9))
    hud = "<div class='hud' style='left:84px;top:180px'>PLAY ►</div><div class='hud' style='right:150px;top:180px'>0:%02d:%02d</div>" % (i * 3 % 60, r.randint(10, 59))
    return css, tr + hud + box(fit(ls + sm, 420, BW, 1080, "display:flex;align-items:center"), y=330, h=1080) + by(X, 1462, "#fff", "opacity:.7")

def churchsign(s, i, n, v, r):
    sky, brick = [("linear-gradient(#F3B36B,#F9DDB0 55%,#E9C79A)", ("#6d3a2c", "#9a5440", "#8b4937")), ("linear-gradient(#1A2350,#6C4A86 50%,#F0986F 75%)", ("#4b4a52", "#74727d", "#686672")), ("linear-gradient(#7CC4E8,#DCF1F7 65%)", ("#8b7d6b", "#c2b29b", "#b5a48c"))][v]
    css = LB_CSS + """.card{background:%s}.br{position:absolute;left:24px;top:470px;width:1000px;height:1190px;background:%s;box-shadow:0 26px 40px rgba(0,0,0,.4)}
    .pn{position:absolute;left:84px;top:530px;width:860px;height:900px;background:radial-gradient(ellipse at center,#fffef8,#efe9d6);box-shadow:inset 0 0 0 14px #3b3a38,inset 0 0 50px rgba(0,0,0,.25)}
    .cv,.ch2{position:absolute;background:%s;box-shadow:0 8px 14px rgba(0,0,0,.3)}.gr{position:absolute;left:-60px;top:1620px;width:1200px;height:400px;background:%s;border-radius:50%% 50%% 0 0/12%% 12%% 0 0}""" % (
        sky, _brick(*brick), ["#FDF8EC", "#FDF8EC", "#3b2a20"][v], ["#6E8B3D", "#26352E", "#5C9A45"][v])
    return css, "<div class='cv' style='left:502px;top:130px;width:44px;height:350px'></div><div class='ch2' style='left:404px;top:220px;width:240px;height:44px'></div><div class='br'></div><div class='gr'></div><div class='pn'></div>" + \
        box(_letterboard(s, 790, 830, 330), x=119, y=565, w=790, h=830) + by(X + 325, 1458, "#fff")

def stained(s, i, n, v, r):
    pal = [["#8E1B2B", "#C8452F", "#E9A23B", "#1F5C7A", "#2E8B77", "#5B2A6E", "#D9C36A"], ["#0E3A66", "#1E6E9E", "#57B0C9", "#E6B84C", "#7A2E5D", "#2B8A6E", "#C94F3D"], ["#6B2D73", "#A8437C", "#E2725B", "#F0B84A", "#2F6F73", "#24406E", "#8FB95A"]][v]
    import math
    p = ""; cx, cy = 540, 470; rings = [0, 260, 520, 860, 1300, 1900]; N = 18
    for a in range(len(rings) - 1):
        for k in range(N):
            off = .5 * (a % 2)
            t0, t1 = 2 * math.pi * (k + off) / N, 2 * math.pi * (k + 1 + off) / N
            q = [(rings[a], t0), (rings[a + 1], t0), (rings[a + 1], t1), (rings[a], t1)]
            p += "<polygon points='%s' fill='%s' opacity='%.2f'/>" % (" ".join("%.0f,%.0f" % (cx + R * math.cos(t), cy + R * math.sin(t)) for R, t in q), r.choice(pal), r.uniform(.78, 1))
    cross = "<path d='M495 110h90v230h190v90H585v330h-90V430H305v-90h190z' fill='#FFF3CF' stroke='#17130F' stroke-width='14'/>"
    ls = "".join("<div>%s</div>" % mk(l) for l in reflow(s, 830, (400 if s.get('small') else 590), .48, 1.04, 4)); sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:#17130F}.gl{position:absolute;inset:0;background:radial-gradient(circle at 50%% 24%%,rgba(255,240,190,.55),transparent 50%%)}
    .pn{position:absolute;left:44px;top:800px;width:930px;height:720px;background:#17130F;box-shadow:inset 0 0 0 8px #17130F,inset 0 0 0 13px #E9C46A}
    .in{font-family:dmserif;line-height:1.04;color:#FBF3DF;text-align:center}.in>div:not(.sm){white-space:nowrap}em{font-style:normal;color:#F2C14E}.sm{font-family:inter5;font-size:.4em;line-height:1.32;margin-top:.8em}"""
    css = css.replace("%%", "%")
    return css, "<svg style='position:absolute;inset:0' width='1080' height='1920'><g stroke='#17130F' stroke-width='11'>%s</g>%s</svg><div class='gl'></div><div class='pn'></div>" % (p, cross) + \
        box(fit(ls + sm, 200, 830, 590, "display:flex;align-items:center;justify-content:center"), x=94, y=840, w=830, h=590) + by(X + 325, 1456, "#E9C46A")

def neoncross(s, i, n, v, r): return neon(s, i, n, v, r, cross=True)

# ---------------------------------------------------------------- trend scenes (2026-12-25)
# Justin: "Everyday search the explore or discover pages and see what styles are getting the most
# traction/engagement and let's use those or create similar." These are our own drawings of slideshow
# FORMATS that were measured as working; none copies a real post. Optional slide keys they understand:
#   "vs":   ["the weak / loud / excuse line", "the strong / quiet / answer line"]   splitlines, versus
#   "rows": [["Sign", "..."], ["Cost", "..."], ["Fix", "..."]]                      cheatsheet
def _vs(s):
    if s.get("vs"): return s["vs"]
    ls = lines_of(s); k = max(1, len(ls) // 2); return [" ".join(ls[:k]), " ".join(ls[k:])] if len(ls) > 1 else None
def _glow(r, cols, n=26, seed=1):
    """An out-of-focus night view: soft discs of light on a dark ground."""
    out = "".join("<circle cx='%d' cy='%d' r='%d' fill='%s' opacity='%.2f'/>" % (r.randint(-40, 1120), r.randint(-40, 1960), r.randint(34, 150), r.choice(cols), r.uniform(.10, .42)) for _ in range(n))
    return svg("<filter id='b' x='-20%%' y='-20%%' width='140%%' height='140%%'><feGaussianBlur stdDeviation='9'/></filter><g filter='url(#b)'>%s</g>" % out, W, H)

def essay(s, i, n, v, r):
    """Plain book page, one line highlighted. No page numbers: slides never carry them."""
    paper, ink, hi = [("#FBFAF6", "#161513", "#FFE45C"), ("#F1E7D3", "#2A1F14", "#F7B267"), ("#FFFFFF", "#101418", "#B8F0C8")][v]
    ls = reflow(s, 800, 760 if s.get("small") else 960, .5, 1.2, 6)
    sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s}.card:before{content:'';position:absolute;left:0;top:0;bottom:0;width:90px;background:linear-gradient(90deg,rgba(0,0,0,.20),transparent)}
    .rh{position:absolute;left:%dpx;top:300px;width:846px;color:%s;opacity:.5;border-top:4px solid}
    .in{font-family:dmserif;letter-spacing:-.012em;line-height:1.16;color:%s}.in>div:not(.sm){white-space:nowrap}
    em{font-style:normal;background:linear-gradient(transparent 14%%,%s 14%%,%s 90%%,transparent 90%%);padding:0 .1em;margin:0 -.1em}
    .sm{font-family:dmserif;letter-spacing:0;line-height:1.34;opacity:.82}""" % (paper, X, ink, ink, hi, hi)
    return css, "<div class='rh'></div>" + box(fit("".join("<div>%s</div>" % mk(l) for l in ls) + sm, 190, BW, 1000, "display:flex;align-items:center"), y=420, h=1000) + by(X, 1462, ink, "opacity:.6")

def moody(s, i, n, v, r):
    """Quiet habit list: an out-of-focus night, one calm line in a soft white label."""
    bg, cols = [("linear-gradient(#0B1220,#1B2433)", ["#FFB65C", "#FF8A4C", "#7FB3FF"]), ("linear-gradient(#170E0B,#3A1E12)", ["#FFC36B", "#FF7A3D", "#FFE2A8"]), ("linear-gradient(#07140F,#16302A)", ["#9BE7C4", "#F4D58D", "#5FB3A1"])][v]
    ls = reflow(s, 760, 520 if s.get("small") else 700, .56, 1.5, 5)
    sm = "<div class='smw'><span>%s</span></div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s,%s}.card:after{content:'';position:absolute;inset:0;background:%s;opacity:.5}
    .in{position:relative;z-index:3;font-family:inter7;letter-spacing:-.035em;line-height:1.14;display:flex;flex-direction:column;align-items:center}
    .l{background:#fff;color:#131313;white-space:nowrap;padding:.14em .38em .18em;border-radius:.24em;margin-top:-.06em}
    em{font-style:normal;color:#C2410C}.smw{margin-top:1.1em;font-size:.5em;line-height:1.35;color:#fff;text-align:center;text-shadow:0 2px 14px rgba(0,0,0,.7)}""" % (_glow(r, cols), bg, noise(.8, .22, 4))
    return css, box(fit("".join("<div class='l'>%s</div>" % mk(l) for l in ls) + sm, 150, BW, 960, "display:flex;align-items:center;justify-content:center"), y=390, h=960, css="z-index:3") + by(X, 1455, "#fff", "opacity:.8")

def notes(s, i, n, v, r):
    """Exact words to copy: a phone note with a copy button."""
    bg, card, ink, hot = [("#E9E7E1", "#FFFFFF", "#17171A", "#D97706"), ("#101114", "#1D1F24", "#F4F2EC", "#FFC845"), ("#CFE3F5", "#FFFFFF", "#0F1B2A", "#1D5FD1")][v]
    ls = reflow(s, 740, 620 if s.get("small") else 800, .54, 1.16, 6)
    sm = "<div class='sm'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.card{background:%s}.nc{position:absolute;left:%dpx;top:300px;width:846px;height:1110px;background:%s;border-radius:54px;box-shadow:0 40px 80px rgba(0,0,0,.24)}
    .tp{position:absolute;left:46px;right:46px;top:38px;display:flex;justify-content:space-between;align-items:center;font-family:inter7;font-size:40px;color:%s}
    .cp{border:4px solid;border-radius:40px;padding:12px 32px;font-size:34px}
    .in{font-family:inter7;letter-spacing:-.035em;line-height:1.14;color:%s}.in>div:not(.sm){white-space:nowrap}em{font-style:normal;color:%s}.sm{font-family:inter5;letter-spacing:-.5px;line-height:1.3;opacity:.8}""" % (bg, X, card, hot, ink, hot)
    return css, "<div class='nc'><div class='tp'><span>&lsaquo; Notes</span><span class='cp'>Copy</span></div></div>" + box(fit("".join("<div>%s</div>" % mk(l) for l in ls) + sm, 170, 750, 900, "display:flex;align-items:center"), x=X + 48, y=450, w=750, h=900) + by(X + 48, 1448, "#fff" if v == 1 else "#17171A", "opacity:.6")

def splitlines(s, i, n, v, r):
    """Two stacked frames: the excuse on top, the quiet answer underneath."""
    pair = _vs(s)
    if not pair: return moody(s, i, n, v, r)
    a, b = [("linear-gradient(160deg,#6E7B8A,#39424F)", "linear-gradient(200deg,#C98B4B,#5A2E17)"), ("linear-gradient(160deg,#8C6F6A,#43302F)", "linear-gradient(200deg,#6E9C8B,#20413A)"), ("linear-gradient(160deg,#5B5F77,#24273A)", "linear-gradient(200deg,#E3B97A,#8A5B2B)")][v]
    f = lambda t, x: fit("<div class='t'>%s</div>" % mk(t), x, 760, 330, "display:flex;align-items:center;justify-content:center")
    sm = "<div class='sq'>%s</div>" % small_of(s) if s.get("small") else ""
    css = """.h{position:absolute;left:0;width:1080px;height:960px}.h:before{content:'';position:absolute;inset:0;background:%s}
    .t{text-wrap:balance;font-family:inter5;letter-spacing:-.03em;line-height:1.2;color:#fff;text-align:center;text-shadow:0 3px 22px rgba(0,0,0,.45)}em{font-style:normal;font-family:inter7;border-bottom:.05em solid}
    .sq{position:absolute;left:150px;width:780px;top:1330px;font-family:inter7;font-size:44px;line-height:1.3;color:#fff;text-align:center;text-wrap:balance}.ln{position:absolute;left:0;top:954px;width:1080px;height:12px;background:#fff}""" % noise(.85, .3, 6)
    return css, "<div class='h' style='top:0;background:%s,%s'></div><div class='h' style='top:960px;background:%s,%s'></div><div class='ln'></div>" % (
        _glow(r, ["#fff", "#CBD5E1"], 9), a, _glow(r, ["#FFD9A0", "#fff"], 9), b) + box(f(pair[0], 104), x=160, y=520, w=760, h=330) + box(f(pair[1], 104), x=160, y=1000, w=760, h=310) + sm + by(374, 1462, "#fff", "opacity:.85")

def versus(s, i, n, v, r):
    """Weak version, better version: judged at a glance."""
    pair = _vs(s)
    if not pair or (i == 0 and not s.get("vs")): return notes(s, i, n, v, r)
    bg, c1, c2, ink = [("#F3F0E8", "#FFFFFF", "#141414", "#141414"), ("#14213D", "#22335C", "#FCA311", "#fff"), ("#FFD9CF", "#FFFFFF", "#0E4D3A", "#141414")][v]
    k2 = "#141414" if v == 1 else "#fff"
    def c(t, y, h, bgc, col, mark, mc, cut):
        return "<div class='cd' style='top:%dpx;height:%dpx;background:%s;color:%s'><span class='mk' style='background:%s'>%s</span>%s</div>" % (y, h, bgc, col, mc, mark,
            "<div style='position:absolute;left:52px;top:130px'>" + fit("<div class='t%s'>%s</div>" % (" cut" if cut else "", mk(t)), 118, 742, h - 178, "display:flex;align-items:center") + "</div>")
    sm = "<div class='sq' style='color:%s'>%s</div>" % ("#fff" if v == 1 else "#141414", small_of(s)) if s.get("small") else ""
    h = 480 if s.get("small") else 550
    css = """.card{background:%s}.cd{position:absolute;left:%dpx;width:846px;border-radius:44px;box-shadow:0 26px 50px rgba(0,0,0,.16)}
    .mk{position:absolute;left:44px;top:36px;width:80px;height:80px;border-radius:50%%;color:#fff;font-family:inter9;font-size:50px;line-height:78px;text-align:center}
    .t{font-family:inter9;letter-spacing:-.045em;line-height:1.08}.cut{opacity:.62;text-decoration:line-through;text-decoration-thickness:.07em;text-decoration-color:#D62828}em{font-style:normal}
    .sq{position:absolute;left:%dpx;width:846px;top:1330px;font-family:inter7;font-size:44px;line-height:1.3}""" % (bg, X, X)
    return css, c(pair[0], 296, h, c1, ink, "&times;", "#D62828", True) + c(pair[1], 296 + h + 30, h, c2, k2, "&#10003;", "#2A9D5C", False) + sm + by(X, 1464, ink, "opacity:.6")

def cheatsheet(s, i, n, v, r):
    """The same three-part box on every slide: made to screenshot and keep."""
    if not s.get("rows"): return essay(s, i, n, v, r)
    bg, hd, hc, cell, ink = [("#FFFFFF", "#111", "#fff", "#F2F1EC", "#111"), ("#0F1E17", "#D8F26E", "#0F1E17", "#1C3228", "#F3F7EE"), ("#FFF3E4", "#B3261E", "#fff", "#FFFFFF", "#24130F")][v]
    k = len(s["rows"]); rh = (960 - 26 * (k - 1)) // k
    rows = "".join("<div class='rw' style='top:%dpx;height:%dpx'><b>%s</b><div style='position:absolute;left:40px;top:92px'>%s</div></div>" % (
        520 + q * (rh + 26) - 30, rh - 14, esc(a), fit("<div class='t'>%s</div>" % mk(b), 76, 766, rh - 130, "display:flex;align-items:center")) for q, (a, b) in enumerate(s["rows"]))
    css = """.card{background:%s}.hd{position:absolute;left:%dpx;top:290px;width:846px;height:176px;background:%s;color:%s;border-radius:26px}
    .hd .in{font-family:inter9;letter-spacing:-.045em;line-height:1.05}.rw{position:absolute;left:%dpx;width:846px;background:%s;color:%s;border-radius:26px}
    .rw b{position:absolute;left:40px;top:30px;font-family:inter9;font-size:38px;letter-spacing:.02em;color:%s}.t{font-family:inter7;letter-spacing:-.03em;line-height:1.16}em{font-style:normal;text-decoration:underline;text-underline-offset:.12em}""" % (bg, X, hd, hc, X, cell, ink, hd if v != 0 else "#C2410C")
    return css, "<div class='hd'><div style='position:absolute;left:36px;top:14px'>%s</div></div>" % fit("<div>%s</div>" % mk(" ".join(lines_of(s))), 96, 774, 148, "display:flex;align-items:center") + rows + by(X, 1464, ink, "opacity:.6")


SCENES = {f.__name__: f for f in (texts, receipt, ransom, fight, news, hazard, eyechart, lockscreen, marquee, flipboard,
                                  stickies, swiss, led, neon, comic, roadsign, chalk, torn, vhs, essay, moody, notes)}
# need "vs" or "rows" on the slides, so they only run when the day's trend scan asks for them (--want)
TREND = {f.__name__: f for f in (splitlines, versus, cheatsheet)}
WANT_REST = 6                                # a wanted scene may return sooner than REST, but never within 6 sets
SUNDAY = {f.__name__: f for f in (churchsign, stained, neoncross)}
VARIANTS = 3
SMALLPX = {"vhs": 72, "led": 72, "chalk": 68, "comic": 60, "marquee": 62, "churchsign": 62, "receipt": 46, "texts": 54}

# More scenes from trends, one file each in renderers/trend_scenes/ (SCENE = the function, UNTIL = last day a
# seasonal one may run, or None). They work with ordinary slides, so they join the normal rotation and can also
# be asked for with --want. A file that fails to load is skipped, so it can never stop the day's posts.
UNTIL = {}
def _load_trend_scenes():
    import importlib.util
    sys.modules.setdefault("scenes", sys.modules[__name__])
    for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "trend_scenes", "*.py"))):
        try:
            spec = importlib.util.spec_from_file_location("trend_" + os.path.basename(f)[:-3], f)
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); k = m.SCENE.__name__
            if k in SCENES or k in SUNDAY or k in TREND: raise ValueError("name already used")
            SCENES[k] = m.SCENE; UNTIL[k] = getattr(m, "UNTIL", None)
        except Exception as e: print("NOTE: trend scene %s skipped: %s" % (os.path.basename(f), e))
_load_trend_scenes()
ALL = dict(SCENES, **SUNDAY, **TREND)


# ---------------------------------------------------------------- choosing
def history(date):
    """Scene sets already used, newest first: (date, slot, scene, variant)."""
    out = []
    for g in sorted(glob.glob(os.path.join(HERE, "looks", "*.json")), reverse=True):
        d = os.path.basename(g)[:10]
        if d > date: continue
        try: used = json.load(open(g)).get("used", {})
        except Exception: continue
        for slot in ("IG-1", "TT-3", "TT-1"):
            sp = used.get(slot, {}).get("spec") or {}
            if sp.get("scene") in ALL: out.append((d, slot, sp["scene"], sp.get("variant", 0)))
    return out

def pick(slot, date, motif="none", rejected=(), hist=None, want=()):
    """The scene for a slot on a date, or None when every allowed scene has been rejected."""
    hist = history(date) if hist is None else hist
    over = {k for k, u in UNTIL.items() if u and date > u}                          # seasonal scenes past their last day
    want = [w for w in want if w not in over]
    pool = [sc for sc in (SUNDAY if motif == "cross" else SCENES) if sc not in over]
    want = [] if motif == "cross" else [w for w in want if w in SCENES or w in TREND]
    pool += [w for w in want if w not in pool]
    if not rejected:
        for d, s, sc, va in hist:
            if d == date and s == slot and sc in pool and (not want or sc in want): return {"scene": sc, "variant": va}      # a re-render keeps its scene
    past = [(d, s, sc, va) for d, s, sc, va in hist if not (d == date and s == slot)]
    recent = []
    for _, _, sc, _ in past:
        if sc in pool and sc not in recent: recent.append(sc)
    rest = set(recent[:min(REST, len(pool) - 1)])
    rnd = random.Random(int(hashlib.sha256(("%s|%s" % (date, slot)).encode()).hexdigest(), 16))
    order = [sc for sc in pool if sc not in recent]; rnd.shuffle(order)             # never used first
    order += [sc for sc in reversed(recent) if sc not in rest]                      # then longest rested
    if want:                                                                        # the trend scan's choice goes first
        just_ran = {sc for _, _, sc, _ in past[:WANT_REST]}
        first = [w for w in want if w not in just_ran]; order = first + [sc for sc in order if sc not in first and sc not in TREND]
    def variants(sc):
        used = [va for _, _, x, va in past if x == sc]
        vs = list(range(VARIANTS)); rnd.shuffle(vs)
        return sorted(vs, key=lambda va: -used.index(va) if va in used else -999)
    vmap = {sc: variants(sc) for sc in order}
    for sc in order[:len(first)] if want else []:                                   # every colour of a wanted scene before giving it up
        for va in vmap[sc]:
            if (sc, va) not in rejected: return {"scene": sc, "variant": va}
    for k in range(VARIANTS):
        for sc in order:
            if (sc, vmap[sc][k]) not in rejected: return {"scene": sc, "variant": vmap[sc][k]}
    return None

def label(sp): return "scene %s, colourway %d" % (sp["scene"], sp["variant"] + 1)


# ---------------------------------------------------------------- rendering
DEFS = """<svg width='0' height='0' style='position:absolute'><defs>
<filter id='rough'><feTurbulence type='fractalNoise' baseFrequency='.05' numOctaves='3' seed='3'/><feDisplacementMap in='SourceGraphic' scale='9'/></filter>
%s</defs></svg>""" % "".join("<filter id='tear%d' x='-5%%' y='-20%%' width='110%%' height='140%%'><feTurbulence type='fractalNoise' baseFrequency='.022 .03' numOctaves='5' seed='%d'/><feDisplacementMap in='SourceGraphic' scale='34' xChannelSelector='R' yChannelSelector='G'/></filter>" % (k, 5 + 9 * k) for k in range(3))

JS = """<script>document.fonts.ready.then(function(){
 var ok=1,mn=999,sm=999;
 document.querySelectorAll('.fit').forEach(function(f){var e=f.firstElementChild,s=+f.dataset.max,W=f.clientWidth,H=f.clientHeight;
  function over(){var w=0;[].forEach.call(e.children,function(c){w=Math.max(w,c.offsetWidth,c.scrollWidth)});if(w>W+1||e.scrollWidth>W+1||e.offsetHeight>H+1||e.offsetWidth>W+1)return true;return false}
  e.style.maxWidth=W+'px';e.style.fontSize=s+'px';while(over()&&s>20){s-=2;e.style.fontSize=s+'px'}
  if(over())ok=0;
  if(e.querySelector('.sml'))sm=Math.min(sm,s);else mn=Math.min(mn,s)});
 document.querySelectorAll('.just').forEach(function(j){var W=+j.dataset.w,H=+j.dataset.h,M=+j.dataset.max,G=+j.dataset.gap,t=0,L=[].slice.call(j.children),S=[];
  L.forEach(function(l){var c=l.firstElementChild;c.style.display='inline-block';l.style.fontSize='100px';S.push(Math.min(M,100*W/c.getBoundingClientRect().width))});
  function set(k){t=0;L.forEach(function(l,q){l.style.fontSize=(S[q]*k)+'px';l.style.marginBottom=G+'px';l.style.textAlign='center';t+=l.offsetHeight+G})}
  var k=1;set(1);while(t>H&&k>.2){k-=.02;set(k)}S.forEach(function(x){mn=Math.min(mn,x*k)})});
 document.querySelectorAll('[data-px]').forEach(function(e){mn=Math.min(mn,+e.dataset.px);if(e.scrollHeight>e.clientHeight+2)ok=0});
 document.querySelectorAll('.sm').forEach(function(e){sm=Math.min(sm,parseFloat(getComputedStyle(e).fontSize))});
 document.body.setAttribute('data-sm',Math.round(sm));document.body.setAttribute('data-fs',Math.round(mn));document.body.setAttribute('data-ok',ok)});</script>"""

def page(slide, i, n, sp, fd, seed=""):
    r = random.Random("%s|%s|%d|%d" % (seed, sp["scene"], sp["variant"], i))
    css, body = ALL[sp["scene"]](slide, i, n, sp["variant"], r)
    ff = "".join("@font-face{font-family:'%s';src:url('file://%s') format('woff2')}" % (f, _file(fd, f)) for f in FONTS)
    return "<!doctype html><meta charset='utf-8'><style>%s*{margin:0;padding:0;box-sizing:border-box}.card{width:%dpx;height:%dpx;position:relative;overflow:hidden}" \
           ".by{position:absolute;font-family:inter9;font-size:23px;letter-spacing:.2em;white-space:nowrap;z-index:9}.in{flex:none}%s.sm{font-size:%dpx!important;margin-top:36px!important}</style>%s<div class=\"card\">%s</div>%s" % (ff, W, H, css, SMALLPX.get(sp["scene"], 50), DEFS, body, JS)

def render(slides, slug, sp, outdir, workdir=os.path.expanduser("~/htr-engine"), prefix="HTR_tt_"):
    """Render a set. Returns (flagged slides, fonts ok)."""
    fd, miss = ensure_fonts(workdir)
    if miss: print("fonts missing: %s" % ", ".join(miss)); return len(slides), False
    from playwright.sync_api import sync_playwright
    os.makedirs(outdir, exist_ok=True); bad = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for i, s in enumerate(slides):
            f = os.path.join(workdir, "_scene_%02d.html" % (i + 1)); open(f, "w").write(page(s, i, len(slides), sp, fd, slug))
            pg = b.new_page(viewport={"width": W, "height": H})
            pg.goto("file://" + f); pg.wait_for_function("document.body.getAttribute('data-ok')!==null", timeout=20000); pg.wait_for_timeout(250)
            fs, ok, sm = int(pg.get_attribute("body", "data-fs")), pg.get_attribute("body", "data-ok"), int(pg.get_attribute("body", "data-sm"))
            out = os.path.join(outdir, "%s%s_%02d.png" % (prefix, slug, i + 1))
            pg.query_selector(".card").screenshot(path=out); pg.close()
            note = "" if ok == "1" and fs >= MINPX and sm >= MINSMALL else "  <-- TYPE TOO SMALL OR OVERFLOW: shorten this slide"
            bad += bool(note); print("rendered %s type=%dpx%s%s" % (out, fs, " small=%dpx" % sm if sm < 999 else "", note))
        b.close()
    return bad, True


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--sheet", required=True); ap.add_argument("--json", required=True)
    ap.add_argument("--scene", action="append"); ap.add_argument("--variant", type=int, action="append")
    a = ap.parse_args(); sl = json.load(open(a.json)); tot = 0
    for sc in a.scene or list(ALL):
        for va in a.variant or [0]:
            tot += render(sl, "%s-%d" % (sc, va), {"scene": sc, "variant": va}, a.sheet)[0]
    print("flagged: %d" % tot); sys.exit(1 if tot else 0)
