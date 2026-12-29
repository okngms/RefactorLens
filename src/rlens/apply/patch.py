"""Patch doğrulama ve uygulama (`docs/02` §2, invariant 3-4).

Patch unified diff olarak gelir. Uygulanmadan önce dokunduğu dosyalar
çıkarılır ve izin kümesiyle karşılaştırılır: hedef sınıfın dosyası ve
`apply.allow_files`. Başka bir dosyaya dokunan patch reddedilir.

**Uygulama birebir içerik eşleşmesiyle yapılır, `git apply` ile değil.** İlk
gerçek koşuda model iki denemede de hunk başlığını satır numarasız yazdı
(`@@`) ve `git apply` patch'i konumlandıramadı; Windows'ta CRLF'li dosyaya LF
patch de uymazdı. Burada her hunk'ın kaldırılan ve korunan satırları dosyada
birebir aranır (satır sonu boşlukları hariç). Satır numaraları yalnızca aynı
blok birden fazla yerde geçiyorsa seçim için kullanılır. Eşleşme yoksa ya da
belirsizse patch reddedilir. Önce bütün dosyaların yeni içeriği hesaplanır,
sonra yazılır: bir hunk başarısızsa hiçbir dosya değişmez.

**Patch'in silmediği her satır bayt bayt korunur**: satır sonu, sondaki
boşluklar ve form feed gibi karakterler dahil. Bağlam satırında patch'teki metin
değil dosyadaki satır kalır. Eklenen satır dosyanın en sık satır sonunu alır.
Dosyanın son satırı patch'in eklediği satırsa satır sonuyla biter; patch o
satırın ardına `\\ No newline at end of file` yazdıysa bitmez. Korunan bir
satırın sonu yalnızca ardından gelen satırla birleşecekse değişir (`_joined`).

**Patch ya bütünüyle uygulanır ya nedeniyle reddedilir.** Anlaşılmayan bir
değişiklik sessizce atlansaydı sonuç yarım bir patch olurdu; belirsizlikte ret
doğrudur, modelin bir onarım hakkı vardır. Hunk'tan sonraki öneksiz satır
açıklama sayılır ve atlanır (modeller yazıyor), ama ardından yeni bir başlık
gelmeden `+`, `-` ya da girintili bir satır daha gelirse patch reddedilir.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import NamedTuple

from rlens.analysis.parser import source_lines
from rlens.apply.worktree import ApplyError, Worktree

_NULL = "/dev/null"
_HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@")
_PREFIX = "The patch does not apply cleanly"
_BOM = "\ufeff"

#: Dosya bölümünün `---`/`+++` dışındaki git satırları.
_METADATA = re.compile(
    r"diff --git |index [0-9a-f]+\.\.|(new file|deleted file|old|new) mode \d"
    r"|(dis)?similarity index \d|(rename|copy) (from|to) |Binary files |GIT binary patch"
)
#: Uygulanamayanlar: taşıma, kopya, ikili içerik, dosya izni (yeni dosyada 644 dışı).
_UNSUPPORTED = re.compile(
    r"(rename|copy) (from|to) |Binary files |GIT binary patch|(old|new) mode "
    r"|new file mode (?!(100|0)?644\s*$)"
)
_GIT_HEADER = re.compile(r"diff --git (\S+) (\S+)\s*$")
#: `git format-patch` imzası: `-- ` satırının ardındaki git sürümü.
_VERSION = re.compile(r"\d+(\.\w+)+( \(.*\))?\s*$")


class _Line(NamedTuple):
    tag: str
    """`" "` bağlam, `"-"` silinen, `"+"` eklenen."""
    text: str
    no_newline: bool = False
    """Ardından `\\ No newline at end of file` geldi mi."""


@dataclass
class _Hunk:
    old_start: int | None
    """Başlıktaki eski satır numarası; numarasız `@@`'da `None`."""
    lines: list[_Line] = field(default_factory=list)
    first: bool = False
    """Bölümün ilk hunk'ı: arama dosyanın başından başlar."""


@dataclass
class _FilePatch:
    old: str | None
    new: str | None
    hunks: list[_Hunk] = field(default_factory=list)

    @property
    def path(self) -> str:
        return self.new or self.old or ""


