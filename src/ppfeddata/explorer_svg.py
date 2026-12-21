"""The animated picture at the top of the READMEs (SPEC_DEVIATIONS C.19): one cell of a count table on its way from five gateways to the server.

GitHub runs no script in a README, so the picture is an SVG that moves by CSS alone. It is drawn from the same data as the interactive page
(`results/explorer.json`): counts and noise are those of the recorded run. The masks are drawn here by the generator of the page with the same seed, because a run
does not record them, so the picture and the page show the same digits. `explorer` and `aggregate` write it next to the page, once per language. Without
animation (a reader who asked for reduced motion, a viewer that ignores it) the picture shows the last frame, which holds every number.

`pipeline` draws the second picture of the READMEs, the five steps under "How it works"; it does not move.
"""
from __future__ import annotations

from html import escape
from typing import Any

NAME = {"en": "how_it_works.svg", "vi": "how_it_works.vi.svg"}
CLASS, EPS, CELL = "SYN", "5", 0                       # the start state of the page: class SYN, epsilon 5, first cell of the table (PUBLISH)
M32 = 2 ** 32                                          # modulus of the secure sum (fl/mg_app.py)
LOOP = 18.0                                            # seconds; what happens when is in _css
TEXT = {
    "en": {"title": "Five gateways add up their counts; the server sees only the noisy total",
           "example": "Example: the number of SYN flooding packets that are MQTT PUBLISH messages (ε = 5)", "steps": ["Count", "Add noise", "Add a mask and send", "Sum"], "gw": "Gateway {n}",
           "all": "All five", "cancel": "the masks cancel", "server": "Server", "learns": "learns only", "what": "the total, with noise", "scale": "noise bars are enlarged",
           "desc": "Five gateways count their packets, add noise and a mask, and send the result. The masks cancel in the sum, so the server learns only the noisy total."},
    "vi": {"title": "Năm gateway cộng số đếm lại; server chỉ thấy tổng đã có noise",
           "example": "Ví dụ: số packet SYN flooding là message PUBLISH của MQTT (ε = 5)", "steps": ["Đếm", "Thêm noise", "Thêm mask rồi gửi đi", "Cộng lại"], "gw": "Gateway {n}",
           "all": "Cả năm", "cancel": "các mask triệt tiêu", "server": "Server", "learns": "chỉ biết được", "what": "tổng đã có noise", "scale": "thanh noise vẽ phóng to",
           "desc": "Năm gateway đếm packet của mình, thêm noise và mask, rồi gửi đi. Các mask triệt tiêu trong tổng, nên server chỉ biết tổng đã có noise."},
}
BG, CASE, SCREEN, WIRE, LINE = "#2b1432", "#50295c", "#1b0a20", "#85548f", "#5f3a69"      # the dark band of the page
INK, INK2, MG, NOISE, MASK = "#fdf6fb", "#d0b6d2", "#ee7146", "#ffd15c", "#bfa3c4"
HATCH = (f'<defs><pattern id="h" width="6" height="6" patternUnits="userSpaceOnUse" '
         f'patternTransform="rotate(45)"><rect width="6" height="6" fill="{SCREEN}"/><rect width="2.4" height="6" fill="{MASK}"/></pattern></defs>')


def _random(seed: int):
    """The generator of the page (mulberry32), number for number."""
    while True:
        seed = (seed + 0x6D2B79F5) % M32
        t = (seed ^ seed >> 15) * (1 | seed) % M32
        t = (t + (t ^ t >> 7) * (61 | t)) % M32 ^ t
        yield t ^ t >> 14


