"""Live terminal demo: a short real run of both generators with visible progress, in English or Vietnamese.

    python demo/live_demo.py                       # asks for the language, waits for Enter between the steps
    python demo/live_demo.py --lang vi --no-pause
    python demo/live_demo.py --lang vi --wait 10         # goes on by itself, 10 s between the steps
    python demo/live_demo.py --only mg             # FedDP-Marginal only (shorter)

It trains through the same code as the study (`fl.run.run_fl`, `fl.mg_app.run`) with seed 0, but writes only to `artifacts/_live_demo/`, which is
emptied of the demo's own runs at each start: the run ledger, the trained models and the reports of the study are not touched. It needs the processed
data (`data/processed/`). It does not evaluate the new models; the scores of the last step are read from `results/summary.csv` and labelled so.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
import threading
import time
import warnings
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

SEED, EPS, PER_CLASS = 0, 5.0, 1000
OUT_DIR = "artifacts/_live_demo"
MG_NAME = "MGs-eps5"                                         # the CVAE run is named by the study: M3d-t<trial>-eps5
SHOWN = ["label", "protocol", "frame_length_on_wire_2", "tcp_segment_len", "syn", "reset", "message_type", "topic_length"]
WIDTH = 78

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "title": "PP-FedData: privacy-preserving federated data generation for IoT intrusion detection",
        "note": "Live run, seed {seed}. Output folder: {out}",
        "enter": "Press Enter to continue...",
        "step": "STEP {i}/{n}",
        "missing": "Processed data not found in {path}. Prepare the data first (docs/USAGE.md, section 6, step 1).",
        "data": "Load the prepared data (one row = one packet)",
        "split": "{split:<6}{rows:>8,} packets",
        "features": "{n} encoded features, {k} classes",
        "train_classes": "Training packets per class:",
        "clients": "Split the training data over {k} clients (non-IID, Dirichlet alpha = {alpha:g})",
        "client": "client",
        "total": "total",
        "stay": "In the protocol each client keeps its packets; only model weights or noisy, masked counts are sent.",
        "cvae": "Baseline M3: train a CVAE with FedAvg ({rounds} rounds), DP-SGD (epsilon = {eps:g}) and secure aggregation",
        "starting": "starting the Flower simulation",
        "training": "training",
        "round": "round {r:>2}/{n}  {k} masked updates summed, {kb:.0f} KB{val}",
        "val": "  val loss {v:.4f}",
        "cvae_done": "Finished: {r} rounds in {s:.0f} s of training rounds, {mb:.1f} MB per round, final val loss {v:.4f}",
        "mg": "FedDP-Marginal: three noisy releases, DP (epsilon = {eps:g}) and secure aggregation",
        "masking": "clients add noise, mask their counts and send them",
        "fine": "release 1/3: histogram of every feature",
        "pairs": "release 2/3: feature pairs, to choose the tree",
        "edges": "release 3/3: tables along the tree",
        "release": "{name}: {n:,} values, {kb:.0f} KB, {s:.1f} s",
        "exact": "server total equals the sum of the noisy client counts: {ok} (largest difference {d:g})",
        "yes": "yes",
        "no": "no",
        "mg_done": "Privacy: epsilon = {eps:.2f} at delta = {delta:g} when all {k} clients are honest; {one:.1f} if only one is honest",
        "cvae_privacy": "Privacy: epsilon = {eps:.2f} at delta = {delta:g}; each client adds its own noise, so it holds even if no other client is honest",
        "clip": "secure aggregation: all weights inside the clipping range: {ok}",
        "generate": "Generate synthetic packets from the FedDP-Marginal model just trained",
        "generate_cvae": "Generate synthetic packets from the CVAE just trained",
        "residual": "Plain decoder: every output depends only on the weights trained with DP.",
        "generated": "{n:,} synthetic packets ({per:,} per class) in {s:.1f} s. One packet per class:",
        "saved": "Saved: {path}",
        "recorded": "Recorded results of the study",
        "recorded_note": "From results/summary.csv, mean ± std over {n} seeds; NOT computed in this demo run.",
        "recorded_head": "Macro-F1 on the real test set, random forest",
        "real": "trained on real data (pooled)",
        "syn_mg": "trained on FedDP-Marginal data, epsilon = 5",
        "syn_cvae": "trained on CVAE (M3) data, epsilon = 5",
        "recorded_end": "A detector trained on synthetic data scores below one trained on the pooled real data.",
        "no_summary": "results/summary.csv is not on this machine (python -m ppfeddata.cli aggregate writes it).",
        "end": "Demo finished in {m}:{s:02d}.",
        "failed": "The run failed: {e}",
        "stopped": "Stopped.",
        "resume": "A worker process of the simulation stopped; continuing from the last checkpoint.",
        "again": "A worker process of the simulation stopped; running the releases again.",
    },
    "vi": {
        "title": "PP-FedData: sinh dữ liệu liên bang bảo vệ riêng tư cho phát hiện xâm nhập IoT",
        "note": "Chạy trực tiếp, seed {seed}. Thư mục kết quả: {out}",
        "enter": "Nhấn Enter để tiếp tục...",
        "step": "BƯỚC {i}/{n}",
        "missing": "Không thấy dữ liệu đã xử lý trong {path}. Hãy chuẩn bị dữ liệu trước (docs/USAGE.vi.md, mục 6, bước 1).",
        "data": "Nạp dữ liệu đã chuẩn bị (mỗi dòng là một gói tin)",
        "split": "{split:<6}{rows:>8,} gói tin",
        "features": "{n} đặc trưng đã mã hoá, {k} lớp",
        "train_classes": "Số gói tin huấn luyện của mỗi lớp:",
        "clients": "Chia dữ liệu huấn luyện cho {k} client (non-IID, Dirichlet alpha = {alpha:g})",
        "client": "client",
        "total": "tổng",
        "stay": "Theo giao thức, client giữ gói tin của mình; chỉ gửi trọng số mô hình hoặc bảng đếm có nhiễu, đã che.",
        "cvae": "Baseline M3: huấn luyện CVAE bằng FedAvg ({rounds} vòng), DP-SGD (epsilon = {eps:g}) và tổng hợp an toàn",
        "starting": "đang khởi động mô phỏng Flower",
        "training": "đang huấn luyện",
        "round": "vòng {r:>2}/{n}  cộng {k} cập nhật đã che, {kb:.0f} KB{val}",
        "val": "  val loss {v:.4f}",
        "cvae_done": "Xong: {r} vòng, các vòng huấn luyện mất {s:.0f} giây, {mb:.1f} MB mỗi vòng, val loss cuối {v:.4f}",
        "mg": "FedDP-Marginal: ba lần công bố có nhiễu, DP (epsilon = {eps:g}) và tổng hợp an toàn",
        "masking": "client thêm nhiễu, che bảng đếm rồi gửi đi",
        "fine": "lần 1/3: histogram của từng đặc trưng",
        "pairs": "lần 2/3: các cặp đặc trưng, để chọn cây",
        "edges": "lần 3/3: các bảng theo cạnh của cây",
        "release": "{name}: {n:,} giá trị, {kb:.0f} KB, {s:.1f} giây",
        "exact": "tổng ở server bằng tổng các bảng đếm có nhiễu của client: {ok} (chênh lớn nhất {d:g})",
        "yes": "đúng",
        "no": "không",
        "mg_done": "Riêng tư: epsilon = {eps:.2f} với delta = {delta:g} khi cả {k} client trung thực; {one:.1f} nếu chỉ một client trung thực",
        "cvae_privacy": "Riêng tư: epsilon = {eps:.2f} với delta = {delta:g}; mỗi client tự thêm nhiễu, không cần client khác trung thực",
        "clip": "tổng hợp an toàn: mọi trọng số nằm trong khoảng cắt: {ok}",
        "generate": "Sinh gói tin tổng hợp từ mô hình FedDP-Marginal vừa huấn luyện",
        "generate_cvae": "Sinh gói tin tổng hợp từ mô hình CVAE vừa huấn luyện",
        "residual": "Bộ giải mã thuần: mọi đầu ra chỉ phụ thuộc trọng số đã huấn luyện với DP.",
        "generated": "{n:,} gói tin tổng hợp ({per:,} mỗi lớp) trong {s:.1f} giây. Mỗi lớp một gói tin:",
        "saved": "Đã lưu: {path}",
        "recorded": "Kết quả đã ghi của nghiên cứu",
        "recorded_note": "Lấy từ results/summary.csv, trung bình ± độ lệch chuẩn qua {n} seed; KHÔNG tính trong lần chạy demo này.",
        "recorded_head": "Macro-F1 trên tập test thật, random forest",
        "real": "học trên dữ liệu thật (gộp)",
        "syn_mg": "học trên dữ liệu FedDP-Marginal, epsilon = 5",
        "syn_cvae": "học trên dữ liệu CVAE (M3), epsilon = 5",
        "recorded_end": "Bộ phát hiện học trên dữ liệu sinh đạt điểm thấp hơn bộ học trên dữ liệu thật gộp lại.",
        "no_summary": "Máy này không có results/summary.csv (lệnh python -m ppfeddata.cli aggregate ghi tệp đó).",
        "end": "Demo kết thúc sau {m}:{s:02d}.",
        "failed": "Lần chạy bị lỗi: {e}",
        "stopped": "Đã dừng.",
        "resume": "Một tiến trình của mô phỏng đã dừng; chạy tiếp từ checkpoint gần nhất.",
        "again": "Một tiến trình của mô phỏng đã dừng; chạy lại các lần công bố.",
    },
}


def choose_language(ask: Callable[[str], str] = input) -> str:
    """Menu shown before anything else; Enter alone means English."""
    print("\n  Choose a language / Chọn ngôn ngữ\n\n    1. English\n    2. Tiếng Việt\n")
    while True:
        a = ask("  1 / 2: ").strip().lower()
        if a in ("", "1", "en", "english"):
            return "en"
        if a in ("2", "vi", "tiếng việt", "tieng viet"):
            return "vi"


def read_rows(path: Path) -> list[dict[str, Any]]:
    """Complete JSON lines of a log that another process may be writing."""
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            break
    return rows


def bar(done: int, total: int, width: int = 24) -> str:
    k = int(width * done / max(total, 1))
    return "[" + "█" * k + "░" * (width - k) + f"] {100 * done // max(total, 1):>3}%"


class Screen:
    def __init__(self, lang: str, steps: int, pause: bool, wait: float = 0.0):
        self.t, self.steps, self.pause, self.i = TEXT[lang], steps, pause, 0
        self.wait = wait
        self.live, self.color, self._len = sys.stdout.isatty(), sys.stdout.isatty(), 0

    def __call__(self, key: str, **kw) -> str:
        return self.t[key].format(**kw)

    def paint(self, s: str, code: str) -> str:
        return f"\x1b[{code}m{s}\x1b[0m" if self.color else s

    def line(self, s: str = "") -> None:
        self.clear()
        print("  " + s if s else "", flush=True)

    def good(self, s: str) -> None:
        self.line(self.paint("✓ ", "32;1") + s)

    def clear(self) -> None:
        if self._len:
            print("\r" + " " * self._len + "\r", end="", flush=True)
            self._len = 0

    def status(self, s: str) -> None:
        """One line redrawn in place; not printed when the output is not a terminal."""
        if self.live:
            s = ("  " + s)[:shutil.get_terminal_size((100, 30)).columns - 1]
            print("\r" + s + " " * max(0, self._len - len(s)), end="", flush=True)
            self._len = len(s)

    def step(self, key: str, **kw) -> None:
        if self.i and self.wait:
            time.sleep(self.wait)
        elif self.i and self.pause:
            try:
                input("\n  " + self("enter"))
            except EOFError:                                    # no keyboard behind stdin
                self.pause = False
        self.i += 1
        print("\n" + self.paint("─" * WIDTH, "36"))
        print("  " + self.paint(self("step", i=self.i, n=self.steps), "36;1") + "  " + self.paint(self(key, **kw), "1"))
        print(self.paint("─" * WIDTH, "36"), flush=True)


def watch(work: Callable[[], Any], tick: Callable[[float], None], every: float = 0.2) -> Any:
    """Run `work` in a thread and call `tick(seconds)` until it ends; its exception is raised here."""
    box: dict[str, Any] = {}

    def target() -> None:
        try:
            box["value"] = work()
        except BaseException as e:                              # noqa: BLE001  (raised again in the main thread)
            box["error"] = e

    th, t0 = threading.Thread(target=target, daemon=True), time.perf_counter()
    th.start()
    while th.is_alive():
        tick(time.perf_counter() - t0)
        th.join(every)
    tick(time.perf_counter() - t0)
    if "error" in box:
        raise box["error"]
    return box["value"]


def spin(seconds: float) -> str:
    return "|/-\\"[int(seconds * 5) % 4] + f" {int(seconds):>3}s"


class Counter(logging.Handler):
    """Counts the records of a logger (here: the "attempt failed" warnings of `run_fl`)."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.n = 0

    def emit(self, record: logging.LogRecord) -> None:
        self.n += 1


