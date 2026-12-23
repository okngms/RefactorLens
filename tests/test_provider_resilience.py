"""Faz B2: genel OpenAI uyumlu sağlayıcı ve yapay zekâ katmanının dayanıklılığı.

Hiçbir test gerçek servise gitmez: istekler bu dosyadaki yerel sahte HTTP
sunucusuna gider. Sunucu her isteği kaydeder (yol, başlıklar), sıradaki hazır
yanıtı döner; gerekirse geciktirir ya da isteğin `Authorization` başlığını
gövdede geri yansıtır (anahtarın mesajlara sızmadığını sınamak için).
"""

from __future__ import annotations

import atexit
import base64
import json
import re
import shutil
import tempfile
import threading
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rlens.cli import app
from rlens.config import CacheConfig, ConfigError, ProviderConfig, load_config
from rlens.llm.cache import ResponseCache
from rlens.providers import check_ready, get_provider
from rlens.providers.base import (
    ProviderBadResponse,
    ProviderConfigError,
    ProviderEmptyReply,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderTruncated,
    ProviderUnavailable,
    safe_url,
)

runner = CliRunner()
MESSY = Path(__file__).resolve().parent.parent / "examples" / "messy_project"
SECRET = "sk-test-0123456789abcdef"
ECHO = object()
"""Yanıt gövdesi yerine: isteğin `Authorization` başlığını gövdede geri yansıt."""

GOOD_ADVICE = {
    "target": "x",
    "diagnosis": "Several responsibilities.",
    "suggestions": [
        {
            "title": "Split it",
            "rationale_metric_link": ["WMC"],
            "expected_effect": [{"metric": "WMC", "direction": "down"}],
            "sketch": "Move a group of methods out.",
        }
    ],
    "risk_notes": "",
}


def squash(text: str) -> str:
    """Satır sarması ve kutu kenarları silinir; karşılaştırma genişlikten bağımsız."""
    return re.sub(r"[\s\u2500-\u257f]+", "", text)


def chat(content, finish="stop") -> dict:
    return {"choices": [{"message": {"content": content}, "finish_reason": finish}]}


class FakeServer:
    """Sıradaki hazır yanıtı dönen yerel sunucu. Yanıt: (durum, gövde, tür, gecikme)."""

    def __init__(self):
        self.replies: list[tuple] = []
        self.requests: list[dict] = []
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length)
                server.requests.append(
                    {"path": self.path, "headers": dict(self.headers), "body": body}
                )
                status, payload, kind, delay = (
                    server.replies.pop(0) if server.replies else (200, chat("{}"), None, 0)
                )
                if delay:
                    time.sleep(delay)
                if payload is ECHO:
                    data = ("you sent " + (self.headers.get("Authorization") or "")).encode()
                    kind = kind or "text/plain"
                elif isinstance(payload, (dict, list)):
                    data = json.dumps(payload).encode()
                    kind = kind or "application/json"
                else:
                    data = str(payload).encode()
                    kind = kind or "text/html"
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", kind)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:
                    pass  # istemci zaman aşımıyla bağlantıyı kapattı

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/v1"
        # Kısa yoklama: `shutdown` varsayılan 0,5 sn'yi beklemesin.
        serve = partial(self.httpd.serve_forever, poll_interval=0.01)
        threading.Thread(target=serve, daemon=True).start()

    def reply(self, status=200, payload=None, kind=None, delay=0.0) -> FakeServer:
        self.replies.append((status, chat("{}") if payload is None else payload, kind, delay))
        return self

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def server():
    fake = FakeServer()
    yield fake
    fake.close()


def settings(url, *, key_env=None, timeout=5, retries=0, name="openai_compatible"):
    return ProviderConfig(
        name=name,
        model="local-model",
        base_url=url,
        timeout_seconds=timeout,
        max_retries=retries,
        api_key_env=key_env,
    )


def ask(config):
    adapter = get_provider(config)
    check_ready(adapter, config)
    return adapter.generate("system", "user", config, 0.2, sleep=lambda _: None)


def write_config(directory: Path, body: str) -> None:
    (directory / "rlens.yaml").write_text(body, encoding="utf-8")


# --------------------------------------------------------------------------- #
# Genel sağlayıcı: config
# --------------------------------------------------------------------------- #


