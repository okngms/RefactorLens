"""Hiçbir istem projenin bu makinedeki yolunu taşımaz.

Mutlak yol kullanıcı adını, müşteri ya da proje adını içerebilir ve modelin
ona ihtiyacı yoktur. `explain` yolu `root:` satırıyla gönderiyordu.

Komutlar baştan sona çalıştırılır ve yerel sahte sunucuya giden isteğin
**tamamı** (system + user + diğer alanlar) taranır: istem kurucuları tek tek
sınanırsa yolu başka bir bloktan ekleyen bir değişiklik görülmez. Depo adı
tanınabilir bir klasörün altındadır; `apply` worktree'si de deponun içinde
olduğu için onun yolu da aynı işareti taşır.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from apply_support import (
    BROKEN_SHOP,
    IMPROVED_SHOP,
    SHOP,
    TARGET,
    advice,
    diff_for,
    git,
    make_repo,
    reply,
)
from test_provider_resilience import FakeServer, chat
from typer.testing import CliRunner

from rlens.cli import app
from rlens.explain.prompts import SYSTEM_INSTRUCTION, build_user_prompt

#: Yalnızca yolda geçen klasör adı; kodda, raporda ya da istemde başka yerde yoktur.
MARKER = "zz-private-parent"

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
runner = CliRunner()

PATCH = reply(diff_for(IMPROVED_SHOP))
BROKEN = reply(diff_for(BROKEN_SHOP))
#: Biçimi doğru, ama değiştireceği satırlar dosyada yok: onarım isteği doğurur.
NOT_FOUND = reply(
    diff_for(
        SHOP.replace("return amount * 2", "return amount * 20").replace("amount", "total"),
        old=SHOP.replace("amount", "total"),
    )
)
CHARTESTS = """```python
from app.shop import Pricing


def test_label():
    assert Pricing().label() == "pricing"
```
"""


def advice_reply(direction: str) -> str:
    suggestion = {
        **advice([{"metric": "WMC", "direction": direction}])["advices"][0]["suggestions"][0],
        "rationale_metric_link": ["WMC"],
    }
    return json.dumps(
        {"target": TARGET, "diagnosis": "d", "suggestions": [suggestion], "risk_notes": ""}
    )


@pytest.fixture
def server():
    fake = FakeServer()
    yield fake
    fake.close()


@pytest.fixture
def repo(tmp_path, server):
    parent = tmp_path / MARKER
    parent.mkdir()
    root = make_repo(parent)
    config = root / "rlens.yaml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + "thresholds:\n  wmc: {warn: 2, critical: 4}\n"
        + "provider:\n  name: openai_compatible\n  model: local-model\n"
        + f"  base_url: {server.url}\n  max_retries: 0\n",
        encoding="utf-8",
    )
    git(root, "commit", "-qam", "provider")
    return root


def squash(text: str) -> str:
    """Boşluksuz, küçük harfli, `/` ayraçlı: satır kaydırması ve kaçış fark etmez."""
    return "".join(text.split()).lower().replace("\\\\", "/").replace("\\", "/")


def assert_no_path(text: str, tmp_path: Path) -> None:
    seen = squash(text)
    assert MARKER not in seen
    assert squash(str(tmp_path)) not in seen
    assert squash(str(Path.home())) not in seen


def run(server: FakeServer, tmp_path: Path, args: list[str], *replies: str) -> list[str]:
    """Komutu çalıştırır; istek sayısı yanıt sayısına eşit olmalı, hiçbiri yol taşımamalı."""
    for text in replies:
        server.reply(payload=chat(text))
    result = runner.invoke(app, args)
    bodies = [request["body"].decode("utf-8") for request in server.requests]
    assert len(bodies) == len(replies), result.output
    for body in bodies:
        # Kaçışlı ham gövde de, çözülmüş mesajlar da taranır.
        assert_no_path(body, tmp_path)
        assert_no_path("\n".join(m["content"] for m in json.loads(body)["messages"]), tmp_path)
    return ["\n".join(m["content"] for m in json.loads(body)["messages"]) for body in bodies]


class TestExplainPrompt:
    @pytest.mark.parametrize(
        ("root", "parts"),
        [
            (r"C:\Users\Someone\clients\secret-proj", ("C:\\", "Users", "Someone", "clients")),
            ("/home/someone/clients/secret-proj", ("home", "someone", "clients")),
        ],
    )
    def test_no_part_of_the_root_is_in_the_prompt(self, root, parts):
        report = {
            "root": root,
            "modules": [{"module": "app.shop", "classes": [{"name": "Pricing", "wmc": 5}]}],
        }
        prompt = SYSTEM_INSTRUCTION + "\n" + build_user_prompt(report)
        assert "app.shop:Pricing" in prompt
        for part in (*parts, "secret-proj", "root:"):
            assert part.lower() not in prompt.lower()


@needs_git
class TestRequests:
    def test_the_check_sees_a_path(self, repo, tmp_path):
        """Denetimin kendisi: yolun üç yazımı da, satıra bölünmüş hali de yakalanır."""
        path = str(repo)
        for text in (path, repo.as_posix(), json.dumps(path), path[:-20] + "\n" + path[-20:]):
            with pytest.raises(AssertionError):
                assert_no_path(f"root: {text}", tmp_path)

    def test_explain(self, repo, server, tmp_path):
        answer = json.dumps({"summary": "s", "findings": [], "not_shown": ""})
        (prompt,) = run(server, tmp_path, ["explain", str(repo)], answer)
        assert TARGET in prompt
        # Rapor yerelde kalır ve `root` alanını korur.
        (written,) = (repo / "reports").glob("explain-*.json")
        assert MARKER in json.loads(written.read_text(encoding="utf-8"))["root"]

    def test_explain_with_a_saved_report(self, repo, server, tmp_path):
        assert runner.invoke(app, ["scan", str(repo)]).exit_code == 0
        (saved,) = (repo / "reports").glob("scan-*.json")
        assert MARKER in json.loads(saved.read_text(encoding="utf-8"))["root"]
        answer = json.dumps({"summary": "s", "findings": [], "not_shown": ""})
        run(server, tmp_path, ["explain", str(repo), "--report", str(saved)], answer)

    def test_explain_dry_run(self, repo, server, tmp_path):
        result = runner.invoke(app, ["explain", str(repo), "--dry-run"])
        assert result.exit_code == 0, result.output
        assert squash(TARGET) in squash(result.output)
        assert_no_path(result.output, tmp_path)
        assert server.requests == []

    def test_advise_and_its_repair(self, repo, server, tmp_path):
        prompts = run(server, tmp_path, ["advise", str(repo)], "not json", advice_reply("down"))
        assert "class Pricing" in prompts[0]
        assert "could not be parsed" in prompts[1]

    @pytest.mark.parametrize(
        ("first", "reason"),
        [
            (NOT_FOUND, "the lines to replace were not found"),
            (reply(diff_for(IMPROVED_SHOP, path="app/other.py")), "may not change"),
            ("no patch here", "no ```diff block"),
        ],
    )
    def test_apply_and_its_repair(self, repo, server, tmp_path, first, reason):
        advice_file = tmp_path / "advice.json"
        advice_file.write_text(json.dumps(advice()), encoding="utf-8")
        args = ["apply", str(repo), "--advice", str(advice_file)]
        prompts = run(server, tmp_path, args, first, PATCH)
        assert "class Pricing" in prompts[0]
        assert "Your previous reply was rejected" in prompts[1]
        assert reason in prompts[1]

    def test_chartests(self, repo, server, tmp_path):
        args = ["chartests", str(repo), "--target", TARGET]
        (prompt,) = run(server, tmp_path, args, CHARTESTS)
        assert "class Pricing" in prompt

    def test_loop_with_every_kind_of_feedback(self, repo, server, tmp_path):
        args = ["loop", str(repo), "--target", TARGET, "--max-iter", "4", "--no-cache"]
        prompts = run(
            server,
            tmp_path,
            args,
            *(advice_reply("up"), PATCH),  # tahmin tutmadı
            *(advice_reply("down"), BROKEN),  # testler bozuldu
            *(advice_reply("down"), NOT_FOUND, NOT_FOUND),  # patch uygulanamadı
            *(advice_reply("down"), PATCH),
        )
        assert "actual: down" in prompts[2]
        assert "Behavior gate: failed" in prompts[4]
        assert "Your previous reply was rejected" in prompts[6]
        assert "Your patch could not be applied" in prompts[7]