def _strip_prefix(raw: str) -> str | None:
    path = raw.split("\t", 1)[0].strip()
    if path == _NULL:
        return None
    if path.startswith(("a/", "b/")):
        path = path[2:]
    return path


def touched_paths(diff: str) -> list[str]:
    """Patch'in değiştirdiği, oluşturduğu ya da sildiği dosyalar, sırasıyla ve tekrarsız."""
    found: list[str] = []
    for line in source_lines(diff):
        candidates: list[str | None] = []
        if line.startswith(("--- ", "+++ ")):
            candidates = [_strip_prefix(line[4:])]
        elif header := _GIT_HEADER.match(line):
            candidates = [_strip_prefix(path) for path in header.groups()]
        elif line.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            candidates = [line.split(" ", 2)[2].strip()]
        found += [path for path in dict.fromkeys(candidates) if path and path not in found]
    return found


def validate_paths(paths: list[str], allowed: set[str]) -> None:
    """Dokunulan her dosya izinli mi ve depo içinde mi (invariant 4)."""
    if not paths:
        raise ApplyError("The patch names no file; expected a unified diff.")
    escaping = [
        p for p in paths if PurePosixPath(p).is_absolute() or ".." in PurePosixPath(p).parts
    ]
    if escaping:
        raise ApplyError(f"The patch reaches outside the repository: {', '.join(escaping)}")
    forbidden = [p for p in paths if p not in allowed]
    if forbidden:
        raise ApplyError(
            f"The patch changes files it may not change: {', '.join(forbidden)}. "
            "Only the target's file and `apply.allow_files` may change."
        )


def _refuse(reason: str) -> ApplyError:
    return ApplyError(f"{_PREFIX}: {reason}")


def _section(files: list[_FilePatch], old: str | None, new: str | None) -> None:
    """`---`/`+++` çiftinin açtığı bölümü `files`'ın sonuna koyar.

    Aynı dosyanın ikinci değişiklik bölümü birincisine eklenir: bütün hunk'lar
    özgün metne göre aranır. Oluşturma ya da silme başka bir bölümle birleşemez.
    """
    if old and new and old != new:
        raise _refuse(
            f"renaming {old} to {new} is not supported. Delete the old file (+++ /dev/null) "
            "and create the new one (--- /dev/null)."
        )
    path = new or old
    for known in files:
        if known.path == path:
            if not (old and new and known.old and known.new):
                raise _refuse(
                    f"{path} is created or deleted in one section and changed in another. "
                    "Use one section per file."
                )
            files.remove(known)
            files.append(known)
            return
    files.append(_FilePatch(old, new))


def _check_outside(line: str, number: int, file: _FilePatch | None, seen_files: bool) -> None:
    """Hunk'a ait olmayan satır atlanabilir mi; bir değişiklik olabilirse ret.

    `file`: satırın içinde durduğu dosya bölümü. `---` ayracı ve girintili satırlar
    yalnızca ilk bölümden önce serbesttir (`git format-patch` özeti).
    """
    if not line.strip() or line.startswith("\\"):
        return
    if file is not None and file.old is None:
        raise _refuse(
            f"line {number} of the patch: {file.path} is a new file; put its content in a "
            "hunk (@@) and start each line with +."
        )
    if line[0] in "+-" and (seen_files or line.rstrip() != "---"):
        raise _refuse(
            f"line {number} of the patch is a change outside any hunk. "
            "Start every hunk with @@ and every unchanged line inside it with a space."
        )
    if line[0] == " " and file is not None and file.hunks:
        raise _refuse(
            f"line {number} of the patch follows a line that is not part of the hunk. "
            "Start every unchanged line inside a hunk with a space."
        )


@dataclass
class _GitSection:
    """`diff --git` ile (ya da `new file mode` gibi bir satırla) açılan bölüm."""

    number: int
    line: str
    created: bool = False
    deleted: bool = False

    def no_header(self) -> ApplyError:
        return _refuse(
            f"the section at line {self.number} of the patch has no --- and +++ lines of its "
            "own. Start every section with them; for an empty new file write --- /dev/null and "
            "+++ b/<path> with no hunk, to delete an empty file --- a/<path> and +++ /dev/null."
        )

    def check(self, old: str | None, new: str | None) -> None:
        """Gelen `---`/`+++` çifti bu bölümün mü; değilse bölüm başlıksız kalmıştır."""
        named = _GIT_HEADER.match(self.line)
        same = all(
            path in [_strip_prefix(raw) for raw in named.groups()] if named else path in self.line
            for path in (old, new)
            if path and self.line.startswith("diff --git ")
        )
        if not same or (self.created and old) or (self.deleted and new):
            raise self.no_header()