class TestGenericConfig:
    def test_base_url_is_required_with_an_example(self):
        config = settings(None)
        with pytest.raises(ProviderConfigError) as caught:
            check_ready(get_provider(config), config)
        message = str(caught.value)
        assert "provider.base_url" in message
        assert "name: openai_compatible" in message
        assert "base_url: http://localhost:1234/v1" in message

    @pytest.mark.parametrize(
        "value", [SECRET, "gsk_abcDEF1234567890", "my key", "A" * 80, "lower_case"]
    )
    def test_a_value_that_is_not_a_variable_name_is_refused_unseen(self, tmp_path, value):
        write_config(
            tmp_path,
            f"provider:\n  name: openai_compatible\n  api_key_env: {json.dumps(value)}\n",
        )
        with pytest.raises(ConfigError) as caught:
            load_config(search_from=tmp_path)
        assert "name of an environment variable" in str(caught.value)
        assert value not in str(caught.value)

    def test_a_variable_name_is_accepted(self, tmp_path):
        write_config(tmp_path, "provider:\n  name: openai_compatible\n  api_key_env: MY_LLM_KEY\n")
        assert load_config(search_from=tmp_path).provider.api_key_env == "MY_LLM_KEY"

    def test_api_key_env_only_for_the_generic_provider(self, tmp_path):
        write_config(tmp_path, "provider:\n  name: groq\n  api_key_env: MY_LLM_KEY\n")
        with pytest.raises(ConfigError, match="read only by `openai_compatible`"):
            load_config(search_from=tmp_path)

    @pytest.mark.parametrize("field", ["api_key", "token", "key"])
    def test_a_key_in_the_config_is_refused_unseen(self, tmp_path, field):
        write_config(tmp_path, f"provider:\n  name: openai_compatible\n  {field}: {SECRET}\n")
        with pytest.raises(ConfigError) as caught:
            load_config(search_from=tmp_path)
        assert "must not hold an API key" in str(caught.value)
        assert SECRET not in str(caught.value)

    def test_missing_variable_is_named(self, monkeypatch):
        monkeypatch.delenv("MY_LLM_KEY", raising=False)
        config = settings("http://127.0.0.1:9/v1", key_env="MY_LLM_KEY")
        with pytest.raises(ProviderConfigError, match="MY_LLM_KEY"):
            check_ready(get_provider(config), config)

    def test_localhost_counts_as_local(self):
        assert settings("http://localhost:1234/v1").is_local
        assert not settings("https://api.example.com/v1").is_local


# --------------------------------------------------------------------------- #
# Genel sağlayıcı: istek
# --------------------------------------------------------------------------- #


class TestGenericRequest:
    def test_reply_comes_back_from_chat_completions(self, server):
        server.reply(payload=chat("hello"))
        assert ask(settings(server.url)) == "hello"
        assert server.requests[0]["path"] == "/v1/chat/completions"
        assert json.loads(server.requests[0]["body"])["model"] == "local-model"

    def test_without_a_variable_no_authorization_is_sent(self, server):
        server.reply(payload=chat("ok"))
        ask(settings(server.url))
        assert "Authorization" not in server.requests[0]["headers"]

    def test_the_key_goes_in_the_header(self, server, monkeypatch):
        monkeypatch.setenv("MY_LLM_KEY", SECRET)
        server.reply(payload=chat("ok"))
        ask(settings(server.url, key_env="MY_LLM_KEY"))
        assert server.requests[0]["headers"]["Authorization"] == f"Bearer {SECRET}"

    def test_trailing_slash_is_tolerated(self, server):
        server.reply(payload=chat("ok"))
        ask(settings(server.url + "/"))
        assert server.requests[0]["path"] == "/v1/chat/completions"


# --------------------------------------------------------------------------- #
# Dayanıklılık: her hata ne olduğunu ve ne yapılacağını söyler
# --------------------------------------------------------------------------- #