def cell(data: dict[str, Any]) -> dict[str, Any]:
    """The followed cell: per gateway the count, the noise and the value sent; the noisy total as the server computes it."""
    f, c = data["flow"], data["classes"].index(CLASS)
    count, noise = [g[c][CELL] for g in f["true"]], [g[c][CELL] for g in f["eps"][EPS]["noise"]]
    sent, r = [(a + b) % M32 for a, b in zip(count, noise)], _random(7 + c)
    for a in range(len(sent)):
        for b in range(a + 1, len(sent)):
            masks = [next(r) for _ in f["values"]]     # one per cell of the table; the picture needs only that of its own cell
            sent[a], sent[b] = (sent[a] + masks[CELL]) % M32, (sent[b] - masks[CELL]) % M32
    total = sum(sent) % M32
    return {"count": count, "noise": noise, "sent": sent, "total": total - M32 if total > M32 // 2 else total}


def _css(rows: int) -> str:
    def frames(name: str, hidden: str, shown: str, start: float, end: float) -> str:
        a, b = 100 * start / LOOP, 100 * end / LOOP
        return f"@keyframes {name}{{0%,{a:.1f}%{{{hidden}}}{b:.1f}%,97.4%{{{shown}}}97.5%,to{{{hidden}}}}}"

    grow, fade = ("transform:scaleX(0)", "transform:none"), ("opacity:0", "opacity:1")
    parts = [
        "text{font-family:'Segoe UI',system-ui,-apple-system,Roboto,'Helvetica Neue',Arial,sans-serif;font-size:17px;fill:" + INK + "}.q{fill:" + INK2 + "}.b{font-weight:600}.n{font-variant-numeric:tabular-nums}",
        f".g,.f,.p,.s,.all{{animation:{LOOP:g}s linear infinite both}}.g{{transform-box:fill-box;transform-origin:left}}.l{{transform-origin:right}}.p{{opacity:0}}",
        f"@keyframes all{{0%{{opacity:0}}2.5%,94%{{opacity:1}}97%,to{{opacity:0}}}}.all{{animation-name:all}}",
        *(frames(f"g{i}", *grow, a, b) + f".g{i}{{animation-name:g{i};animation-timing-function:ease-out}}" for i, (a, b) in enumerate([(.8, 2.0), (3.4, 4.4), (6.0, 7.6)], 1)),
        *(frames(f"f{i}", *fade, a, b) + f".f{i}{{animation-name:f{i}}}" for i, (a, b) in enumerate([(1.8, 2.3), (4.2, 4.7), (7.4, 7.9), (11.6, 12.4)], 1)),
        *(frames(f"s{i}", f"fill:{LINE}", f"fill:{MG}", a, a + .3) + f".s{i}{{animation-name:s{i}}}" for i, a in enumerate((.5, 3.1, 5.7, 9.2), 1)),
        f"@keyframes p{{0%,{920 / LOOP:.1f}%{{opacity:0;transform:none}}{940 / LOOP:.1f}%{{opacity:1;transform:none}}{1100 / LOOP:.1f}%{{opacity:1;transform:translateX(62px)}}{1115 / LOOP:.1f}%,to{{opacity:0;transform:translateX(62px)}}}}.p{{animation-name:p}}",
        *(f".d{i}{{animation-delay:{.1 * i:.1f}s}}" for i in range(1, rows)),
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}",
    ]
    return "".join(parts)


