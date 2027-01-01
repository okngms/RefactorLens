"""README ve kullanıcı belgeleri koddan ayrışmaz.

Denetlenenler: komut tablosu ve seçenekler CLI ile birebir, YAML örnekleri
gerçek yükleyiciden geçiyor, `docs/commands.md`'deki varsayılanlar koddaki
varsayılanlar, örnek çıktı bugünkü çıktı, depo içi bağlantılar ve başlık
çapaları var olan hedeflere gidiyor.
"""

from __future__ import annotations

import re
import warnings
from pathlib import Path

import pytest
import typer
import yaml
from typer.testing import CliRunner

from rlens.cli import app
from rlens.config import DEFAULTS, load_config

ROOT = Path(__file__).resolve().parent.parent
PAGES = ("README.md", "docs/metrics.md", "docs/commands.md", "docs/research.md")
REPOSITORY = re.compile(r"https://github\.com/okngms/RefactorLens/(?:blob|tree)/main/")
FENCE = re.compile(r"^```(\w*)\n(.*?)^```$", re.MULTILINE | re.DOTALL)


def read(page: str) -> str:
    return (ROOT / page).read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """`heading` satırından, aynı ya da üst düzeyde sonraki başlığa kadar."""
    level = len(heading) - len(heading.lstrip("#"))
    start = text.index(f"\n{heading}\n") + len(heading) + 2
    rest = FENCE.sub(lambda block: re.sub(r"(?m)^#", " ", block.group(0)), text[start:])
    end = re.search(rf"(?m)^#{{1,{level}}} ", rest)
    return text[start:][: end.start()] if end else text[start:]


def commands() -> dict[str, object]:
    """Çalıştırılabilir bütün komutlar: `scan`, `baseline update`, ..."""
    found = {}
    for name, command in typer.main.get_command(app).commands.items():
        children = getattr(command, "commands", None)
        if children:
            found |= {f"{name} {child}": item for child, item in children.items()}
        else:
            found[name] = command
    return found


def options(command) -> set[str]:
    names = {o for p in command.params if p.param_type_name == "option" for o in p.opts}
    return {name for name in names if name.startswith("--")} - {"--help"}


def yaml_blocks() -> list:
    found = []
    for page in PAGES:
        blocks = [body for language, body in FENCE.findall(read(page)) if language == "yaml"]
        found += [pytest.param(b, id=f"{page}-{i}") for i, b in enumerate(blocks, 1)]
    return found


class TestCommands:
    def test_the_readme_table_lists_exactly_the_registered_commands(self):
        table = section(read("README.md"), "## Commands")
        listed = re.findall(r"^\| \[?`rlens ([\w-]+)`", table, re.MULTILINE)
        assert listed == list(typer.main.get_command(app).commands)

    @pytest.mark.parametrize("name", commands())
    def test_the_option_table_is_complete(self, name):
        rows = re.findall(r"^\| (`-.*?) \|", section(read("docs/commands.md"), f"## {name}"), re.M)
        listed = {option for row in rows for option in re.findall(r"`(--[\w-]+)`", row)}
        assert listed == options(commands()[name])

    @pytest.mark.parametrize("page", PAGES)
    def test_every_example_uses_real_commands_and_options(self, page):
        known = commands()
        for language, body in FENCE.findall(read(page)):
            for line in body.splitlines() if language == "bash" else ():
                call = line.split("#")[0].split(" > ")[0].strip()
                if not call.startswith("rlens "):
                    continue
                words = call.split()[1:]
                name = " ".join(words[:2]) if " ".join(words[:2]) in known else words[0]
                assert name in known, line
                used = {word.split("=")[0] for word in words if word.startswith("--")}
                assert used <= options(known[name]), line


class TestYaml:
    @pytest.mark.parametrize("body", yaml_blocks())
    def test_every_example_loads_without_a_warning(self, body, tmp_path):
        if "jobs:" in body:
            assert "action@" in body and yaml.safe_load(body)["jobs"]
            return
        path = tmp_path / "rlens.yaml"
        path.write_text(body, encoding="utf-8")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert load_config(path).loaded_from_file

    def test_the_full_reference_is_the_defaults(self):
        text = section(read("docs/commands.md"), "## Configuration")
        first = next(body for language, body in FENCE.findall(text) if language == "yaml")
        documented = yaml.safe_load(first)
        # Etkisiz oldukları metinde ayrıca söylenir.
        expected = {**DEFAULTS, "arch": dict(DEFAULTS["arch"])}
        for key in ("conventions", "min_confidence"):
            del expected["arch"][key]
            assert f"`arch.{key}`" in text
        assert documented == expected

    def test_the_threshold_table_is_the_defaults(self):
        rows = re.findall(
            r"^\| `(\w+)` \| \w+ \| (\d+) \| (\d*) ?\|$",
            section(read("docs/metrics.md"), "## Thresholds"),
            re.MULTILINE,
        )
        documented = {
            name: {"warn": int(warn)} | ({"critical": int(critical)} if critical else {})
            for name, warn, critical in rows
        }
        assert documented == {k: v for k, v in DEFAULTS["thresholds"].items() if k != "by_layer"}


class TestSampleOutput:
    def test_the_tables_in_the_readme_are_what_scan_prints(self, monkeypatch):
        monkeypatch.setenv("COLUMNS", "100")
        project = ROOT / "examples" / "messy_project"
        output = CliRunner().invoke(app, ["scan", str(project), "--no-report"]).output

        # Terminal kutu çizer, README Markdown tablosu kullanır; hücreler karşılaştırılır.
        def cells(line: str) -> list[str]:
            return [cell.strip(" `") for cell in re.split(r"[│┃|]", line)[1:-1]]

        printed = [cells(line) for line in output.splitlines() if line.startswith(("│", "┃"))]
        sample = section(read("README.md"), "## Reading the output")
        tables, found, _ = sample.partition("8 items over threshold.")
        rows = [cells(line) for line in tables.splitlines() if re.match(r"\| ", line)]
        assert len(rows) == 15
        # Modül tablosu README'de yok; kalanı aynı sırada ve eksiksiz.
        assert rows == printed[:15]
        assert found and found in output


def anchors(text: str) -> set[str]:
    """GitHub'ın başlıklardan ürettiği çapalar."""
    found: set[str] = set()
    for title in re.findall(r"^#+ (.+)$", FENCE.sub("", text), re.MULTILINE):
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).strip().lower()
        slug = re.sub(r"[^\w\- ]", "", title).replace(" ", "-")
        name, count = slug, 0
        while name in found:
            count += 1
            name = f"{slug}-{count}"
        found.add(name)
    return found


def broken_links(page: str) -> list[str]:
    broken = []
    for url in re.findall(r"\]\(([^)\s]+)\)", FENCE.sub("", read(page))):
        inside = REPOSITORY.sub("", url)
        if inside == url and re.match(r"[a-z]+:", url):
            continue  # depo dışı
        path, _, anchor = inside.partition("#")
        base = ROOT if inside != url else (ROOT / page).parent
        target = (base / path).resolve() if path else ROOT / page
        found = target.exists() and target.is_relative_to(ROOT)
        if not found or (anchor and anchor not in anchors(target.read_text(encoding="utf-8"))):
            broken.append(url)
    return broken


class TestLinks:
    @pytest.mark.parametrize("page", PAGES)
    def test_links_and_anchors_resolve(self, page):
        assert broken_links(page) == []

    def test_a_wrong_anchor_is_caught(self):
        assert "scan" in anchors(read("docs/commands.md"))
        assert "bench-run" in anchors(read("docs/commands.md"))
        assert "scna" not in anchors(read("docs/commands.md"))
