"""`advise` ve `loop`: modele gerçekten giden metin, `--dry-run`'ın gösterdiğidir.

`--dry-run` doğru metni basarken gerçek çağrı mimari bloğu ve hesaplama kurallarını
düşürüyordu (v2.0.0-3.1.0); yalnızca dry-run'a bakan testler bunu göremedi. `loop`'ta
tersi vardı: mimari blok gönderiliyor ama gösterilmiyordu (v3.0.0-3.1.0). Buradaki
testler sahte sağlayıcının **aldığı** metne bakar.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
from git_history_support import commit, init, isolate_git
from rich.console import Console
from typer.testing import CliRunner

import rlens.cli as cli
from rlens.cli import app

runner = CliRunner()

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

ARCH_BLOCK = "## Architectural context"
RULES_BLOCK = "## How these metrics are computed"
SCHEMA_FIELD = "target_layer_after"
HISTORY_BLOCK = "## Change history"

FLAG_SETS = [
    [],
    ["--no-arch-context"],
    ["--metric-rules"],
    ["--no-arch-context", "--metric-rules"],
    ["--by", "hotspot"],
    ["--by", "hotspot", "--no-arch-context", "--metric-rules"],
]


def _reply(**fields) -> str:
    suggestion = {
        "title": "Split it",
        "rationale_metric_link": ["WMC"],
        "expected_effect": [{"metric": "WMC", "direction": "down"}],
        "sketch": "Move the methods.",
        **fields,
    }
    return json.dumps({"diagnosis": "Too much.", "suggestions": [suggestion], "risk_notes": ""})


class FakeProvider:
    """Aldığı (sistem, kullanıcı) metinlerini saklar; son yanıt tekrarlanır."""

    # Önbellek anahtarı sağlayıcının adını içerir; config'teki adla aynı olmalı.
    name = "groq"

    def __init__(self, *replies: str):
        self.replies = list(replies) or [_reply()]
        self.calls: list[tuple[str, str]] = []

    def generate(self, system, user, config, temperature=0.2):
        self.calls.append((system, user))
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


@pytest.fixture
def layered(tmp_path):
    """Kopya: gerçek koşu projenin yanına önbellek yazar."""
    target = tmp_path / "layered"
    shutil.copytree(
        EXAMPLES / "layered_project",
        target,
        ignore=shutil.ignore_patterns("__pycache__", ".rlens-cache", "reports"),
    )
    return target


@pytest.fixture
def unlayered(tmp_path):
    """Katman beyanı olmayan proje."""
    target = tmp_path / "unlayered"
    shutil.copytree(
        EXAMPLES / "messy_project",
        target,
        ignore=shutil.ignore_patterns("__pycache__", ".rlens-cache", "reports"),
    )
    return target


@pytest.fixture
def send(monkeypatch, tmp_path):
    """Komutu sahte sağlayıcıyla koşar. Ağ, anahtar ve `.env` yok."""
    # Dar uçbirim: gösterilen istem genişlikten etkilenmemeli.
    monkeypatch.setattr(cli, "console", Console(width=80))
    monkeypatch.setattr(cli, "load_env_file", lambda path: None)
    monkeypatch.setattr(cli, "check_ready", lambda adapter, config: None)

    def run(project: Path, *flags: str, provider: FakeProvider | None = None):
        if "hotspot" in flags and not (project / ".git").exists():
            if shutil.which("git") is None:
                pytest.skip("git is not installed")
            isolate_git(monkeypatch, tmp_path / "gitconfig")
            commit(init(project))
        provider = provider or FakeProvider()
        monkeypatch.setattr(cli, "get_provider", lambda config: provider)
        result = runner.invoke(app, ["advise", str(project), "--model", "m", *flags])
        assert result.exit_code == 0, result.output
        return provider, result.output

    return run


def _shown(output: str) -> list[tuple[str, str]]:
    """Dry-run çıktısındaki (sistem, kullanıcı) metinleri."""
    pairs = []
    for part in output.split("--- system ---\n")[1:]:
        system, user = part.split("--- user ---\n")
        # Sonraki hedefin başlığı: boş satır, ad, "~N tokens", boş satır.
        user = re.sub(r"\n\n[^\n]+\n~\d+ tokens\n\n\Z", "\n", user)
        pairs.append((system.rstrip("\n"), user.rstrip("\n")))
    return pairs


def _stripped(calls: list[tuple[str, str]]) -> list[tuple[str, str]]:
    return [(system.rstrip("\n"), user.rstrip("\n")) for system, user in calls]


class TestSentIsWhatDryRunShows:
    @pytest.mark.parametrize("flags", FLAG_SETS, ids=lambda f: " ".join(f) or "default")
    @pytest.mark.parametrize("name", ["layered", "unlayered"])
    def test_same_text(self, name, flags, request, send):
        project = request.getfixturevalue(name)
        _, output = send(project, "--dry-run", *flags)
        provider, _ = send(project, "--no-report", *flags)

        shown = _shown(output)
        assert len(shown) >= 2
        assert _stripped(provider.calls) == shown

        # İki yol birlikte yanlış olmasın: bloklar beklendiği gibi var ya da yok.
        users = [user for _, user in provider.calls]
        has_arch = name == "layered" and "--no-arch-context" not in flags
        assert all((ARCH_BLOCK in user) is has_arch for user in users)
        assert all((SCHEMA_FIELD in user) is has_arch for user in users)
        assert all((RULES_BLOCK in user) is ("--metric-rules" in flags) for user in users)
        assert all((HISTORY_BLOCK in user) is ("hotspot" in flags) for user in users)

    @pytest.mark.parametrize("flags", FLAG_SETS, ids=lambda f: " ".join(f) or "default")
    def test_dry_run_finds_the_answers_of_a_real_run(self, layered, send, flags):
        _, before = send(layered, "--dry-run", *flags)
        assert "already cached" not in before
        provider, _ = send(layered, "--no-report", *flags)
        _, after = send(layered, "--dry-run", *flags)
        count = len(provider.calls)
        assert f"{count} of {count} prompt(s) already cached" in after

    def test_other_flags_do_not_reuse_the_answer(self, layered, send):
        send(layered, "--no-report")
        _, output = send(layered, "--dry-run", "--metric-rules")
        assert "already cached" not in output
        _, output = send(layered, "--dry-run", "--by", "hotspot")
        assert "already cached" not in output


class TestLoopSendsWhatDryRunShows:
    @pytest.mark.parametrize(
        ("name", "target"),
        [
            ("layered", "src.services.order_service:OrderService"),
            ("unlayered", "god:OrderManager"),
        ],
    )
    def test_first_request(self, name, target, request, send, monkeypatch):
        project = request.getfixturevalue(name)
        # Öneri yok: döngü ilk istekten sonra durur, git ve patch gerekmez.
        provider = FakeProvider(json.dumps({"diagnosis": "", "suggestions": []}))
        monkeypatch.setattr(cli, "get_provider", lambda config: provider)
        command = ["loop", str(project), "--target", target, "--model", "m"]

        dry_run = runner.invoke(app, [*command, "--dry-run"])
        assert dry_run.exit_code == 0, dry_run.output
        assert provider.calls == []
        runner.invoke(app, [*command, "--no-report", "--no-cache"])

        assert len(provider.calls) == 1
        assert _stripped(provider.calls) == _shown(dry_run.output)
        assert (ARCH_BLOCK in provider.calls[0][1]) is (name == "layered")


class TestManyViolations:
    """Açık ihlaller `budget.max_tokens_per_call` hesabında yoktur; liste sınırlıdır."""

    @pytest.fixture
    def crowded(self, tmp_path):
        root = tmp_path / "crowded"
        (root / "inf").mkdir(parents=True)
        (root / "dom").mkdir()
        for number in range(60):
            (root / "inf" / f"m{number:02}.py").write_text("X = 1\n", encoding="utf-8")
        imports = "".join(f"import inf.m{number:02}\n" for number in range(60))
        (root / "dom" / "core.py").write_text(
            imports + "\n\ndef wide(a, b, c, d, e, f, g):\n    return a\n", encoding="utf-8"
        )
        (root / "rlens.yaml").write_text(
            "arch:\n  layers:\n    domain: [dom/]\n    infrastructure: [inf/]\n", encoding="utf-8"
        )
        return root

    @staticmethod
    def _check(prompt: str) -> None:
        assert prompt.count("  - LV-DIR") == 10
        assert "  - ... and 50 more\n" in prompt

    def test_advise(self, crowded, send):
        provider, _ = send(crowded, "--no-report")
        self._check(provider.calls[0][1])

    def test_loop(self, crowded, send, monkeypatch):
        provider = FakeProvider(json.dumps({"diagnosis": "", "suggestions": []}))
        monkeypatch.setattr(cli, "get_provider", lambda config: provider)
        runner.invoke(
            app,
            ["loop", str(crowded), "--target", "dom.core:wide", "--model", "m", "--no-report"],
        )
        self._check(provider.calls[0][1])


#: rich'in değiştirdiği her şey: emoji kodu, biçim etiketi, uzun satır, sekme,
#: form feed, renk kaçışı. `→` ve emoji yerel kodlamada yok.
AWKWARD = (
    "\x0c\nclass Kiosk:\n"
    '    """:fire: [red]stop[/red] → 😀"""\n\n'
    "    def sell(self, x):\n"
    '        self.log = "a\tb \x1b[31m :warning:"\n'
    f'        text = "{"long line " * 30}"\n'
    "        return text if x else self.log[x]\n\n"
    "    def close(self):\n"
    "        return None\n"
)


class TestDryRunIsVerbatim:
    """Dar uçbirimde basılan metin, sahte sağlayıcıya gidenle harfi harfine aynı."""

    @pytest.fixture
    def kiosk(self, tmp_path, monkeypatch):
        if shutil.which("git") is None:
            pytest.skip("git is not installed")
        isolate_git(monkeypatch, tmp_path / "gitconfig")
        root = init(tmp_path / "kiosk")
        config = "thresholds:\n  nom: {warn: 1}\ntests:\n  command: 'python -c 1'\n"
        commit(root, write={"shop.py": AWKWARD, "rlens.yaml": config})
        return root

    @pytest.fixture
    def options(self, kiosk, tmp_path):
        target = ["--target", "shop:Kiosk"]
        advice = tmp_path / "advice.json"
        entry = {"target": "shop:Kiosk", "suggestions": [{"title": ":fire: [red]split[/red]"}]}
        advice.write_text(json.dumps({"advices": [entry]}), encoding="utf-8")
        # `explain` kod göndermez; özel metin ancak adlarla gelebilir.
        name = f"Kiosk:fire:[red]{'x' * 200}"
        report = tmp_path / "scan.json"
        classes = [{"name": name, "nom": 1, "wmc": 1, "lcom4": None, "dcc": 0}]
        report.write_text(
            json.dumps({"schema_version": 5, "modules": [{"module": "shop", "classes": classes}]}),
            encoding="utf-8",
        )
        return {
            "advise": [],
            "explain": ["--report", str(report)],
            "apply": [*target, "--advice", str(advice)],
            "chartests": target,
            "loop": target,
        }

    @pytest.mark.parametrize("command", ["advise", "explain", "apply", "chartests", "loop"])
    def test_same_text(self, command, kiosk, options, send, monkeypatch, tmp_path):
        # Öneri yok, patch yok, test yok: her komut ilk istekten sonra durur.
        provider = FakeProvider(json.dumps({"diagnosis": "", "suggestions": []}))
        monkeypatch.setattr(cli, "get_provider", lambda config: provider)
        line = [command, str(kiosk), "--model", "m", "--no-cache", *options[command]]

        dry_run = runner.invoke(app, [*line, "--dry-run"])
        assert dry_run.exit_code == 0, repr(dry_run.exception)
        assert provider.calls == []
        runner.invoke(app, [*line, "--output-dir", str(tmp_path / "out")])

        system, user = provider.calls[0]
        assert f"--- system ---\n{system}\n--- user ---\n{user}\n" in dry_run.stdout
        # Metin gerçekten zor olanı taşıyor.
        assert ":fire:" in user
        assert "[red]" in user
        assert max(map(len, user.split("\n"))) > 200


def _branches(name: str, count: int, note: str) -> str:
    body = "".join(f"    if x > {n}:\n        x += {n}\n" for n in range(count))
    return f"def {name}(x):\n    # {note}\n{body}    return x\n"


class TestTwoFilesWithOneModuleName:
    """`pkg.py` ile `pkg/__init__.py` ikisi de `pkg` modülüdür; kod hedefin dosyasından gelir."""

    @pytest.fixture
    def twins(self, tmp_path):
        root = tmp_path / "twins"
        files = {
            "rlens.yaml": "thresholds:\n  cyclomatic_complexity: {warn: 2, critical: 50}\n",
            "pkg.py": _branches("same", 4, "same, file")
            + _branches("only_file", 3, "only in the file"),
            "pkg/__init__.py": _branches("same", 6, "same, package")
            + _branches("only_package", 5, "only in the package"),
        }
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding="utf-8")
        return root

    def test_advise(self, twins, send):
        provider, _ = send(twins, "--no-report", "--top-n", "4")
        notes = [
            next(line.strip() for line in user.splitlines() if line.startswith("    # "))
            for _, user in provider.calls
        ]
        # Karmaşıklık sırası: 7, 6, 5, 4.
        assert notes == [
            "# same, package",
            "# only in the package",
            "# same, file",
            "# only in the file",
        ]

    @pytest.mark.parametrize("where", ["file", "package"])
    def test_loop(self, twins, send, where):
        command = ["loop", str(twins), "--target", f"pkg:only_{where}", "--model", "m"]
        result = runner.invoke(app, [*command, "--dry-run"])
        assert result.exit_code == 0, repr(result.exception)
        assert f"# only in the {where}" in result.output


#: Ölçümle karışmayacak eşikler. Uyarı sınırı düşük ki hedefler seçilsin.
MARKED_THRESHOLDS = {
    "lcom4": {"warn": 1.0137, "critical": 1.0239},
    "dcc": {"warn": 1.0341},
    "wmc": {"warn": 1.0443},
    "nom": {"warn": 1.0547},
    "cyclomatic_complexity": {"warn": 1.0649, "critical": 1.0751},
    "max_params": {"warn": 1.0853},
    "max_nesting": {"warn": 1.0957},
    "by_layer": {"application": {"dcc": {"warn": 1.1059}}},
}
MARKED_SMELLS = {
    "data_class": {"accessor_ratio": 0.6173},
    "feature_envy": {"ratio": 1.1161, "min_accesses": 2},
}


def _decimals(value) -> list[str]:
    """İç içe yapıdaki ondalıklı sınırlar; tam sayılar ölçümle karışabilir."""
    if isinstance(value, dict):
        return [n for item in value.values() for n in _decimals(item)]
    return [str(value)] if isinstance(value, float) else []


#: Eşikten sayı vermeden söz eden satırlar: kanıt bloğunun açıklaması ve
#: `layer_misfit` notu.
WORD_ONLY = ("deliberately not shown", "[WARN] and [CRITICAL]", "above the threshold for that")


class TestNoThresholdIsSent:
    """Kırmızı çizgi: eşik sayısı gönderilen hiçbir metinde (onarım dahil) yer almaz."""

    @pytest.fixture
    def marked(self, layered):
        path = layered / "rlens.yaml"
        head = path.read_text(encoding="utf-8").split("thresholds:")[0]
        # JSON, YAML'ın alt kümesidir.
        path.write_text(
            head
            + f"thresholds: {json.dumps(MARKED_THRESHOLDS)}\n"
            + f"smells: {json.dumps(MARKED_SMELLS)}\n",
            encoding="utf-8",
        )
        return layered

    @pytest.mark.parametrize("flags", FLAG_SETS, ids=lambda f: " ".join(f) or "default")
    def test_system_user_and_repair(self, marked, send, flags):
        provider = FakeProvider("not json", _reply())
        send(marked, "--no-report", "--top-n", "8", *flags, provider=provider)
        assert any("could not be parsed" in user for _, user in provider.calls)
        # Koku kanıtı eşiğin bir zamanlar sızdığı yerdi; metinde gerçekten bulunmalı.
        if "--no-arch-context" not in flags:
            assert any("Smell labels:" in user for _, user in provider.calls)
        assert any(HISTORY_BLOCK in user for _, user in provider.calls) is ("hotspot" in flags)

        numbers = _decimals(MARKED_THRESHOLDS) + _decimals(MARKED_SMELLS)
        assert len(numbers) == 12
        for system, user in provider.calls:
            text = system + "\n" + user
            assert [n for n in numbers if n in text] == []
            rest = [line for line in text.splitlines() if not any(w in line for w in WORD_ONLY)]
            assert "threshold" not in "\n".join(rest).lower()


class TestLayerRulesAreChecked:
    def _suggestion(self, project, send, reply, *flags):
        out = project.parent / "out"
        _, output = send(
            project, "--top-n", "1", "-o", str(out), *flags, provider=FakeProvider(reply)
        )
        report = json.loads(next(out.glob("advice-*.json")).read_text(encoding="utf-8"))
        markdown = next(out.glob("advice-*.md")).read_text(encoding="utf-8")
        return report["advices"][0]["suggestions"][0], output, markdown

    def test_a_forbidden_move_is_marked(self, layered, send):
        """İlk hedef `application`; `presentation`'ı kullanması yasak."""
        reply = _reply(target_layer_after="presentation", constraints_respected=True)
        suggestion, output, markdown = self._suggestion(layered, send, reply)
        assert suggestion["status"] == "rejected"
        assert suggestion["constraint_agreement"] is False
        assert "(rejected)" in output
        assert "_(rejected)_" in markdown
        reason = (
            "moving a responsibility from application to presentation requires "
            "application → presentation, which the scheme forbids"
        )
        assert f"- **Note:** {reason}\n" in markdown

    def test_an_allowed_move_is_not(self, layered, send):
        reply = _reply(target_layer_after="domain", constraints_respected=True)
        suggestion, _, _ = self._suggestion(layered, send, reply)
        assert suggestion["status"] == "linked"

    def test_rules_the_model_never_saw_are_not_applied(self, layered, unlayered, send):
        """Blok gönderilmediyse kendiliğinden yazılan katman adı da yargılanmaz."""
        reply = _reply(target_layer_after="persistence", constraints_respected=True)
        suggestion, _, _ = self._suggestion(layered, send, reply, "--no-arch-context")
        assert suggestion["status"] == "linked"
        shutil.rmtree(layered.parent / "out")
        suggestion, _, _ = self._suggestion(unlayered, send, reply)
        assert suggestion["status"] == "linked"


