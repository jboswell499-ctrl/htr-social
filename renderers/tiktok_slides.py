#!/usr/bin/env python3
"""HTR TikTok swipe slides: one thought per slide, hook first, question last.

  tiktok_slides.py --json slides.json --slug ch06-fearless-tt2 [--palette gold] [--outdir ~/htr-engine/cards]

slides.json is a list of 4 to 7 objects:
  {"text": "4 things men say|instead of|\\"I'm *afraid*.\\"", "small": "optional supporting sentence"}
"text" is the big line: use | for line breaks (at most 4 lines, about 12 words) and wrap ONE
word or phrase in *asterisks* for the accent. "small" is optional, one sentence, 18 words or fewer.

--want scene1,scene2 asks for the scenes that match today's trend scan (trends/DATE.json); see scenes.py.

Sets whose slug ends in -tt1 to -tt4 or -ig are rendered as scenes (scenes.py): a different object
every time. Line breaks are then re-flowed to suit the scene. The layout in this file is only used
for other slugs.
Every slide keeps the top 15% (288 px) and bottom 22% (422 px) clear, and nothing sits under
TikTok's right-hand button rail. Writes HTR_tt_<slug>_01.png ... and prints a STATUS line.
Run hookcard.py first: it installs the brand fonts this needs.
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hookcard import PALETTES, DISPLAY_STACK, TEXT_STACK, ensure_fonts, face, esc

W, H, TOP, BOT, LEFT, RIGHT = 1080, 1920, 288, 422, 84, 150

def mark(t):
    return re.sub(r"\*(.+?)\*", r'<em>\1</em>', esc(t))

def page(slide, i, n, pal, fontdir):
    p = dict(PALETTES[pal])
    if pal == "bone": p["accent"] = "#8E1B1F"   # bone's own accent is black, which would hide the accent word
    lines = "".join("<span class='ln'>%s</span>" % mark(x.strip()) for x in slide["text"].split("|"))
    small = "<p class='small'>%s</p>" % mark(slide["small"]) if slide.get("small") else ""
    bars = "".join("<i class='%s'></i>" % ("on" if k <= i else "") for k in range(n))
    cue = "<span class='cue'>SWIPE &rarr;</span>" if i == 0 else ""
    return """<!doctype html><meta charset="utf-8"><style>
