"""The orientation documents (docs/ARCHITECTURE*.md, AGENTS.md and the README of each folder) name only modules, files and commands that exist, and the
folder READMEs list every module, configuration file and committed result, so they cannot silently fall behind the code."""
import re
import subprocess
from pathlib import Path

import pytest

from ppfeddata.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "ppfeddata"
DOCS = [ROOT / "docs" / "ARCHITECTURE.md", ROOT / "docs" / "ARCHITECTURE.vi.md", PKG / "README.md", ROOT / "configs" / "README.md",
        ROOT / "results" / "README.md", ROOT / "tests" / "README.md", ROOT / "demo" / "README.md", ROOT / "artifacts" / "README.md",
        ROOT / "notebooks" / "README.md", ROOT / ".streamlit" / "README.md", ROOT / ".githooks" / "README.md",
        ROOT / ".claude" / "README.md", ROOT / "data" / "README.md", ROOT / "AGENTS.md",
        ROOT / "docs" / "USAGE.md", ROOT / "docs" / "USAGE.vi.md"]
USAGE = [ROOT / "docs" / "USAGE.md", ROOT / "docs" / "USAGE.vi.md"]
HISTORY = [ROOT / "docs" / f"{name}{lang}.md" for name in ("PP-FedData_Implementation_Spec", "SPEC_DEVIATIONS") for lang in ("", ".vi")]   # links only: they name past files too
NOT_COMMITTED = ("data/", "artifacts/", "configs/local.yaml", "results/runs.csv", "results/summary.csv")
COMMANDS = set(build_parser()._subparsers._group_actions[0].choices)


def _tracked(prefix: str) -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files", prefix], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout (e.g. a clean copy without .git): the committed files are unknown")
    return [p for p in out.splitlines() if p]


def _code(md: Path) -> list[str]:
    return re.findall(r"`([^`\n]+)`", md.read_text(encoding="utf-8"))


@pytest.mark.parametrize("md", DOCS + HISTORY, ids=lambda p: str(p.relative_to(ROOT)))
def test_links_resolve(md):
    for target in re.findall(r"\]\(([^)#\s]+)\)", md.read_text(encoding="utf-8")):
        if not target.startswith("http"):
            assert "\\" not in target and (md.parent / target).exists(), f"{md.name}: {target}"


@pytest.mark.parametrize("md", DOCS, ids=lambda p: str(p.relative_to(ROOT)))
def test_named_paths_exist(md):
    for c in _code(md):
        c = c.strip()
        if " " in c or "<" in c or c.startswith(NOT_COMMITTED) or c.endswith(("/*", "/")) and not c.rstrip("/*"):
            continue
        if re.fullmatch(r"(configs|results|src|demo|docs|tests|tools)/[\w./*-]+", c):
            assert list(ROOT.glob(c.rstrip("/"))), f"{md.name}: {c}"
        elif re.fullmatch(r"(data|checks|eval|models|fl)/[\w*]+\.py|[\w*]+\.py", c) and md.parent != ROOT / "tests":
            hits = list(PKG.glob(c)) + list((ROOT / "demo").glob(c)) + list((ROOT / "tests").glob(c))
            assert hits, f"{md.name}: {c}"


def test_package_readme_lists_every_module():
    text = (PKG / "README.md").read_text(encoding="utf-8")
    named = set(re.findall(r"`([\w/]+\.py)`", text))
    for p in sorted(PKG.rglob("*.py")):
        rel = p.relative_to(PKG).as_posix()
        if "__pycache__" in rel or (rel.endswith("__init__.py") and "/" in rel):
            continue
        assert rel in named, f"src/ppfeddata/README.md does not list {rel}"


def test_results_readme_lists_every_committed_result():
    text = (ROOT / "results" / "README.md").read_text(encoding="utf-8")
    for f in _tracked("results"):
        rel = f[len("results/"):]
        if rel.startswith("repro/") or rel == ".gitkeep" or rel == "README.md":
            continue
        name = rel.split("/", 1)[1] if rel.startswith(("reports/", "figures/")) else rel
        assert f"`{name}`" in text, f"results/README.md does not list {rel}"


def test_configs_readme_lists_every_configuration_file():
    text = (ROOT / "configs" / "README.md").read_text(encoding="utf-8")
    for f in _tracked("configs"):
        rel = f[len("configs/"):]
        if rel == "README.md":
            continue
        assert (f"`{rel}`" in text) or (rel.startswith("exp/") and "`exp/*.yaml`" in text), f"configs/README.md does not list {rel}"