def _parse(diff: str) -> list[_FilePatch]:
    files: list[_FilePatch] = []
    hunk: _Hunk | None = None
    first = False
    waiting: _GitSection | None = None
    """`---`/`+++` satırları henüz gelmemiş bölüm."""
    lines = source_lines(diff)
    index = 0
    while index < len(lines):
        line = lines[index]
        following = lines[index + 1] if index + 1 < len(lines) else ""
        if line.startswith("--- ") and following.startswith("+++ "):
            old, new = _strip_prefix(line[4:]), _strip_prefix(following[4:])
            if waiting is not None:
                waiting.check(old, new)
            _section(files, old, new)
            hunk, first, waiting = None, True, None
            index += 2
            continue
        if line.rstrip() == "--" and _VERSION.match(following):
            hunk = None
            index += 2
            continue
        if line.startswith("@@"):
            if waiting is not None:
                raise waiting.no_header()
            if not files:
                raise _refuse("a hunk comes before any file header.")
            match = _HUNK.match(line)
            hunk = _Hunk(int(match.group(1)) if match else None, first=first)
            first = False
            files[-1].hunks.append(hunk)
        elif _METADATA.match(line):
            if _UNSUPPORTED.match(line):
                raise _refuse(
                    f"line {index + 1} of the patch ({line.strip()}) is not supported. Only text "
                    "changes are: to move a file, delete it (+++ /dev/null) and create the new "
                    "one (--- /dev/null); leave file modes out."
                )
            if waiting is not None and line.startswith("diff --git "):
                raise waiting.no_header()
            waiting = waiting or _GitSection(index + 1, line)
            waiting.created |= line.startswith("new file mode ")
            waiting.deleted |= line.startswith("deleted file mode ")
            hunk = None
        elif hunk is not None and line.startswith("\\"):  # "\ No newline at end of file"
            if hunk.lines:
                hunk.lines[-1] = hunk.lines[-1]._replace(no_newline=True)
        elif hunk is not None and line == "":
            # Modeller boş bağlam satırının başındaki boşluğu sık atar.
            hunk.lines.append(_Line(" ", ""))
        elif hunk is not None and line[0] in " +-":
            hunk.lines.append(_Line(line[0], line[1:]))
        else:
            current = files[-1] if files and waiting is None else None
            _check_outside(line, index + 1, current, bool(files))
            hunk = None  # düz metin hunk'ı bitirir
        index += 1
    if waiting is not None:
        raise waiting.no_header()
    for file in files:
        for item in file.hunks:
            while item.lines and item.lines[-1][:2] == (" ", ""):
                item.lines.pop()  # sondaki boş satırlar bağlam değil, biçimlendirme
    return files


def _locate(lines: list[str], old: list[str], hunk: _Hunk, cursor: int, label: str) -> int:
    if not old:
        if hunk.old_start is None:
            raise ApplyError(
                f"{_PREFIX}: {label} adds lines but shows no context and no line number."
            )
        return min(hunk.old_start, len(lines))
    key = [text.rstrip() for text in old]
    width = len(old)
    matches = [
        start
        for start in range(cursor, len(lines) - width + 1)
        if [text.rstrip() for text in lines[start : start + width]] == key
    ]
    if not matches:
        raise ApplyError(f"{_PREFIX}: {label}: the lines to replace were not found in the file.")
    if len(matches) == 1:
        return matches[0]
    if hunk.old_start is not None and hunk.old_start - 1 in matches:
        return hunk.old_start - 1
    raise ApplyError(
        f"{_PREFIX}: {label} matches {len(matches)} places; include more context lines."
    )