def render(data: dict[str, Any], lang: str) -> str:
    t, v = TEXT[lang], cell(data)
    rows, sep = len(v["count"]), "," if lang == "en" else "."
    nf = lambda n: f"{abs(n):,}".replace(",", sep) if n >= 0 else "−" + f"{-n:,}".replace(",", sep)      # noqa: E731
    signed = lambda n: ("+" if n > 0 else "") + nf(n)                                                 # noqa: E731
    out: list[str] = []

    def rect(x: float, y: float, w: float, h: float, fill: str, cls: str = "") -> None:
        if w > 0:
            out.append(f'<rect x="{x:g}" y="{y:g}" width="{w:.4g}" height="{h:g}" fill="{fill}"' + (f' class="{cls}"' if cls else "") + "/>")

    def text(x: float, y: float, s: str, cls: str = "", extra: str = "") -> None:
        out.append(f'<text x="{x:g}" y="{y:g}"' + (f' class="{cls}"' if cls else "") + f"{extra}>{escape(s)}</text>")

    width, top, high, gap = 960, 146, 58, 9
    x_count, x_noise, x_mask, x_server, right = 152, 306, 440, 744, 936
    bottom, height = top + rows * high + (rows - 1) * gap, top + rows * high + (rows - 1) * gap + 66
    zero, per_count, per_noise = x_noise + 40, 84 / max(1, *v["count"]), 32 / max(1, *map(abs, v["noise"]))
    text(24, 36, t["title"], "b", ' style="font-size:20px"')
    text(24, 62, t["example"], "q")
    for i, (x, end) in enumerate([(x_count, x_noise - 14), (x_noise, x_mask - 14), (x_mask, 672), (x_server, right)]):
        rect(x, top - 54, end - x, 4, MG, f"s s{i + 1}")
        text(x, top - 26, f"{i + 1}. {t['steps'][i]}", "b")
    out.append('<g class="all">')
    for i in range(rows):
        y, d = top + i * (high + gap), f" d{i}" if i else ""
        mid, base = y + high / 2, y + high / 2 + 6
        rect(24, y, 648, high, CASE)
        rect(672, mid - 1.5, x_server - 672, 3, WIRE)
        text(40, base, t["gw"].format(n=i + 1), "b")
        w = v["count"][i] * per_count
        rect(x_count, mid - 12, w, 24, MG, f"g g1{d}")
        text(x_count + w + (9 if w else 0), base, nf(v["count"][i]), f"n f f1{d}")
        n = v["noise"][i]
        rect(zero - .75, mid - 17, 1.5, 34, WIRE)
        rect(zero + min(0, n) * per_noise, mid - 12, abs(n) * per_noise, 24, NOISE, f"g{' l' if n < 0 else ''} g2{d}")
        text(zero + 42, base, signed(n), f"n f f2{d}")
        rect(x_mask, mid - 12, max(3, v["sent"][i] / M32 * 86), 24, "url(#h)", f"g g3{d}")
        text(660, base, nf(v["sent"][i]), f"n f f3{d}", ' text-anchor="end"')
        rect(674, mid - 9, 14, 18, "url(#h)", f"p{d}")
    rect(24, bottom + 14, 648, 1.5, LINE)
    foot = bottom + 44
    text(40, foot, t["all"], "b f f4")
    text(x_count, foot, nf(sum(v["count"])), "b n f f4", f' style="fill:{MG}"')
    text(zero + 42, foot, signed(sum(v["noise"])), "b n f f4", f' style="fill:{NOISE}"')
    text(660, foot, t["cancel"], "f f4", f' text-anchor="end" style="fill:{MASK}"')
    text(right, foot, t["scale"], "q", ' text-anchor="end" style="font-size:15px"')
    rect(x_server, top, right - x_server, bottom - top, CASE)
    text(x_server + 16, top + 32, t["server"], "b")
    rect(x_server + 12, top + 48, right - x_server - 24, bottom - top - 60, SCREEN)
    mid = (x_server + right) / 2
    for y, s, cls, size in ((top + 126, t["learns"], "q f f4", 17), (top + 190, nf(v["total"]), "b n f f4", 60), (top + 226, t["what"], "q f f4", 17)):
        text(mid, y, s, cls, f' text-anchor="middle" style="font-size:{size}px"')
    out.append("</g>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d" lang="{lang}">'
            f'<title id="t">{escape(t["title"])}</title><desc id="d">{escape(t["desc"])}</desc><style>{_css(rows)}</style>'
            f'{HATCH}'
            f'<rect width="{width}" height="{height}" fill="{BG}"/>' + "".join(out) + "</svg>\n")


