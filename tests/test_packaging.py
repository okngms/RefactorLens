"""Yayınlanan paketin sözleşmesini koruyan testler.

Buradaki hatalar yalnızca **PyPI'da** görünür: paket kurulur, README render
edilir, kimse bir şeyin kırıldığını fark etmez. v1.0.0'da README'de bir
`<user>` placeholder'ı ve dokümanlara giden göreli linkler yayınlandı; göreli
linkler PyPI sayfasında 404 verir çünkü orada depo ağacı yoktur.

Bu yüzden yayın öncesi elle kontrol edilen şeyler burada testtir.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from rlens import __version__

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def readme() -> str:
    return (ROOT / "README.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def pyproject() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


class TestVersion:
    """Sürüm numarası tek kaynaktan gelir."""

    def test_version_is_semver(self):
        assert re.fullmatch(r"\d+\.\d+\.\d+", __version__), __version__

    def test_pyproject_reads_the_version_from_the_package(self, pyproject):
        # İki yerde elle tutulan bir sürüm numarası er geç ayrışır ve wheel,
        # kendi raporlarının `rlens_version` alanıyla çelişir.
        assert pyproject["project"]["dynamic"] == ["version"]
        assert pyproject["tool"]["hatch"]["version"]["path"] == "src/rlens/__init__.py"


class TestReadmeSurvivesPyPI:
    """README, depo ağacı olmayan bir yerde render edilir."""

    def test_no_unfilled_placeholders(self, readme):
        assert "<user>" not in readme

    def test_every_link_is_absolute(self, readme):
        # PyPI göreli yolu çözemez: `](FINDINGS.md)` orada 404'tür.
        relative = [
            url
            for url in re.findall(r"\]\(([^)]+)\)", readme)
            if not url.startswith(("http://", "https://", "#", "mailto:"))
        ]
        assert relative == []

    def test_the_install_name_is_the_distribution_name(self, readme, pyproject):
        name = pyproject["project"]["name"]
        assert f"pipx install {name}" in readme

    def test_no_box_drawing_characters(self, readme):
        # 3.2.0'ın PyPI sayfasında kutu çizgileri metin satırlarından kısa kaldı,
        # sütunlar kaydı. Tablolar Markdown tablosu olarak yazılır.
        assert re.findall(r"[\u2500-\u257f]", readme) == []


class TestChangelog:
    """Yayınlanan her sürümün CHANGELOG'da bir girdisi var.

    v2.0.0'dan sonra metrik değerleri şema değişmeden de değişti (uygulama
    düzeltmeleri); bunu kullanıcıya söyleyen tek yer CHANGELOG. Sürüm artıp
    girdi yazılmazsa değişiklik PyPI'da sessizce yayınlanır.
    """

    def test_current_version_is_the_first_entry(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        first = re.search(r"^## (\d+\.\d+\.\d+)", changelog, re.MULTILINE)
        assert first is not None
        assert first.group(1) == __version__

    def test_no_section_sits_above_the_current_version(self):
        # Yayın commit'inde "Unreleased" kalırsa o maddeler sürümsüz yayımlanır.
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        top = re.search(r"^## (.+)$", changelog, re.MULTILINE).group(1)
        assert top == "Unreleased" or re.fullmatch(
            rf"{re.escape(__version__)} — \d{{4}}-\d{{2}}-\d{{2}}", top
        )

    def test_every_link_is_absolute(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        relative = [
            url
            for url in re.findall(r"\]\(([^)]+)\)", changelog)
            if not url.startswith(("http://", "https://", "#"))
        ]
        assert relative == []


class TestActionTag:
    @pytest.mark.parametrize("page", ["README.md", "action/README.md"])
    def test_the_example_uses_the_current_version(self, page):
        text = (ROOT / page).read_text(encoding="utf-8")
        assert re.findall(r"RefactorLens/action@(\S+)", text) == [f"v{__version__}"]


class TestPackagedMetadata:
    def test_the_cli_entry_point_exists(self, pyproject):
        assert pyproject["project"]["scripts"]["rlens"] == "rlens.cli:main"

    def test_readme_is_the_long_description(self, pyproject):
        # `readme` alanı düşerse PyPI sayfası boş çıkar ve bu, yayınlanana
        # kadar hiçbir yerde görünmez.
        assert pyproject["project"]["readme"] == "README.md"

    @pytest.mark.parametrize("raw", ["bench/results", "experiments/runs", "experiments/*/runs"])
    def test_raw_experiment_records_stay_out_of_the_sdist(self, pyproject, raw):
        assert raw in pyproject["tool"]["hatch"]["build"]["targets"]["sdist"]["exclude"]

    def test_the_agent_definitions_stay_out_of_the_sdist(self, pyproject):
        assert ".claude" in pyproject["tool"]["hatch"]["build"]["targets"]["sdist"]["exclude"]


@pytest.fixture(scope="module")
def steps():
    """`publish.yml` yayın işinin adımları."""
    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/publish.yml").read_text("utf-8"))
    return workflow["jobs"]["publish"]["steps"]


class TestPublishGuard:
    """Yayın işi, tag ile `__version__` uyuşmazsa derlemeden önce durur.

    Bir sürüm numarası PyPI'da bir kez kullanılır; yanlış numarayla çıkan paket
    geri alınamaz. Adım betiği bash varsa gerçekten çalıştırılır.
    """

    def test_the_check_runs_before_the_build(self, steps):
        names = [step.get("name", "") for step in steps]
        assert names.index("Check the tag matches __version__") < names.index("Build")

    @pytest.mark.parametrize(("tag", "passes"), [(f"v{__version__}", True), ("v0.0.0", False)])
    def test_the_check_script(self, steps, tag, passes, tmp_path):
        import os
        import shutil
        import subprocess
        import sys

        bash = shutil.which("bash")
        if bash is None:
            pytest.skip("bash is not available")
        script = next(s for s in steps if s.get("name") == "Check the tag matches __version__")
        path = tmp_path / "check.sh"
        path.write_text(script["run"], encoding="utf-8", newline="\n")
        env = {
            **os.environ,
            "GITHUB_REF_NAME": tag,
            "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
        }
        done = subprocess.run(
            [bash, str(path)], cwd=ROOT, env=env, capture_output=True, text=True, check=False
        )
        assert (done.returncode == 0) is passes
        if not passes:
            assert f"tag {tag} but __version__ is {__version__}" in done.stdout