class TestResilience:
    @pytest.mark.parametrize("content", [None, "", "   ", "\n\t"])
    def test_empty_reply(self, server, content):
        server.reply(payload=chat(content))
        with pytest.raises(ProviderEmptyReply) as caught:
            ask(settings(server.url))
        assert "empty reply" in str(caught.value)
        assert "run again, or try another model" in str(caught.value)

    def test_html_instead_of_json(self, server):
        server.reply(payload="<html>login page</html>")
        with pytest.raises(ProviderBadResponse) as caught:
            ask(settings(server.url))
        message = str(caught.value)
        assert "not JSON" in message and "text/html" in message
        assert "provider.base_url" in message and "/v1" in message

    def test_json_in_the_wrong_shape(self, server):
        server.reply(payload={"result": "hi"})
        with pytest.raises(ProviderBadResponse, match="chat-completions format"):
            ask(settings(server.url))

    def test_cut_off_reply(self, server):
        server.reply(payload=chat('{"target": "x", "diag', finish="length"))
        with pytest.raises(ProviderTruncated) as caught:
            ask(settings(server.url))
        assert "provider.max_output_tokens" in str(caught.value)
        assert caught.value.partial.startswith('{"target"')

    def test_quota(self, server):
        server.reply(429, {"error": "quota exceeded"})
        with pytest.raises(ProviderRateLimited) as caught:
            ask(settings(server.url))
        message = str(caught.value)
        assert "rate limit or quota" in message
        assert "Wait and run again" in message
        assert "quota exceeded" in message

    def test_quota_is_retried_first(self, server):
        server.reply(429, {"error": "slow down"}).reply(payload=chat("ok"))
        assert ask(settings(server.url, retries=1)) == "ok"
        assert len(server.requests) == 2

    def test_unavailable(self, server):
        server.reply(503, "busy").reply(503, "busy")
        with pytest.raises(ProviderUnavailable, match="Try again in a few minutes"):
            ask(settings(server.url, retries=3))

    def test_timeout(self, server):
        server.reply(payload=chat("late"), delay=2.0)
        config = settings(server.url, timeout=0.3)
        with pytest.raises(ProviderTimeout) as caught:
            ask(config)
        assert "provider.timeout_seconds" in str(caught.value)

    def test_unreachable_server(self):
        closed = FakeServer()
        url = closed.url
        closed.close()
        with pytest.raises(ProviderError, match="provider.base_url"):
            ask(settings(url, retries=0))


# --------------------------------------------------------------------------- #
# Anahtar hiçbir mesajda ve raporda görünmez
# --------------------------------------------------------------------------- #


class TestKeyNeverShown:
    @pytest.mark.parametrize("status", [401, 403, 429, 500, 503])
    def test_echoed_key_is_scrubbed(self, server, monkeypatch, status):
        monkeypatch.setenv("MY_LLM_KEY", SECRET)
        for _ in range(3):
            server.reply(status, ECHO)
        with pytest.raises(ProviderError) as caught:
            ask(settings(server.url, key_env="MY_LLM_KEY"))
        assert SECRET not in str(caught.value)

    def test_echoed_key_is_scrubbed_from_the_report(self, server, monkeypatch, tmp_path):
        monkeypatch.setenv("MY_LLM_KEY", SECRET)
        project = copy_messy(tmp_path, server.url, key_env="MY_LLM_KEY")
        server.reply(payload=chat(json.dumps(GOOD_ADVICE))).reply(500, ECHO)
        result = invoke_advise(project, "--top-n", "2")
        assert SECRET not in result.output
        for report in (project / "reports").glob("advice-*"):
            assert SECRET not in report.read_text(encoding="utf-8")
        assert "***" in result.output

    @pytest.mark.parametrize("before", [277, 285, 292, 296, 300])
    def test_a_key_on_the_crop_boundary_is_scrubbed(self, server, monkeypatch, before):
        """Mesaj sunucu metnini 300 karakterde keser; bölünen anahtarın başı da sızmaz."""
        monkeypatch.setenv("MY_LLM_KEY", SECRET)
        server.reply(500, "x" * before + SECRET + " tail")
        with pytest.raises(ProviderError) as caught:
            ask(settings(server.url, key_env="MY_LLM_KEY"))
        assert SECRET[:4] not in str(caught.value)

    def test_empty_reply_details_are_scrubbed(self, server, monkeypatch):
        monkeypatch.setenv("MY_LLM_KEY", SECRET)
        server.reply(payload={**chat(""), "usage": {"key": SECRET}})
        with pytest.raises(ProviderEmptyReply) as caught:
            ask(settings(server.url, key_env="MY_LLM_KEY"))
        assert SECRET not in str(caught.value)

    def test_a_broken_yaml_line_is_not_quoted(self, tmp_path):
        write_config(tmp_path, f"provider:\n  api_key: {SECRET}: x\n")
        with pytest.raises(ConfigError) as caught:
            load_config(search_from=tmp_path)
        assert "line 2" in str(caught.value) and "not valid YAML" in str(caught.value)
        assert SECRET not in str(caught.value)