# --------------------------------------------------------------------------------------------------
# The five steps of the study ("How it works" in the READMEs): a still picture
# --------------------------------------------------------------------------------------------------
PIPELINE = {"en": "pipeline.svg", "vi": "pipeline.vi.svg"}
STEPS = {
    "en": {"title": "The detector learns from synthetic packets and is tested on real ones",
           "steps": ["Data preparation", "Federation", "Generation, at the server", "Evaluation", "Analysis"],
           "raw": ["MQTT captures", "39.0 M packets"], "prep": ["clean, split by capture,", "sample, encode"], "train": ["train", "packets"], "test": ["real test", "packets"],
           "gw": "Gateway {n}", "keep": "each keeps its own packets", "mix": "a column per class: the share it holds", "send": ["count tables", "+ noise + mask"],
           "gen": [["sum of the tables", "masks cancel, noise stays"], ["Chow-Liu tree", "which attributes go together"], ["synthetic dataset", "drawn from the noisy tables"]],
           "learn": ["detector trained on", "synthetic packets"], "check": ["tested on", "real packets"], "also": ["also measured: fidelity,", "membership attacks, cost"],
           "from": "from the ledger of all runs", "out": ["report", "scorecard", "config guide"],
           "desc": "Captures are cleaned, split and encoded. The train packets are divided over five gateways, which send only count tables with noise and a mask. The server adds them up, builds a "
                   "Chow-Liu tree and draws a synthetic dataset. A detector trained on it is tested on real packets that took no part in training. The runs feed the report, the scorecard and the configuration guide."},
    "vi": {"title": "Detector học từ synthetic packet và được test trên packet thật",
           "steps": ["Chuẩn bị dữ liệu", "Federation", "Sinh dữ liệu, ở server", "Đánh giá", "Phân tích"],
           "raw": ["Capture MQTT", "39,0 triệu packet"], "prep": ["làm sạch, chia theo capture,", "lấy mẫu, encode"], "train": ["packet", "train"], "test": ["packet", "test thật"],
           "gw": "Gateway {n}", "keep": "mỗi bên giữ packet của mình", "mix": "mỗi cột một class: phần gateway giữ", "send": ["bảng đếm", "+ noise + mask"],
           "gen": [["tổng các bảng", "mask triệt tiêu, noise còn lại"], ["Chow-Liu tree", "attribute nào đi cùng nhau"], ["synthetic dataset", "lấy mẫu từ các bảng có noise"]],
           "learn": ["detector học từ", "synthetic packet"], "check": ["test trên", "packet thật"], "also": ["đo thêm: fidelity,", "membership attack, chi phí"],
           "from": "từ sổ ghi của mọi lần chạy", "out": ["báo cáo", "scorecard", "config guide"],
           "desc": "Các capture được làm sạch, chia và encode. Packet train được chia cho năm gateway; mỗi gateway chỉ gửi đi bảng đếm đã thêm noise và mask. Server cộng lại, dựng Chow-Liu tree và "
                   "lấy mẫu ra synthetic dataset. Detector học từ đó được test trên packet thật không tham gia training. Các lần chạy tạo ra báo cáo, scorecard và hướng dẫn chọn cấu hình."},
}