def retry(work: Callable[[], Any], failed: Callable[[], None], attempts: int = 3) -> Any:
    """Call `work` again after a RuntimeError (a worker of the simulation died), at most `attempts` times in all."""
    for i in range(1, attempts + 1):
        try:
            return work()
        except RuntimeError:
            if i == attempts:
                raise
            failed()


def show_data(s: Screen, assets) -> None:
    import numpy as np

    s.step("data")
    for k in ("train", "val", "test"):
        s.line(s("split", split=k, rows=len(assets.data[k]["y"])))
    s.line(s("features", n=assets.schema["n_features"], k=len(assets.classes)))
    s.line()
    s.line(s("train_classes"))
    n = np.bincount(assets.data["train"]["y"].astype(int), minlength=len(assets.classes))
    for c, v in zip(assets.classes, n):
        s.line(f"  {c:<9}{v:>8,}  " + s.paint("█" * max(1, round(36 * v / n.max())), "34"))


def show_clients(s: Screen, cfg: dict[str, Any], assets) -> None:
    import numpy as np

    from ppfeddata.partition import make_partition

    y, k, alpha = assets.data["train"]["y"].astype(int), int(cfg["fl"]["num_clients"]), float(cfg["fl"]["dirichlet_alpha"])
    s.step("clients", k=k, alpha=alpha)
    parts, _ = make_partition(cfg, y, assets.classes, alpha, SEED, k)
    s.line(s.paint(f"{s('client'):<8}" + "".join(f"{c:>9}" for c in assets.classes) + f"{s('total'):>10}", "1"))
    for i, p in enumerate(parts):
        s.line(f"{i:<8}" + "".join(f"{v:>9,}" for v in np.bincount(y[p], minlength=len(assets.classes))) + f"{len(p):>10,}")
    s.line()
    s.line(s("stay"))


