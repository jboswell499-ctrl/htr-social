"""Year-end recap slide: saturated colour field, big concentric shapes, very heavy type.
Original design in the general "year in review" format trending in December 2026."""
import scenes as S
UNTIL = "2027-01-10"          # a recap look is stale after New Year

def recap(s, i, n, v, r):
    a, b, c, ink, hot = [("#5B21F5", "#FF4FA3", "#C8FF3D", "#FFFFFF", "#C8FF3D"),
                         ("#FF5A1F", "#FFC21A", "#2A0A4A", "#1B0630", "#FFFFFF"),
                         ("#007A5A", "#0FD18A", "#FFD9F0", "#FFFFFF", "#FFE84A")][v]
    cx, cy = [(1080, 0), (0, 1920), (1080, 1920), (0, 0)][(i + v) % 4]
    rings = "".join("<circle cx='%d' cy='%d' r='%d' fill='%s'/>" % (cx, cy, R, f) for R, f in ((760, b), (560, a), (380, c), (190, a)))
    dx, dy = 1080 - cx, 1920 - cy
    rings += "".join("<rect x='%d' y='%d' width='74' height='%d' fill='%s'/>" % (
        (dx - 74 - k * 92) if dx else k * 92, (1920 - h) if dy else 0, h, b if k % 2 else c) for k, h in enumerate((250, 180, 110, 60)))
    ls = "".join("<div>%s</div>" % S.mk(l) for l in S.reflow(s, 846, 700 if s.get("small") else 1000, .6, 1.0, 6))
    sm = "<div class='sm'>%s</div>" % S.small_of(s) if s.get("small") else ""
    css = """.card{background:%s}.bgs{position:absolute;left:0;top:0}.pan{position:absolute;left:0;top:318px;width:1080px;height:1130px;background:%s}
    .in{font-family:archivo;letter-spacing:-.045em;line-height:1.0;color:%s}.in>div:not(.sm){white-space:nowrap}
    em{font-style:normal;color:%s}.sm{font-family:inter7;letter-spacing:-.01em;line-height:1.28}""" % (a, a, ink, hot)
    return css, "<svg class='bgs' width='1080' height='1920'>%s</svg><div class='pan'></div>" % rings + \
        S.box(S.fit(ls + sm, 260, 830, 1000, "display:flex;align-items:center"), x=92, y=370, w=830, h=1000) + S.by(92, 1384, ink, "opacity:.8")
SCENE = recap