# --------------------------------------------------------------------------- #
# `base_url` içindeki kullanıcı bilgisi ve sorgu gizlenir
# --------------------------------------------------------------------------- #


class TestAddressIsShownWithoutSecrets:
    @pytest.mark.parametrize(
        ("url", "shown"),
        [
            ("http://localhost:1234/v1", "http://localhost:1234/v1"),
            ("http://user:pass@host:80/v1", "http://***@host:80/v1"),
            ("http://token@host/v1", "http://***@host/v1"),
            ("https://host/v1?api_key=abc&v=2", "https://host/v1?***"),
            ("https://host?key=abc", "https://host?***"),
            ("https://host/v1#frag", "https://host/v1?***"),
            ("http://u:p@host/v1?k=a", "http://***@host/v1?***"),
            ("user:pass@host/v1", "***@host/v1"),
            # Kodlanmamış özel karakter: neresi parola bilinemez, hepsi gizlenir.
            ("http://user:pa/ss@host/v1", "http://***"),
            ("http://user:pa?ss@host/v1", "http://***"),
            ("http://user:pa#ss@host/v1", "http://***"),
        ],
    )
    def test_safe_url(self, url, shown):
        assert safe_url(url) == shown

    def with_secrets(self, url: str) -> str:
        return url.replace("http://", "http://alice:hunter22@") + "?api_key=q-secret-1"

    @pytest.mark.parametrize(
        ("status", "payload"),
        [
            (200, "<html></html>"),
            (404, "no"),
            (500, ECHO),
            (500, "alice hunter22 q-secret-1"),
        ],
    )
    def test_no_message_carries_them(self, server, status, payload):
        server.reply(status, payload)
        with pytest.raises(ProviderError) as caught:
            ask(settings(self.with_secrets(server.url)))
        message = str(caught.value)
        basic = base64.b64encode(b"alice:hunter22").decode()
        for secret in ("alice", "hunter22", "q-secret-1", basic):
            assert secret not in message

    def test_unreachable_address(self):
        closed = FakeServer()
        url = closed.url
        closed.close()
        with pytest.raises(ProviderUnavailable) as caught:
            ask(settings(self.with_secrets(url)))
        message = str(caught.value)
        assert "http://***@127.0.0.1:" in message
        assert "hunter22" not in message and "q-secret-1" not in message

    @pytest.mark.parametrize("url", ["http://user:hunter22/x@host/v1", "http://host:hunter22/v1"])
    def test_an_invalid_address_is_an_error_not_a_crash(self, url):
        with pytest.raises(ProviderConfigError, match="not a valid address"):
            ask(settings(url))

    def test_the_report_does_not_carry_them(self, server, tmp_path):
        project = copy_messy(tmp_path, self.with_secrets(server.url))
        server.reply(payload="<html></html>")
        result = invoke_advise(project, "--top-n", "1")
        texts = [p.read_text(encoding="utf-8") for p in (project / "reports").glob("advice-*")]
        assert len(texts) == 2
        for text in [result.output, *texts]:
            assert "hunter22" not in text and "q-secret-1" not in text


# --------------------------------------------------------------------------- #
# `advise`: biten hedefler kaybolmaz, rapor kısmi olduğunu söyler
# --------------------------------------------------------------------------- #


_CACHE_DIRS: dict[Path, Path] = {}


# --------------------------------------------------------------------------- #
# `base_url` sorgusu: API yolu sorgudan önce gelir
# --------------------------------------------------------------------------- #

ENDPOINTS = {
    "openai_compatible": "/chat/completions",
    "ollama": "/api/chat",
    "gemini": "/models/local-model:generateContent",
}


@pytest.fixture
def gemini_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", SECRET)