%(face)s
*{margin:0;padding:0;box-sizing:border-box}
body{background:#222}
.card{width:%(W)dpx;height:%(H)dpx;position:relative;overflow:hidden;background:%(bg)s;color:%(fg)s;font-family:%(TEXT)s}
.card:before{content:"";position:absolute;inset:0;background:radial-gradient(ellipse at 30%% 42%%,transparent 35%%,%(vig)s 100%%)}
.safe{z-index:2;position:absolute;top:%(TOP)dpx;bottom:%(BOT)dpx;left:%(LEFT)dpx;right:%(RIGHT)dpx;display:flex;flex-direction:column}
.bars{display:flex;gap:10px;height:8px;flex:none}
.bars i{flex:1;background:%(hair)s;border-radius:4px}
.bars i.on{background:%(accent)s}
.mid{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:center}
h1{font-family:%(DISP)s;font-weight:400;text-transform:uppercase;font-size:210px;line-height:.95;letter-spacing:-.01em}
h1 .ln{display:block;white-space:nowrap}
h1 em{font-style:normal;color:%(accent)s}
.small{margin-top:44px;font-weight:700;font-size:50px;line-height:1.25;color:%(subfg)s}
.small em{font-style:normal;color:%(accent)s}
.foot{flex:none;display:flex;justify-content:space-between;align-items:center;font-weight:800;letter-spacing:.2em;font-size:22px;color:%(muted)s}
.cue{color:%(accent)s;font-size:26px}
</style>
<div class="card"><div class="safe">
<div class="bars">%(bars)s</div>
<div class="mid"><h1>%(lines)s</h1>%(small)s</div>
<div class="foot"><span>JUSTIN BOSWELL</span>%(cue)s</div>
</div></div>
<script>
document.fonts.ready.then(function(){
  var mid=document.querySelector('.mid'),h1=document.querySelector('h1'),s=210,g=0;
  function wide(){var m=0;h1.querySelectorAll('.ln').forEach(function(l){m=Math.max(m,l.scrollWidth)});return m>mid.clientWidth}
  function tall(){var t=0;for(var c of mid.children){t+=c.offsetHeight+parseFloat(getComputedStyle(c).marginTop)}return t>mid.clientHeight-40}
  while((wide()||tall())&&s>70&&g++<300){s-=2;h1.style.fontSize=s+'px'}
  document.body.setAttribute('data-fs',s);document.body.setAttribute('data-ok',(wide()||tall())?'0':'1');
});
</script>""" % dict(p, face=face(fontdir), W=W, H=H, TOP=TOP, BOT=BOT, LEFT=LEFT, RIGHT=RIGHT,
                    DISP=DISPLAY_STACK, TEXT=TEXT_STACK, bars=bars, lines=lines, small=small, cue=cue)


def _delegate(slot, a, args, palette):
    """Swipe sets are rendered as scenes (2026-12-24): scenes.py builds a different object every time."""
    import subprocess
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(os.path.dirname(here), "tools"))
    import pick_looks
    tt = slot.startswith("TT")
    if tt and a.look not in ("auto", "scene"):
        # 2026-11-10, Justin: TikTok never shows the same image twice, and the old looks repeat.
        print("NOTE: TikTok sets always get a new scene; --look %s is ignored" % a.look); a.look = "scene"
    if a.look in ("auto", "scene"):
        # 2026-12-24, Justin: "Styles all still look the same. Be more creative." Colour and typeface swaps
        # on one layout (fresh.py) are retired; every set is now its own scene (scenes.py). A scene that
        # cannot hold the copy, or that fails tools/tt_fresh_check.py, is swapped for the next one.
        import scenes, glob as _g, tt_fresh_check
        day = pick_looks.today_ny().isoformat(); slides = json.load(open(a.json)); rejected = []; short = 0
        for attempt in range(12):
            sp = scenes.pick(slot, day, a.motif, rejected, want=[w for w in a.want.split(',') if w])
            if not sp: break
            print("LOOK: %s: %s" % (slot, scenes.label(sp)))
            for f in _g.glob(os.path.join(a.outdir, "HTR_tt_%s_*.png" % a.slug)): os.remove(f)
            bad, ok = scenes.render(slides, a.slug, sp, a.outdir, a.workdir)
            if not ok: print("STATUS: fonts missing - do not publish these renders"); return 1
            if bad: short += 1; rejected.append((sp["scene"], sp["variant"])); continue
            files = sorted(_g.glob(os.path.join(a.outdir, "HTR_tt_%s_*.png" % a.slug)))
            fresh_ok, probs, near = tt_fresh_check.check(files, a.outdir, a.slug, scene=sp["scene"])
            if not tt:                       # the Instagram set only has to avoid repeating an image
                probs = [p for p in probs if p.startswith("SAME IMAGE")]; fresh_ok = not probs
            for p in probs: print("  " + p)
            if fresh_ok:
                print("FRESH CHECK: pass"); pick_looks.record(slot, "scene-" + sp["scene"], str(sp["variant"]), spec=sp)
                print("STATUS: chromium - full brand quality"); return 0
            rejected.append((sp["scene"], sp["variant"]))
        print("FRESH CHECK: FAIL - do not publish this set%s" % (
            " (%d scenes could not hold the copy: shorten the flagged slides and run again)" % short if short else "")); return 1
    look = a.look
    if a.motif != "none": look = "classic"
    if look == "classic":
        if a.palette == "auto": a.palette = pick_looks.classic_palette(slot)
        pick_looks.record(slot, "classic", a.palette); print("LOOK: classic (%s)" % a.palette); return None
    m = re.match(r"ch(\d+)", a.slug); ch = m.group(1) if m else "00"
    print("LOOK: %s (today's pick for %s; pass --look classic to force the original look)" % (look, slot))
    r = subprocess.run([sys.executable, os.path.join(here, "looks.py"), "--look", look, "--chapter", ch,
                        "--slug", a.slug, "--outdir", a.outdir] + args)
    if r.returncode == 0: pick_looks.record(slot, look, "-")
    return r.returncode

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True); ap.add_argument("--slug", required=True)
    ap.add_argument("--palette", default="auto", choices=["auto"] + list(PALETTES),
                    help="auto (default): a classic set takes the colour used least recently")
    ap.add_argument("--outdir", default=os.path.expanduser("~/htr-engine/cards"))
    ap.add_argument("--workdir", default=os.path.expanduser("~/htr-engine"))
    ap.add_argument("--motif", default="none", choices=["none", "cross"], help="cross: Sunday scripture days")
    ap.add_argument("--look", default="auto", help="auto (today's pick), classic, or a looks.py look")
    ap.add_argument("--want", default="", help="scene names matching today's trend scan, best first, comma separated")
    a = ap.parse_args()
    m = re.search(r"-(tt[1-4]|ig)$", a.slug)
    if m:
        slot = "IG-1" if m.group(1) == "ig" else "TT-" + m.group(1)[2]
        rc = _delegate(slot, a, ["--mode", "slides", "--json", a.json, "--ratio", "9x16"], a.palette)
        if rc is not None: return rc
    if a.palette == "auto": a.palette = "gold"
    slides = json.load(open(a.json))
    if not 4 <= len(slides) <= 7:
        print("ERROR: need 4 to 7 slides, got %d" % len(slides)); return 1
    for k, s in enumerate(slides, 1):
        if len(s["text"].split("|")) > 4:
            print("ERROR: slide %d has more than 4 lines" % k); return 1
        if len(re.findall(r"\*.+?\*", s["text"])) != 1:
            print("ERROR: slide %d needs exactly one *accent*" % k); return 1
    os.makedirs(a.outdir, exist_ok=True)
    fontdir = ensure_fonts(a.workdir)
    from playwright.sync_api import sync_playwright
    bad = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for i, s in enumerate(slides):
            f = os.path.join(a.workdir, "_tt_%02d.html" % (i + 1))
            html = page(s, i, len(slides), a.palette, fontdir)
            if a.motif != "none":
                import motif as _m
                _acc = "#8E1B1F" if a.palette == "bone" else PALETTES[a.palette]["accent"]
                html = _m.apply(html, a.motif, _acc, W, H, TOP + 40, BOT + 60, RIGHT)
            open(f, "w").write(html)
            pg = b.new_page(viewport={"width": W + 40, "height": H + 40})
            pg.goto("file://" + f); pg.wait_for_function("document.body.getAttribute('data-ok')!==null", timeout=15000)
            pg.wait_for_timeout(300)
            fs, ok = pg.get_attribute("body", "data-fs"), pg.get_attribute("body", "data-ok")
            out = os.path.join(a.outdir, "HTR_tt_%s_%02d.png" % (a.slug, i + 1))
            pg.query_selector(".card").screenshot(path=out); pg.close()
            note = "" if ok == "1" and int(fs) >= 110 else "  <-- TYPE TOO SMALL OR OVERFLOW: shorten this slide"
            bad += bool(note)
            print("rendered %s type=%spx%s" % (out, fs, note))
        b.close()
    print("STATUS: %s" % ("chromium - full brand quality" if fontdir else "chromium-fallback-fonts"))
    return 1 if bad or not fontdir else 0

if __name__ == "__main__":
    sys.exit(main())