def cvae_run(cfg: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """(run name, extra `run_fl` keywords) of M3 at `EPS`, as the study runs it (`fl.m2.run_m3`)."""
    from ppfeddata.fl.m2 import m3_name, m3_setup

    family, kw = m3_setup(cfg)
    return m3_name(EPS, family), kw


def run_cvae(s: Screen, cfg: dict[str, Any]) -> None:
    from ppfeddata.eval.runs import run_id
    from ppfeddata.fl import secagg
    from ppfeddata.fl.run import run_fl

    n, seen = int(cfg["fl"]["rounds"]), 0
    name, kw = cvae_run(cfg)
    s.step("cvae", rounds=n, eps=EPS)
    log = Path(cfg["compute"]["artifacts_dir"]) / run_id(name, SEED, cfg["label_mode"]) / "rounds.jsonl"

    failures, told = Counter(), 0

    def tick(sec: float) -> None:
        nonlocal seen, told
        if failures.n > told:
            told = failures.n
            s.line(s("resume"))
        rows = [r for r in read_rows(log) if r["round"] > 0]
        for r in (r for r in rows if r["round"] > seen):           # a resumed run repeats the rounds after its checkpoint
            val = s("val", v=r["val_loss"]) if r.get("val_loss") is not None else ""
            s.line(f"{bar(r['round'], n)}  " + s("round", r=r["round"], n=n, k=len(r["client_steps"]), kb=r["bytes"] / 1e3, val=val))
        seen = max([seen] + [r["round"] for r in rows])
        s.status(f"{spin(sec)}  " + s("training" if rows else "starting"))

    sa = secagg.secagg_spec(cfg)
    source = logging.getLogger("ppfeddata.fl.run")
    source.addHandler(failures)                                     # also keeps the English warning off the screen
    try:
        m = watch(lambda: run_fl(cfg, SEED, name, target_eps=EPS, secagg=sa, **kw), tick)["summary"]
    finally:
        source.removeHandler(failures)
    s.good(s("cvae_done", r=m["rounds_done"], s=m["fl_total_s"], mb=m["bytes_per_round"] / 1e6, v=m["final_val_loss"]))
    s.line("    " + s("clip", ok=s("yes" if m["secagg"]["clip"]["ok"] else "no")))
    s.line()
    s.line(s("cvae_privacy", eps=m["dp"]["eps_max"], delta=m["dp"]["delta"]))


def run_mg(s: Screen, cfg: dict[str, Any]):
    import yaml

    from ppfeddata.eval.runs import run_id
    from ppfeddata.fl import mg_app
    from ppfeddata.tune_marginal import BEST_PATH

    s.step("mg", eps=EPS)
    best = yaml.safe_load(BEST_PATH.read_text(encoding="utf-8"))["searches"][f"eps{EPS:g}"]["best"]
    rdir, seen = Path(cfg["compute"]["artifacts_dir"]) / run_id(MG_NAME, SEED, cfg["label_mode"]), 0
    log = rdir / "fl.log"

    def tick(sec: float) -> None:
        nonlocal seen
        rows = read_rows(rdir / "mg_rounds.jsonl")
        for r in rows[seen:]:
            s.good(s("release", name=s(r["stage"]), n=r["n_values"], kb=(r["bytes_up"] + r["bytes_down"]) / 1e3, s=r["seconds"]))
            d = r["max_abs_diff_vs_exact_sum"]
            s.line("    " + s("exact", ok=s("yes" if d == 0 else "no"), d=d))
        seen = len(rows)
        begun = log.exists() and "Secure aggregation commencing" in log.read_text(encoding="utf-8", errors="replace")
        s.status(f"{spin(sec)}  " + s("masking" if begun else "starting"))

    def failed() -> None:
        nonlocal seen
        seen = 0
        (rdir / "mg_rounds.jsonl").unlink(missing_ok=True)
        s.line(s("again"))

    model = retry(lambda: watch(lambda: mg_app.run(cfg, SEED, MG_NAME, EPS, int(best["bins"]), best["split"], "skellam", resume=False), tick), failed)["model"]
    s.clear()
    s.line()
    s.line(s("mg_done", eps=model.info["eps"], one=model.info["eps_one_honest"], delta=float(cfg["dp"]["delta"]), k=int(cfg["fl"]["num_clients"])))
    return model


def show_packets(s: Screen, cfg: dict[str, Any], table, seconds: float, filename: str) -> None:
    s.line(s("generated", n=len(table), per=PER_CLASS, s=seconds))
    s.line()
    first = table.groupby("label", sort=False).head(1)[[c for c in SHOWN if c in table.columns]].astype(object)
    for ln in first.where(first.notna(), "-").to_string(index=False).splitlines():
        s.line(ln)
    out = Path(cfg["compute"]["artifacts_dir"]) / filename
    table.to_csv(out, index=False)
    s.line()
    s.good(s("saved", path=out.as_posix()))


def show_cvae_samples(s: Screen, cfg: dict[str, Any], assets) -> None:
    from ppfeddata import demo_lib as dl

    s.step("generate_cvae")
    s.line(s("residual"))
    name = cvae_run(cfg)[0]
    g = dl.Generator(f"M3-eps{EPS:g}", "CVAE (M3)", name, "m3", dp=True, secagg=True, federated=True, eps_target=EPS)
    t0 = time.perf_counter()
    out = dl.sample(cfg, g, SEED, None, PER_CLASS, SEED, "plain", assets=assets)
    show_packets(s, cfg, out.table, time.perf_counter() - t0, "synthetic_packets_cvae.csv")


def show_mg_samples(s: Screen, cfg: dict[str, Any], assets, model) -> None:
    from ppfeddata.demo_lib import readable_table
    from ppfeddata.models import marginal as mg

    s.step("generate")
    t0 = time.perf_counter()
    X, y = mg.sample(model, assets.schema, [PER_CLASS] * len(assets.classes), SEED)
    table = readable_table(X, y, assets.pre, assets.classes)
    show_packets(s, cfg, table, time.perf_counter() - t0, "synthetic_packets_mg.csv")


def show_recorded(s: Screen, summary, cvae_name: str) -> None:
    s.step("recorded")
    rows = [("real", "B0-rf"), ("syn_mg", f"{MG_NAME}-TSTR-rf"), ("syn_cvae", f"{cvae_name}-plain-TSTR-rf")]
    have = {} if summary is None else {r["config"]: r for r in summary.to_dict("records")}
    rows = [(k, have[c]) for k, c in rows if c in have]
    if not rows:
        s.line(s("no_summary"))
        return
    s.line(s("recorded_note", n=int(rows[0][1]["n_seeds"])))
    s.line()
    s.line(s.paint(s("recorded_head"), "1"))
    for k, r in rows:
        s.line(f"  {s(k):<46}{r['macro_f1_mean']:.3f} ± {r['macro_f1_std']:.3f}  " + s.paint("█" * round(20 * r["macro_f1_mean"]), "34"))
    s.line()
    s.line(s("recorded_end"))


def demo_cfg(cfg: dict[str, Any]) -> dict[str, Any]:
    """The study's configuration with the output folder and the run ledger moved to `OUT_DIR`."""
    return {**cfg, "compute": {**cfg["compute"], "artifacts_dir": OUT_DIR, "runs_csv": f"{OUT_DIR}/runs.csv"}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Live terminal demo of PP-FedData (English or Vietnamese)")
    ap.add_argument("--lang", choices=sorted(TEXT), default=None, help="skip the language menu")
    ap.add_argument("--only", choices=["mg", "cvae"], default=None, help="one generator only (default: both)")
    ap.add_argument("--no-pause", action="store_true", help="do not wait for Enter between the steps")
    ap.add_argument("--wait", type=float, default=0.0, metavar="SECONDS", help="instead of Enter, go on after this many seconds")
    ap.add_argument("--config", default=None)
    a = ap.parse_args(argv)
    for st in (sys.stdout, sys.stdin):
        if hasattr(st, "reconfigure"):
            st.reconfigure(encoding="utf-8")
    if os.name == "nt":
        os.system("")                                           # turns on ANSI colours in the Windows console
    warnings.filterwarnings("ignore", message="Optimal order is the largest alpha")     # Opacus accountant, clutters the screen
    interactive = sys.stdin.isatty()
    lang = a.lang or (choose_language() if interactive else "en")
    s = Screen(lang, {None: 7, "mg": 5, "cvae": 5}[a.only], interactive and not a.no_pause, a.wait)
    os.chdir(ROOT)                                              # the paths of the config are relative to the repository root
    t0 = time.perf_counter()
    print("\n  " + s.paint(s("title"), "1") + "\n  " + s("note", seed=SEED, out=OUT_DIR), flush=True)

    from ppfeddata import demo_lib as dl
    from ppfeddata.data.preprocess import processed_dir
    from ppfeddata.eval.runs import run_id
    from ppfeddata.utils import load_config

    study = load_config(a.config)
    cfg = demo_cfg(study)
    if not (processed_dir(cfg) / "train.npz").exists():
        s.line(s("missing", path=processed_dir(cfg)))
        return 1
    Path(OUT_DIR).mkdir(parents=True, exist_ok=True)
    for name in (cvae_run(cfg)[0], MG_NAME):                           # only the demo's own runs, so that every demo trains again
        shutil.rmtree(Path(OUT_DIR) / run_id(name, SEED, cfg["label_mode"]), ignore_errors=True)
    try:
        assets = dl.load_assets(cfg)
        show_data(s, assets)
        show_clients(s, cfg, assets)
        if a.only != "mg":
            run_cvae(s, cfg)
            show_cvae_samples(s, cfg, assets)
        if a.only != "cvae":
            show_mg_samples(s, cfg, assets, run_mg(s, cfg))
        show_recorded(s, dl.load_summary(study), cvae_run(study)[0])
    except KeyboardInterrupt:
        s.line(s("stopped"))
        return 130
    except RuntimeError as e:
        s.line(s.paint(s("failed", e=e), "31"))
        return 1
    sec = int(time.perf_counter() - t0)
    print()
    s.good(s("end", m=sec // 60, s=sec % 60))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:                                   # Ctrl+C in the language menu or while loading
        print()
        raise SystemExit(130)