@pytest.mark.parametrize("name", ["results/README.md", "configs/README.md", "artifacts/README.md"])
def test_the_commands_named_as_producers_exist(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    producers, in_table = False, False
    for row in text.splitlines():
        if not re.fullmatch(r"\|.+\|", row):
            in_table = False
            continue
        cells = [c.strip() for c in row.strip("|").split("|")]
        if not in_table:                                     # the header row: only the tables whose second column names the producer
            in_table, producers = True, len(cells) >= 3 and cells[1] in ("Command", "Written by")
            continue
        if not producers or set(cells[1]) <= set("-"):
            continue
        for cmd in re.findall(r"`([a-z][\w-]*)(?:\s[^`]*)?`", cells[1]):
            assert cmd in COMMANDS, f"{name}: {cmd} is not a CLI command ({row[:80]})"


@pytest.mark.parametrize("md", USAGE, ids=lambda p: p.name)
def test_every_command_line_of_the_usage_guide_parses(md):
    """Each `python -m ppfeddata.cli ...` line of the usage guide (code blocks and table cells) is accepted by the real parser: a renamed command
    or option fails here instead of in a reader's terminal."""
    import shlex
    lines = re.findall(r"^python -m ppfeddata\.cli ([^#\n]*)", md.read_text(encoding="utf-8"), flags=re.M)
    lines += re.findall(r"`python -m ppfeddata\.cli ([^`]+)`", md.read_text(encoding="utf-8"))
    assert len(lines) >= 15, lines
    for args in lines:
        argv = shlex.split(args)
        if "--help" in argv:
            assert argv[0] == "--help"
            continue
        ns = build_parser().parse_args(argv)
        assert ns.command in COMMANDS, args


def _slug(heading: str) -> str:
    """The address GitHub gives a heading."""
    return re.sub(r"[^\w -]", "", re.sub(r"<[^>]+>|`", "", heading).strip().lower()).replace(" ", "-")


@pytest.mark.parametrize("md", [ROOT / "README.md", ROOT / "README.vi.md"] + DOCS + HISTORY, ids=lambda p: str(p.relative_to(ROOT)))
def test_links_inside_a_document_resolve(md):
    text = md.read_text(encoding="utf-8")
    known = {_slug(h) for h in re.findall(r"^#+ (.+)$", text, re.M)} | set(re.findall(r'<a id="([^"]+)"', text))
    assert not set(re.findall(r"\]\(#([^)]+)\)", text)) - known


@pytest.mark.parametrize("name", ["SPEC_DEVIATIONS.md", "SPEC_DEVIATIONS.vi.md"])
def test_every_full_text_of_the_log_has_a_link_from_its_row_and_one_back(name):
    text = (ROOT / "docs" / name).read_text(encoding="utf-8")
    parts = re.split(r"^#{2,4} (.+)\n", text, flags=re.M)
    full = {h.strip(): body.strip().split("\n")[-1] for h, body in zip(parts[1::2], parts[2::2]) if re.search(rf"^#### {re.escape(h)}$", text, re.M)}
    rows = {m[1]: m[0] for m in re.finditer(r"^\| ([^|]+?) \|.*$", text, re.M) if "](#" in m[0]}
    assert full and set(full) == set(rows)
    for code, last in full.items():
        s = _slug(code)
        assert f'| <a id="row-{s}"></a>' in rows[code] and f"](#{s})" in rows[code], code
        assert re.fullmatch(rf"\[[^\]]+\]\(#row-{re.escape(s)}\)", last), code
    assert text.count("](#row-") == len(full)                                              # one link back per full text, none elsewhere


def test_the_usage_guide_and_its_translation_mirror_each_other():
    """Same line count, same headings level by level, same code blocks (comments aside) and the same commands in the same order."""
    en, vi = (p.read_text(encoding="utf-8").splitlines() for p in USAGE)
    assert len(en) == len(vi)
    kind = lambda s: re.match(r"(#+ |\|---|\||```\w*|- |\d+\. |   - |)", s).group(1)      # noqa: E731
    assert [kind(a) for a in en] == [kind(b) for b in vi]
    cmds = lambda ls: [re.sub(r"\s+#.*", "", s).rstrip() for s in ls if s.startswith("python -m ppfeddata.cli")]      # noqa: E731
    assert cmds(en) == cmds(vi)


def test_tests_readme_lists_every_test_file():
    text = (ROOT / "tests" / "README.md").read_text(encoding="utf-8")
    for p in sorted((ROOT / "tests").glob("test_*.py")):
        assert f"`{p.name}`" in text, f"tests/README.md does not list {p.name}"


@pytest.mark.parametrize("name", ["README.md", "README.vi.md"])
def test_the_long_sections_of_the_main_readmes_fold(name):
    """The look-up sections are folded under their heading, the important ones never (C.21). A heading inside `<summary>` would put GitHub's link icon on the triangle (C.27);
    without the blank line after the summary GitHub shows the Markdown inside as plain text."""
    text = (ROOT / name).read_text(encoding="utf-8")
    heads = re.findall(r"^## .+$", text, re.M)
    folds = re.findall(r"^(## .+)\n\n<details>\n<summary>[^<#\n]+</summary>\n\n", text, re.M)
    assert [heads.index(h) for h in folds] == [3, 4, 6, 7, 8, 9, 10, 11, 12]
    assert not [s for s in re.findall(r"<summary>(.*?)</summary>", text, re.S) if "#" in s or "<h" in s]
    for h in folds:
        part = text.split(f"\n\n{h}\n\n<details>\n")[1].split("\n## ")[0]
        assert part.rstrip().endswith("\n\n</details>") and part.count("</details>") == part.count("<details>") + 1, h
