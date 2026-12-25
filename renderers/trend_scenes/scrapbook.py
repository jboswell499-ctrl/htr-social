"""Scrapbook page: ring-bound album page, taped-in note, washi tape and pen doodles.
Original design in the page-by-page scrapbook recap format trending in December 2026."""
import scenes as S
UNTIL = None

def scrapbook(s, i, n, v, r):
    page, note, t1, t2, ink, hot = [("#B98A5E", "#FBF6EA", "#E86A5C", "#7FB7A6", "#2A211B", "#B3261E"),
                                    ("#23272E", "#F4F1E8", "#F2B705", "#8FA8FF", "#1C1C1C", "#1F4FD8"),
                                    ("#E9C7C2", "#FFFDF7", "#4F7F5B", "#F29E4C", "#2B2024", "#8A1C4A")][v]
    tilt = r.choice([-1, 1]) * r.uniform(1.2, 2.6)
    ls = "".join("<div>%s</div>" % S.mk(l) for l in S.reflow(s, 720, 640 if s.get("small") else 900, .47, 1.02, 6))
    sm = "<div class='sm'>%s</div>" % S.small_of(s) if s.get("small") else ""
    rings = "".join("<div class='ho' style='top:%dpx'></div><div class='ri' style='top:%dpx'></div>" % (90 + k * 150, 98 + k * 150) for k in range(12))
    def tape(x, y, w, rot, c): return "<div class='tp' style='left:%dpx;top:%dpx;width:%dpx;transform:rotate(%.1fdeg);background:repeating-linear-gradient(115deg,%s 0 22px,%sCC 22px 44px)'></div>" % (x, y, w, rot, c, c)
    star = "<path d='M60 8l14 36 38 2-30 24 11 38-33-22-33 22 11-38L8 46l38-2z'/>"
    loop = "<path d='M6 90C40 10 90 10 84 62S30 110 40 60 120 10 190 60m-26-20 28 22-34 14'/>"
    doodle = "<svg style='position:absolute;left:%dpx;top:1500px;overflow:visible' width='200' height='120' fill='none' stroke='%s' stroke-width='8' stroke-linecap='round' stroke-linejoin='round'>%s</svg>" % (
        r.choice([600, 660, 700]), "#fff" if v < 2 else hot, [star, loop][i % 2])
    css = """.card{background:%s}.card:before{content:'';position:absolute;inset:0;background:%s}
    .ho{position:absolute;left:34px;width:30px;height:30px;border-radius:50%%;background:rgba(0,0,0,.55)}
    .ri{position:absolute;left:-30px;width:86px;height:14px;border-radius:8px;background:linear-gradient(#f5f5f5,#8b8b8b);box-shadow:0 5px 5px rgba(0,0,0,.35)}
    .bk{position:absolute;left:112px;top:316px;width:812px;height:1110px;background:%s;transform:rotate(%.1fdeg);box-shadow:0 14px 20px rgba(0,0,0,.3)}
    .nt{position:absolute;left:100px;top:300px;width:830px;height:1120px;background:linear-gradient(rgba(70,110,170,.13) 2px,transparent 2px) 0 0/100%% 46px,linear-gradient(90deg,rgba(70,110,170,.13) 2px,transparent 2px) 0 0/46px 100%%,%s;transform:rotate(%.1fdeg);box-shadow:0 18px 26px rgba(0,0,0,.35)}
    .tp{position:absolute;height:66px;opacity:.93;box-shadow:0 4px 6px rgba(0,0,0,.2)}
    .in{font-family:grace;line-height:1.02;color:%s}.in>div:not(.sm){white-space:nowrap}
    em{font-style:normal;color:%s;border-bottom:.06em solid %s}.sm{font-family:gochi;line-height:1.15}""" % (page, S.noise(.7, .35, 4), t2, -tilt * 1.6, note, tilt, ink, hot, hot)
    return css, rings + "<div class='bk'></div><div class='nt'>%s</div>" % S.box(S.fit(ls + sm, 330, 730, 980, "display:flex;align-items:center"), x=50, y=70, w=730, h=980) + \
        tape(60, 262, 250, -24, t1) + tape(740, 1376, 230, -20, t1) + doodle + S.by(110, 1490, "#fff" if v < 2 else ink, "opacity:.85")
SCENE = scrapbook