@pytest.mark.usefixtures("gemini_key")
class TestQueryInBaseUrl:
    @pytest.mark.parametrize("name", ENDPOINTS)
    @pytest.mark.parametrize(
        ("suffix", "query"),
        [("", ""), ("/", ""), ("?a=b", "?a=b"), ("/?a=b", "?a=b"), ("?a=b/", "?a=b/")],
    )
    def test_the_server_sees_the_path_before_the_query(self, server, name, suffix, query):
        server.reply(500, "down")
        with pytest.raises(ProviderError):
            ask(settings(server.url + suffix, name=name))
        assert [r["path"] for r in server.requests] == ["/v1" + ENDPOINTS[name] + query]

    @pytest.mark.parametrize("name", ENDPOINTS)
    @pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 500])
    def test_query_and_user_info_stay_hidden(self, server, name, status):
        url = server.url.replace("http://", "http://alice:hunter22@") + "?api_key=q-secret-1"
        server.reply(status, "you sent alice hunter22 q-secret-1")
        with pytest.raises(ProviderError) as caught:
            ask(settings(url, name=name))
        assert server.requests[0]["path"].endswith("?api_key=q-secret-1")
        for secret in ("hunter22", "q-secret-1", "alice", SECRET):
            assert secret not in str(caught.value)


@pytest.mark.parametrize("status", [401, 403])
class TestRejectedMessage:
    """401/403 metni gönderilene göredir: gönderilmemiş anahtar suçlanmaz."""

    def message(self, server, status, **options) -> str:
        server.reply(status, "no")
        url = options.pop("url", server.url)
        with pytest.raises(ProviderError) as caught:
            ask(settings(url, **options))
        assert f"HTTP {status}" in str(caught.value)
        return str(caught.value)

    def test_without_a_key_it_points_to_the_variable_name(self, server, status):
        message = self.message(server, status)
        assert "Authorization" not in server.requests[0]["headers"]
        assert "no API key header was sent" in message
        assert "name (not the key itself) in `provider.api_key_env`" in message
        assert "rejected the API key" not in message

    def test_ollama_is_not_told_to_set_an_invalid_option(self, server, status):
        message = self.message(server, status, name="ollama")
        assert "`ollama` sends no API key" in message
        assert "api_key_env" not in message
        assert "rejected the API key" not in message

    @pytest.mark.parametrize("name", ["openai_compatible", "ollama"])
    def test_user_info_in_the_address_is_what_gets_checked(self, server, status, name):
        url = server.url.replace("http://", "http://alice:hunter22@")
        message = self.message(server, status, url=url, name=name)
        assert server.requests[0]["headers"]["Authorization"].startswith("Basic ")
        assert "rejected the user name or password in `provider.base_url`" in message
        assert "no API key" not in message
        assert "hunter22" not in message and "alice" not in message

    def test_user_info_replaces_a_configured_key(self, server, status, monkeypatch):
        monkeypatch.setenv("MY_KEY", SECRET)
        url = server.url.replace("http://", "http://alice:hunter22@")
        message = self.message(server, status, url=url, key_env="MY_KEY")
        assert server.requests[0]["headers"]["Authorization"].startswith("Basic ")
        assert "rejected the user name or password" in message

    def test_with_a_key_the_message_is_unchanged(self, server, status, monkeypatch):
        monkeypatch.setenv("MY_KEY", SECRET)
        assert self.message(server, status, key_env="MY_KEY") == (
            f"The provider rejected the API key (HTTP {status}). Check that the key in your "
            "environment or .env file is current and has access to this model."
        )


def cache_dir(project: Path) -> Path:
    if project not in _CACHE_DIRS:
        root = Path(tempfile.mkdtemp(prefix="rl-"))
        atexit.register(shutil.rmtree, root, ignore_errors=True)
        _CACHE_DIRS[project] = root / "c"
    return _CACHE_DIRS[project]


def copy_messy(tmp_path: Path, url: str, *, key_env: str | None = None, cache=False) -> Path:
    project = tmp_path / "messy"
    shutil.copytree(MESSY, project, ignore=shutil.ignore_patterns("reports", ".rlens-cache"))
    lines = [
        "scan:",
        '  exclude: ["tests/"]',
        "  output_dir: reports/",
        "provider:",
        "  name: openai_compatible",
        f"  base_url: {url}",
        "  model: local-model",
        "  max_retries: 0",
        "advise:",
        "  top_n: 3",
        "cache:",
        f"  enabled: {'true' if cache else 'false'}",
        # Kısa ve mutlak: Windows'ta uzun `--basetemp` altında önbellek dosyası
        # 260 karakter sınırını aşar ve yazma tasarım gereği sessizce atlanır.
        f"  dir: {json.dumps(str(cache_dir(project)))}",
    ]
    if key_env:
        lines.insert(7, f"  api_key_env: {key_env}")
    write_config(project, "\n".join(lines) + "\n")
    return project


