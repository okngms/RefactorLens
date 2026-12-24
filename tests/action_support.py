"""`action/action.yml`'ı GitHub olmadan koşmak için: adım koşucusu ve sahte API.

Betikler, `if` koşulları ve env bağları action.yml'dan okunur; `gh`, `git` ve
`rlens` gerçektir. `gh` istekleri yalnız yerel vekile gider: sunucu adı
`github.localhost`'tur, gerçek GitHub'a istek çıkmaz.

`RLENS_ACTION_BIN` başka bir kurulumun betik dizinini gösterirse (örneğin
PyPI'daki 3.0.0) aynı testler o paketle koşar.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
ACTION = yaml.safe_load((ROOT / "action" / "action.yml").read_text(encoding="utf-8"))
STEPS = ACTION["runs"]["steps"]
SCRIPTS = Path(os.environ.get("RLENS_ACTION_BIN") or Path(sys.executable).parent)

BOT_TOKEN = "bot-token"
PAT = "personal-token"
USERS = {BOT_TOKEN: "github-actions", PAT: "octocat"}
DENIED = "Resource not accessible by integration"


class FakeGitHub:
    """GraphQL ucunun Action'ın kullandığı kadarı: listele, ekle, güncelle."""

    def __init__(self):
        self.comments: list[dict] = []
        self.denied = ""
        """`graphql`: 200 ve hata gövdesi; `http`: 403. Yalnız yazma reddedilir."""
        self.unreadable = False
        self.page_size = 100
        self.pages = 0
        self.writes = 0
        handler = type("Handler", (_Handler,), {"github": self})
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def add(self, author: str, body: str) -> dict:
        comment = {"id": f"IC_{len(self.comments)}", "author": author, "body": body}
        self.comments.append(comment)
        return comment

    def answer(self, user: str, query: str, variables: dict) -> tuple[int, dict]:
        if "mutation" in query:
            self.writes += 1
            if self.denied == "http":
                return 403, {"message": DENIED}
            if self.denied:
                return 200, {"data": None, "errors": [{"type": "FORBIDDEN", "message": DENIED}]}
            if "updateIssueComment" in query:
                comment = next(c for c in self.comments if c["id"] == variables["id"])
                comment["body"] = variables["body"]
            else:
                assert variables["id"] == "PR_7"
                self.add(user, variables["body"])
            return 200, {"data": {}}
        if self.unreadable:
            return 200, {"data": None, "errors": [{"type": "FORBIDDEN", "message": DENIED}]}
        assert (variables["owner"], variables["name"], variables["number"]) == ("o", "r", 7)
        self.pages += 1
        start = int(variables.get("endCursor") or 0)
        end = start + self.page_size
        nodes = [
            {"id": c["id"], "body": c["body"], "viewerDidAuthor": c["author"] == user}
            for c in self.comments[start:end]
        ]
        page = {"hasNextPage": end < len(self.comments), "endCursor": str(end)}
        pull = {"id": "PR_7", "comments": {"nodes": nodes, "pageInfo": page}}
        return 200, {"data": {"repository": {"pullRequest": pull}}}


class _Handler(BaseHTTPRequestHandler):
    github: FakeGitHub

    def do_CONNECT(self):
        self.send_error(502, "no real GitHub in tests")

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        user = USERS[self.headers["Authorization"].split()[-1]]
        code, reply = self.github.answer(user, request["query"], request["variables"])
        data = json.dumps(reply).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@dataclass
class Run:
    codes: dict[str, int] = field(default_factory=dict)
    log: str = ""
    summary: str = ""
    outputs: dict[str, str] = field(default_factory=dict)

    @property
    def green(self) -> bool:
        return not any(self.codes.values())


def _value(expression: str, context: dict[str, str]) -> str:
    """`a == 'b' && c == 'd'` ya da tek bir bağlam adı; bilinmeyen ad hatadır."""
    if "==" not in expression:
        return context[expression.strip()]
    sides = [part.split("==") for part in expression.split("&&")]
    return str(all(context[a.strip()] == b.strip(" '") for a, b in sides)).lower()


def _fill(text: str, context: dict[str, str]) -> str:
    return re.sub(r"\$\{\{(.+?)\}\}", lambda m: _value(m[1], context), text)


def run_action(
    cwd: Path,
    tmp: Path,
    github: FakeGitHub,
    *,
    base_sha: str = "",
    head_sha: str = "",
    event: str = "pull_request",
    **inputs: str,
) -> Run:
    """Adımları GitHub'daki sırayla ve kabukla koşar; biri düşerse kalanı atlanır."""
    tmp.mkdir(parents=True, exist_ok=True)
    output, summary = tmp / "output.txt", tmp / "summary.md"
    output.write_text("", encoding="utf-8")
    summary.write_text("", encoding="utf-8")
    given = {name.replace("_", "-"): value for name, value in inputs.items()}
    context = {
        "github.event_name": event,
        "github.event.pull_request.base.sha": base_sha,
        "github.event.pull_request.head.sha": head_sha,
        "github.event.pull_request.number": "7",
        **{f"inputs.{name}": str(spec["default"]) for name, spec in ACTION["inputs"].items()},
        "inputs.github-token": BOT_TOKEN,
        **{f"inputs.{name}": value for name, value in given.items()},
    }
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "GH_"))}
    runner = {
        **clean,
        "PATH": str(SCRIPTS) + os.pathsep + os.environ["PATH"],
        "GITHUB_ACTIONS": "true",
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(summary),
        "GITHUB_REPOSITORY": "o/r",
        "GITHUB_SERVER_URL": "http://github.localhost",
        "GITHUB_RUN_ID": "42",
        "RUNNER_TEMP": str(tmp),
        "GH_CONFIG_DIR": str(tmp / "gh"),
        "GH_NO_UPDATE_NOTIFIER": "1",
        "GH_TELEMETRY": "0",
        **{name: github.url for name in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")},
        "NO_PROXY": "",
        "no_proxy": "",
    }
    run = Run()
    for step in STEPS:
        name = step.get("name")
        if name in (None, "Install RefactorLens"):
            continue
        if "if" in step and _fill(step["if"], context) != "true":
            continue
        script = tmp / "step.sh"
        script.write_text(step["run"], encoding="utf-8", newline="\n")
        done = subprocess.run(
            [shutil.which("bash"), "--noprofile", "--norc", "-eo", "pipefail", str(script)],
            cwd=cwd,
            env={**runner, **{k: _fill(v, context) for k, v in step["env"].items()}},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        run.codes[name] = done.returncode
        run.log += done.stdout + done.stderr
        lines = output.read_text(encoding="utf-8").splitlines()
        run.outputs = dict(line.split("=", 1) for line in lines)
        context |= {f"steps.diff.outputs.{key}": value for key, value in run.outputs.items()}
        if done.returncode:
            break
    run.summary = summary.read_text(encoding="utf-8")
    return run