def _dominant_eol(lines: list[str]) -> str:
    """En sık satır sonu; eşitlikte dosyada ilk görülen, hiç yoksa `\\n`."""
    ends = Counter(line[len(line.rstrip("\r\n")) :] for line in lines)
    del ends[""]
    return ends.most_common(1)[0][0] if ends else "\n"


def _joined(lines: list[str], eol: str) -> str:
    """Satırları, yan yana gelen ikisi tek satır olmayacak biçimde birleştirir.

    İki durumda araya karakter girer: satır sonu olmayan son satırın ardına ekleme
    ve `\\r` ile biten satırın hemen ardına düşen `\\n` (ikisi tek `\\r\\n` olurdu).
    """
    joined: list[str] = []
    for line in lines:
        if joined and not joined[-1].endswith(("\n", "\r")):
            joined[-1] += eol
        if joined and joined[-1].endswith("\r") and line.startswith("\n"):
            line = "\r" + line
        joined.append(line)
    return "".join(joined)


def _patched(text: str, file: _FilePatch) -> str:
    bom = _BOM if text.startswith(_BOM) else ""
    lines = source_lines(text.removeprefix(bom), keepends=True)
    eol = _dominant_eol(lines)
    # Aramalar özgün satırlarda yapılır: hunk başlığındaki numara özgün dosyanındır,
    # önceki hunk'ların eklediği satırlarla kaymaz.
    edits: list[tuple[int, int, list[str]]] = []
    cursor = 0
    for number, hunk in enumerate(file.hunks, start=1):
        label = f"hunk {number} of {file.path}"
        cursor = 0 if hunk.first else cursor
        # BOM istemde görünür; model ilk satırda onu yazabilir de atabilir de.
        shown = [line._replace(text=line.text.removeprefix(bom)) for line in hunk.lines]
        at = _locate(lines, [line.text for line in shown if line.tag != "+"], hunk, cursor, label)
        cursor = at
        new: list[str] = []
        for line in shown:
            if line.tag == "+":
                new.append(line.text + ("" if line.no_newline else eol))
                continue
            if line.tag == " ":
                new.append(lines[cursor])
            cursor += 1
        edits.append((at, cursor, new))
    result: list[str] = []
    done = 0
    for start, end, new in sorted(edits, key=lambda edit: edit[:2]):
        if start < done:
            raise _refuse(f"two hunks of {file.path} change the same lines.")
        result += [*lines[done:start], *new]
        done = end
    return bom + _joined([*result, *lines[done:]], eol)


def _created(file: _FilePatch) -> str:
    """Yeni dosyanın içeriği. `+`'sız boş satır boş satırdır; başka `+`'sız satır reddedilir."""
    lines = [line for hunk in file.hunks for line in hunk.lines]
    if any(line.tag == "-" or (line.tag == " " and line.text.strip()) for line in lines):
        raise _refuse(f"{file.path} is a new file; start each of its lines with +.")
    return _joined([line.text + ("" if line.no_newline else "\n") for line in lines], "\n")


def apply_to_directory(base: Path, diff: str) -> None:
    """Patch'i `base` altındaki dosyalara uygular; başarısızsa hiçbir şeye dokunmaz."""
    files = _parse(diff)
    if not files:
        raise ApplyError("The patch names no file; expected a unified diff.")
    results: dict[Path, str | None] = {}
    for file in files:
        target = Path(base) / file.path
        if file.old is None:
            if target.exists():
                raise ApplyError(f"{_PREFIX}: {file.path} already exists.")
            results[target] = _created(file)
            continue
        if not target.is_file():
            raise ApplyError(f"{_PREFIX}: {file.path} does not exist.")
        if file.new is not None and not file.hunks:
            raise ApplyError(f"{_PREFIX}: the patch has no hunk for {file.path}.")
        content = _patched(target.read_bytes().decode("utf-8"), file) if file.hunks else ""
        if file.new is None:
            if content.removeprefix(_BOM).strip():
                raise _refuse(
                    f"{file.path} is deleted, but its hunks do not remove all of its lines."
                )
            results[target] = None
            continue
        results[target] = content
    for target, content in results.items():
        if content is None:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content.encode("utf-8"))


def apply_patch(work: Worktree, diff: str) -> None:
    """Patch'i worktree'ye uygular (bkz. `apply_to_directory`)."""
    apply_to_directory(work.path, diff)