def invoke_advise(project: Path, *extra: str):
    return runner.invoke(app, ["advise", str(project), *extra])


def advice_report(project: Path) -> dict:
    (path,) = (project / "reports").glob("advice-*.json")
    return json.loads(path.read_text(encoding="utf-8"))


class TestPartialAdvise:
    def test_one_failed_target_keeps_the_others(self, server, tmp_path):
        project = copy_messy(tmp_path, server.url)
        good = chat(json.dumps(GOOD_ADVICE))
        server.reply(payload=good).reply(payload=chat("  ")).reply(payload=good)
        result = invoke_advise(project, "--top-n", "3")
        assert result.exit_code == 0, result.output
        report = advice_report(project)
        assert report["partial"] is True
        assert len(report["advices"]) == 2
        (failure,) = report["failed"]
        assert "empty reply" in failure["reason"]
        assert "Partial report" in result.output
        markdown = next((project / "reports").glob("advice-*.md")).read_text(encoding="utf-8")
        assert "Partial report" in markdown and failure["target"] in markdown

    def test_quota_stops_but_keeps_what_finished(self, server, tmp_path):
        project = copy_messy(tmp_path, server.url)
        server.reply(payload=chat(json.dumps(GOOD_ADVICE))).reply(429, {"error": "quota"})
        result = invoke_advise(project, "--top-n", "3")
        assert result.exit_code == 1
        report = advice_report(project)
        assert len(report["advices"]) == 1
        reasons = [item["reason"] for item in report["failed"]]
        assert "rate limit or quota" in reasons[0]
        assert reasons[1].startswith("not asked")
        assert len(server.requests) == 2

    def test_every_target_failing_is_still_reported(self, server, tmp_path):
        project = copy_messy(tmp_path, server.url)
        for _ in range(3):
            server.reply(payload="<html></html>")
        result = invoke_advise(project, "--top-n", "3")
        assert result.exit_code == 1, "nothing finished"
        report = advice_report(project)
        assert report["advices"] == [] and len(report["failed"]) == 3
        assert all("not JSON" in item["reason"] for item in report["failed"])

    def test_no_readable_reply_is_a_failure(self, server, tmp_path):
        """Hepsi `unstructured`: rapor yazılır, çıkış 1, mesaj ne yapılacağını söyler."""
        project = copy_messy(tmp_path, server.url)
        for _ in range(4):  # iki hedef, her biri bir onarım turuyla
            server.reply(payload=chat("no idea"))
        result = invoke_advise(project, "--top-n", "2")
        assert result.exit_code == 1
        assert squash("could not be parsed as JSON. Run again, or try another model") in squash(
            result.output
        )
        assert len(advice_report(project)["advices"]) == 2
        markdown = next((project / "reports").glob("advice-*.md")).read_text(encoding="utf-8")
        assert "Run again, or try another model" in markdown

    def test_one_readable_reply_is_enough(self, server, tmp_path):
        project = copy_messy(tmp_path, server.url)
        server.reply(payload=chat("no idea")).reply(payload=chat("no idea"))
        server.reply(payload=chat(json.dumps(GOOD_ADVICE)))
        assert invoke_advise(project, "--top-n", "2").exit_code == 0


# --------------------------------------------------------------------------- #
# Yazılamayan önbellek: koşu sürer, sonda bir kez uyarı
# --------------------------------------------------------------------------- #