def pipeline(data: dict[str, Any], lang: str) -> str:
    """The five steps under "How it works", numbered as in the text there. The columns of a gateway are the real counts of the recorded partition."""
    t = STEPS[lang]
    held = [[sum(c) for c in g] for g in data["flow"]["true"]]                      # packets per gateway and class
    whole = [sum(c) for c in zip(*held)]
    unit = 32 / max(n / w for g in held for n, w in zip(g, whole))                  # the largest share fills the row
    out: list[str] = []

    def rect(x: float, y: float, w: float, h: float, fill: str) -> None:
        out.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:.4g}" fill="{fill}"/>')

    def text(x: float, y: float, s: str, cls: str = "", extra: str = "") -> None:
        out.append(f'<text x="{x:g}" y="{y:g}"' + (f' class="{cls}"' if cls else "") + f"{extra}>{escape(s)}</text>")

    def panel(n: int, x: float, y: float, w: float, h: float) -> None:
        rect(x, y, w, h, CASE)
        rect(x, y, w, 4, MG)
        text(x + 16, y + 34, f"{n}. {t['steps'][n - 1]}", "b h")

    def box(x: float, y: float, w: float, h: float, lines: list[str], strong: int = 0, edge: str = "") -> None:
        rect(x, y, w, h, SCREEN)
        if edge:
            rect(x, y, 5, h, edge)
        for i, s in enumerate(lines):
            text(x + w / 2, y + h / 2 + 6 + (i - (len(lines) - 1) / 2) * 23, s, "b" if i == strong else "q" if strong >= 0 else "", ' text-anchor="middle"')

    def arrow(points: list[tuple[float, float]], color: str = WIRE, dash: bool = False) -> None:
        """A line with right angles and a flat head at its end."""
        (a, b), (x, y) = points[-2:]
        dx, dy = (x > a) - (x < a), (y > b) - (y < b)
        line = [*points[:-1], (x - 9 * dx, y - 9 * dy)]
        out.append(f'<polyline points="{" ".join(f"{p:g},{q:g}" for p, q in line)}" fill="none" stroke="{color}" stroke-width="3"' + (' stroke-dasharray="7 5"' if dash else "") + "/>")
        out.append(f'<polygon points="{x:g},{y:g} {x - 11 * dx - 7 * dy:g},{y - 11 * dy - 7 * dx:g} {x - 11 * dx + 7 * dy:g},{y - 11 * dy + 7 * dx:g}" fill="{color}"/>')

    width, left, right = 960, 24, 936
    text(left, 40, t["title"], "b", ' style="font-size:22px"')
    # 1: one row; the train packets leave to the left, the test packets go down on the right, past the gateways and the generator
    y1, h1 = 64, 138
    panel(1, left, y1, right - left, h1)
    top, tall = y1 + 52, 70
    box(40, top, 210, tall, t["raw"])
    box(290, top, 278, tall, t["prep"], -1)
    box(608, top, 130, tall, t["train"], 0 if lang == "en" else 1, MG)
    box(762, top, 158, tall, t["test"], 0 if lang == "en" else 1, INK)
    arrow([(250, top + 35), (290, top + 35)])
    arrow([(568, top + 35), (608, top + 35)])
    # 2 and 3: between them only noisy, masked tables
    y2 = y1 + h1 + 48
    rows, high, gap = len(held), 42, 7
    h2 = 74 + rows * (high + gap) + 30
    panel(2, left, y2, 368, h2)
    panel(3, 536, y2, 330, h2)
    arrow([(673, top + tall), (673, y1 + h1 + 24), (208, y1 + h1 + 24), (208, y2)], MG)
    text(left + 16, y2 + 58, t["keep"], "q")
    port = y2 + 74 + rows * (high + gap) / 2
    for i, g in enumerate(held):
        y = y2 + 74 + i * (high + gap)
        mid = y + high / 2
        rect(40, y, 336, high, SCREEN)
        text(56, mid + 6, t["gw"].format(n=i + 1), "b")
        for j, n in enumerate(g):
            x = 190 + j * 30
            rect(x, y + high - 6, 22, 1.5, WIRE)
            if n:
                bar = max(1.5, unit * n / whole[j])
                rect(x, y + high - 6 - bar, 22, bar, MG)
        end = port + (i - (rows - 1) / 2) * 16
        out.append(f'<path d="M392 {mid:g}C464 {mid:g} 464 {end:g} 536 {end:g}" fill="none" stroke="{WIRE}" stroke-width="3"/>')
        rect(530, end - 5, 6, 10, WIRE)
    text(56, y2 + h2 - 14, t["mix"], "q s")
    for i, s in enumerate(t["send"]):
        text(464, y2 + 22 + 21 * i, s, "" if i else "b", ' text-anchor="middle" style="font-size:17px"')
    each = (h2 - 52 - 16 - 2 * 26) / 3
    for i, s in enumerate(t["gen"]):
        y = y2 + 52 + i * (each + 26)
        box(552, y, 298, each, s, 0, MG if i == 2 else "")
        if i:
            arrow([(701, y - 26), (701, y)])
    # 4: both kinds of packets meet here
    y4, h4 = y2 + h2 + 40, 106
    panel(4, left, y4, right - left, h4)
    for i, s in enumerate(t["also"]):
        text(40, y4 + 62 + 22 * i, s, "q")
    box(392, y4 + 20, 252, 70, t["learn"], 1, MG)
    box(700, y4 + 20, 220, 70, t["check"], 1, INK)
    arrow([(644, y4 + 55), (700, y4 + 55)])
    arrow([(600, y2 + h2 - 16), (600, y4 + 20)], MG)
    arrow([(894, top + tall), (894, y4 + 20)], INK, dash=True)
    # 5
    y5, h5 = y4 + h4 + 36, 80
    panel(5, left, y5, right - left, h5)
    text(40, y5 + 60, t["from"], "q")
    arrow([(518, y4 + h4), (518, y5)])
    for i, s in enumerate(t["out"]):
        box(392 + i * 180, y5 + 20, 168, 44, [s])
    height = y5 + h5 + 24
    css = ("text{font-family:'Segoe UI',system-ui,-apple-system,Roboto,'Helvetica Neue',Arial,sans-serif;font-size:18px;fill:" + INK + "}.q{fill:" + INK2 + "}.b{font-weight:600}.h{font-size:20px}.s{font-size:16px}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height:g}" viewBox="0 0 {width} {height:g}" role="img" aria-labelledby="t d" lang="{lang}">'
            f'<title id="t">{escape(t["title"])}</title><desc id="d">{escape(t["desc"])}</desc><style>{css}</style>'
            f'<rect width="{width}" height="{height:g}" fill="{BG}"/>' + "".join(out) + "</svg>\n")