class TestMoveThatCanFixAnOpenViolation:
    """`domain` modülü `infrastructure`'ı zaten import ediyor; kod oraya taşınabilir (K27)."""

    REPLY = {"target_layer_after": "infrastructure", "constraints_respected": True}

    @pytest.fixture
    def breaking(self, tmp_path):
        root = tmp_path / "breaking"
        (root / "shop").mkdir(parents=True)
        (root / "shop" / "db.py").write_text("def save(x):\n    return x\n", encoding="utf-8")
        (root / "shop" / "order.py").write_text(
            "import shop.db\n\n\ndef store(a, b, c, d, e, f, g):\n    return shop.db.save(a)\n",
            encoding="utf-8",
        )
        (root / "rlens.yaml").write_text(
            "arch:\n  layers:\n    domain: [shop/order.py]\n    infrastructure: [shop/db.py]\n",
            encoding="utf-8",
        )
        return root

    def _run(self, project, send, *flags, **fields):
        out = project.parent / "out"
        provider, output = send(
            project, "-o", str(out), *flags, provider=FakeProvider(_reply(**fields))
        )
        report = json.loads(next(out.glob("advice-*.json")).read_text(encoding="utf-8"))
        markdown = next(out.glob("advice-*.md")).read_text(encoding="utf-8")
        return provider, report, " ".join(output.split()), markdown

    def test_it_is_kept_with_a_note(self, breaking, send):
        provider, report, output, markdown = self._run(breaking, send, **self.REPLY)
        assert "LV-DIR (back-call) shop.order → shop.db" in provider.calls[0][1]
        (suggestion,) = report["advices"][0]["suggestions"]
        assert report["schema_version"] == 3
        assert suggestion["status"] == "linked"
        assert suggestion["constraint_agreement"] is None
        (note,) = suggestion["notes"]
        assert "(LV-DIR: `shop.order` → `shop.db`)" in note
        assert note in output
        assert "rejected" not in output
        assert "do not." not in output
        assert f"- **Note:** {note}\n" in markdown
        assert "rejected" not in markdown

    def test_same_move_without_the_violation_is_rejected(self, breaking, send):
        source = breaking / "shop" / "order.py"
        text = source.read_text(encoding="utf-8").replace("import shop.db\n\n\n", "")
        source.write_text(text.replace("shop.db.save(a)", "a"), encoding="utf-8")
        _, report, output, _ = self._run(breaking, send, **self.REPLY)
        assert report["advices"][0]["suggestions"][0]["status"] == "rejected"
        assert "1 rejected" in output

    def test_a_class_with_the_same_name_is_not_an_import(self, tmp_path, send):
        """`LV-LEAK` adı eşler: kendi `Order`'ını döndüren sınıf yasak yönü kullanmıyor."""
        root = tmp_path / "namesake"
        files = {
            "dom/order.py": "from __future__ import annotations\n\n\nclass Order:\n"
            "    def copy(self, a, b, c, d, e, f, g) -> Order:\n        return self\n",
            "inf/models.py": "class Order:\n    pass\n",
            "rlens.yaml": "thresholds:\n  nom: {warn: 1}\narch:\n  layers:\n"
            "    domain: [dom/]\n    infrastructure: [inf/]\n",
        }
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding="utf-8")
        provider, report, _, _ = self._run(root, send, **self.REPLY)
        assert "LV-LEAK" in provider.calls[0][1]
        (suggestion,) = report["advices"][0]["suggestions"]
        assert suggestion["status"] == "rejected"
        assert not any("already breaks" in note for note in suggestion["notes"])

    def test_no_arch_context_judges_neither_way(self, breaking, send):
        """Kurallar gönderilmedi: ne ret ne not."""
        _, report, _, _ = self._run(breaking, send, "--no-arch-context", **self.REPLY)
        (suggestion,) = report["advices"][0]["suggestions"]
        assert (suggestion["status"], suggestion["notes"]) == ("linked", [])

    def test_a_violation_cut_from_the_prompt_still_counts(self, tmp_path, send):
        """İstem en çok 10 ihlal gösterir; denetim hepsine bakar."""
        root = tmp_path / "cut"
        layers = {"a": "dom", "b": "app", "c": "inf"}
        for name in layers.values():
            (root / name).mkdir(parents=True)
        for number in range(11):
            (root / "app" / f"m{number:02}.py").write_text("X = 1\n", encoding="utf-8")
        (root / "inf" / "db.py").write_text("X = 1\n", encoding="utf-8")
        imports = "".join(f"import app.m{number:02}\n" for number in range(11))
        (root / "dom" / "core.py").write_text(
            imports + "import inf.db\n\n\ndef wide(a, b, c, d, e, f, g):\n    return a\n",
            encoding="utf-8",
        )
        (root / "rlens.yaml").write_text(
            "arch:\n  layers:\n    domain: [dom/]\n    application: [app/]\n"
            "    infrastructure: [inf/]\n",
            encoding="utf-8",
        )
        provider, report, _, _ = self._run(root, send, **self.REPLY)
        assert "... and 2 more" in provider.calls[0][1]
        assert "inf.db" not in provider.calls[0][1].split("```")[0]
        (suggestion,) = report["advices"][0]["suggestions"]
        assert suggestion["status"] == "linked"
        assert "(LV-DIR: `dom.core` → `inf.db`)" in suggestion["notes"][0]


class TestRepairAsksForTheSameSchema:
    @pytest.mark.parametrize("name", ["layered", "unlayered"])
    def test_same_fields_as_the_first_request(self, name, request, send):
        project = request.getfixturevalue(name)
        provider = FakeProvider("not json", _reply())
        send(project, "--no-report", "--top-n", "1", provider=provider)
        (_, first), (_, repair) = provider.calls
        assert "could not be parsed" in repair
        assert (SCHEMA_FIELD in first) is (name == "layered")
        assert (SCHEMA_FIELD in repair) is (SCHEMA_FIELD in first)