class TestCacheWriteWarning:
    WARNING = squash("could not be written to the cache")

    def blocked(self, tmp_path, server) -> Path:
        """Önbellek dizininin yerinde bir dosya var; her yazma `OSError` verir."""
        project = copy_messy(tmp_path, server.url, cache=True)
        cache_dir(project).write_text("in the way", encoding="utf-8")
        return project

    def test_advise_finishes_and_warns_once(self, server, tmp_path):
        project = self.blocked(tmp_path, server)
        good = chat(json.dumps(GOOD_ADVICE))
        server.reply(payload=good).reply(payload=good)
        result = invoke_advise(project, "--top-n", "2")
        assert result.exit_code == 0, result.output
        assert len(advice_report(project)["advices"]) == 2
        assert squash(result.stderr).count(self.WARNING) == 1
        assert squash("2 replies could not") in squash(result.stderr)
        assert "cache.dir" in squash(result.stderr)
        assert self.WARNING not in squash(result.stdout)

    def test_warns_when_the_run_fails_too(self, server, tmp_path):
        project = self.blocked(tmp_path, server)
        server.reply(payload=chat(json.dumps(GOOD_ADVICE))).reply(429, {"error": "quota"})
        result = invoke_advise(project, "--top-n", "2")
        assert result.exit_code == 1
        assert squash(result.stderr).endswith(squash("the folder is writable."))

    def test_explain_warns(self, server, tmp_path):
        project = self.blocked(tmp_path, server)
        server.reply(payload=chat('{"summary": "ok", "findings": []}'))
        result = runner.invoke(app, ["explain", str(project), "--no-report"])
        assert result.exit_code == 0, result.output
        assert squash("1 reply could not") in squash(result.stderr)

    def test_no_warning_when_the_cache_works(self, server, tmp_path):
        project = copy_messy(tmp_path, server.url, cache=True)
        server.reply(payload=chat(json.dumps(GOOD_ADVICE)))
        assert self.WARNING not in squash(invoke_advise(project, "--top-n", "1").output)

    @pytest.mark.parametrize(("length", "hint"), [(300, True), (10, False)])
    def test_long_windows_paths_are_named(self, tmp_path, monkeypatch, length, hint):
        def refuse(*args, **kwargs):
            raise FileNotFoundError(2, "No such file or directory")

        monkeypatch.setattr(Path, "mkdir", refuse)
        monkeypatch.setattr("rlens.llm.cache.on_windows", lambda: True)
        root = Path(tmp_path.anchor) / ("d" * length)
        cache = ResponseCache(CacheConfig(enabled=True, directory=str(root)))
        cache.set("k" * 64, "reply")
        assert ("260-character limit" in cache.warning()) is hint


# --------------------------------------------------------------------------- #
# Başarısız yanıt önbelleğe yazılmaz
# --------------------------------------------------------------------------- #


def cache_entries(project: Path) -> list[Path]:
    directory = cache_dir(project)
    return [p for p in directory.rglob("*") if p.is_file()] if directory.exists() else []


class TestNothingFailedIsCached:
    def test_empty_reply_is_not_cached(self, server, tmp_path):
        project = copy_messy(tmp_path, server.url, cache=True)
        server.reply(payload=chat(""))
        invoke_advise(project, "--top-n", "1")
        assert cache_entries(project) == []

    def test_unreadable_reply_is_not_cached(self, server, tmp_path):
        """İlk yanıt ve onarımı okunamıyor: `unstructured` kaydedilir, önbelleğe yazılmaz."""
        project = copy_messy(tmp_path, server.url, cache=True)
        server.reply(payload=chat("no idea")).reply(payload=chat("still no idea"))
        result = invoke_advise(project, "--top-n", "1")
        assert result.exit_code == 1, "no target gave a readable reply"
        assert advice_report(project)["advices"][0]["tags"] == ["unstructured"]
        assert cache_entries(project) == []
        server.reply(payload=chat(json.dumps(GOOD_ADVICE)))
        invoke_advise(project, "--top-n", "1")
        assert len(server.requests) == 3, "the model is asked again"

    def test_a_good_reply_is_cached(self, server, tmp_path):
        project = copy_messy(tmp_path, server.url, cache=True)
        server.reply(payload=chat(json.dumps(GOOD_ADVICE)))
        invoke_advise(project, "--top-n", "1")
        assert cache_entries(project)
        invoke_advise(project, "--top-n", "1")
        assert len(server.requests) == 1

    def test_repaired_reply_caches_both_rounds(self, server, tmp_path):
        project = copy_messy(tmp_path, server.url, cache=True)
        server.reply(payload=chat("almost")).reply(payload=chat(json.dumps(GOOD_ADVICE)))
        invoke_advise(project, "--top-n", "1")
        invoke_advise(project, "--top-n", "1")
        assert len(server.requests) == 2

    def test_unreadable_explanation_is_not_cached(self, server, tmp_path):
        project = copy_messy(tmp_path, server.url, cache=True)
        server.reply(payload=chat("not json at all"))
        runner.invoke(app, ["explain", str(project), "--no-report"])
        assert cache_entries(project) == []
