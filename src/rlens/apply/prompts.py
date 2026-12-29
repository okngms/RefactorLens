"""`apply` patch prompt'u ve yanıt ayrıştırıcısı (`docs/02` §2.3).

`advise/prompts.py` deney protokolü gereği donmuş kalır; patch istemi ayrı bir
sözleşmedir ve burada yaşar.

**Prompt modelin kendi tahminini taşımaz.** Öneri metni (başlık ve `sketch`)
gönderilir, `expected_effect` gönderilmez. Model patch'i kendi tahminini
tutturacak biçimde yazabilseydi, v2.4'ün ölçtüğü şey — tahmin doğruluğu —
uygulama adımında şişerdi. Aynı gerekçeyle ölçümler ve eşikler de girmez.

**En dar yorum.** Faz 5 protokolündeki kural modele de verilir: önerinin
açıkça söylemediği hiçbir şey iyileştirilmez.
"""

from __future__ import annotations

import re

from rlens.analysis.parser import source_lines

SYSTEM_INSTRUCTION = """\
You apply one refactoring suggestion to Python code by writing a patch.

Rules you must follow:

1. Implement exactly what the suggestion says, and nothing the suggestion does \
not say. Do not tidy, rename, reformat or fix anything else.
2. Change only the files listed as allowed. A file marked as not existing yet \
may be created.
3. Keep the program's behaviour: callers outside these files must keep working.
4. Reply with a single unified diff inside one ```diff fenced block. Paths are \
relative to the repository root and use the a/ and b/ prefixes, for example \
--- a/app/orders.py and +++ b/app/orders.py.
5. Show only the regions that change, each with about three unchanged lines of \
context. Do not repeat code that stays the same. The lines you keep and remove \
must match the file exactly; line numbers in hunk headers may be approximate.
"""

#: Açılış: satır sonunda, önünde metin olabilir (`Patch: ```diff`).
_OPENING = re.compile(r"([^`]*)(`{3,})(?:diff|patch)[ \t]*$")
_FENCE = re.compile(r"[ \t]*(`{3,})([^`]*)$")
#: Çit dışında patch'in sürdüğünü gösteren satır; `- metin` açıklamadaki maddedir.
_PATCH_LINE = re.compile(r"@@|--- \S|\+\+\+ \S|diff --git |[-+](?! \S|[-+ \t]*$)")
#: Patch bloğunda önek taşıyabilen satırlar; başkası bloğa karışmış metindir.
_BODY_LINE = re.compile(r"[-+ \\]|@@|diff --git |index |\w+ (file )?mode |$")


class PatchFormatError(ValueError):
    """Yanıt sözleşmeye uymuyor; mesaj onarım prompt'una ve rapora girer."""


def build_patch_prompt(target: str, suggestion: dict, files: dict[str, str | None]) -> str:
    """Patch istemi. `files`: izinli yol → içerik; `None` henüz olmayan dosya."""
    lines = [
        f"Target: {target}",
        "",
        "## Suggestion to apply",
        f"Title: {suggestion.get('title') or '(untitled)'}",
        "",
        str(suggestion.get("sketch") or "").strip(),
        "",
        "## Files you may change",
    ]
    for path, content in files.items():
        state = "" if content is not None else " (does not exist yet; you may create it)"
        lines.append(f"- {path}{state}")
    for path, content in files.items():
        if content is None:
            continue
        lines += ["", f"### {path}", "```python", content.rstrip("\n"), "```"]
    return "\n".join(lines) + "\n"


#: Onarım istemine eklenen reddedilmiş patch'in üst sınırı (karakter).
REPAIR_PATCH_LIMIT = 2000


def build_repair_prompt(original: str, rejected: str | None, reason: str) -> str:
    """Tek onarım denemesi: özgün istem, reddin nedeni ve kısaysa reddedilen patch.

    Uzun patch eklenmez: ilk gerçek koşuda onarım istemi bütün dosyayı yeniden
    yazan bir patch taşıdı ve sağlayıcının dakikalık token sınırını aştı. Model
    özgün kodu ve öneriyi zaten yeniden görür; neden yeterlidir.
    """
    lines = [original.rstrip("\n"), "", "## Your previous reply was rejected", reason]
    if rejected and len(rejected) <= REPAIR_PATCH_LIMIT:
        lines += ["", "Rejected patch:", "```diff", rejected.rstrip("\n"), "```"]
    elif rejected:
        lines += ["", "(The rejected patch is too long to repeat here.)"]
    lines += ["", "Send one corrected unified diff in a ```diff block."]
    return "\n".join(lines) + "\n"


def _ambiguous() -> PatchFormatError:
    return PatchFormatError(
        "It is unclear where the ```diff block ends. Put the closing fence alone on its own "
        "line, and use a longer fence (````diff) if the patch itself contains ```."
    )


def _check_after(lines: list[str]) -> None:
    """Kapanıştan sonra patch sürüyor görünüyorsa ret: blok koddaki bir çitte kesilmiştir."""
    # Kapanışa bitişik girintili ya da işaretli satır, öneki unutulmuş ``` demektir.
    if lines and lines[0].strip() and lines[0][0] in " +-@":
        raise _ambiguous()
    fence: str | None = None
    named = False
    for line in lines:
        match = _FENCE.match(line)
        if fence is None:
            if match:
                fence, named = match.group(1), bool(match.group(2).strip())
            elif _PATCH_LINE.match(line):
                raise _ambiguous()
        elif match and len(match.group(1)) >= len(fence) and not match.group(2).strip():
            fence = None
        elif _PATCH_LINE.match(line) or (not named and line.startswith(("+", "-"))):
            raise _ambiguous()
    if fence is not None:
        raise _ambiguous()


def _block(lines: list[str], indent: str, ticks: str) -> tuple[list[str], int]:
    """Açılıştan sonraki satırlardan patch ve kapanışın sırası; sonu belirsizse ret."""
    marked = [index for index, line in enumerate(lines) if ticks in line]
    if not marked:
        raise PatchFormatError("The ```diff block is not closed.")
    end = next(
        (
            index
            for index in marked
            if (match := _FENCE.match(lines[index]))
            and len(match.group(1)) >= len(ticks)
            and not match.group(2).strip()
        ),
        None,
    )
    if end is None:
        # Son satıra yapışık kapanış (`+x```): yalnızca bloktaki tek ``` ise.
        end = marked[0]
        text = lines[end].rstrip().removesuffix(ticks)
        # Daha uzun dizi (`x`````) koddaki ters tırnakla kapanışın birleşimi olabilir.
        glued = lines[end].rstrip().endswith(ticks) and not text.endswith("`")
        glued = glued and ticks not in text
        if not glued or len(marked) > 1 or _changes(lines[end + 1 :]):
            raise _ambiguous()
        return [*lines[:end], text], end
    # Girintili ``` patch'in bağlam satırı da olabilir (` ` öneki ve ```).
    if not lines[end].startswith(f"{indent}`") and (
        marked[-1] != end or _changes(lines[end + 1 :])
    ):
        raise _ambiguous()
    inside = [index for index in marked if index < end]
    # Öneksiz çit satırı patch'in parçası olamaz: asıl kapanış ondan öncedir.
    if any(lines[index].removeprefix(indent).startswith("`") for index in inside):
        raise _ambiguous()
    # ``` ile biten satır yapışık kapanış da olabilir; ardı patch değilse öyledir.
    ends = [index for index in inside if lines[index].rstrip().endswith(ticks)]
    if ends and not all(_BODY_LINE.match(line) for line in lines[ends[0] + 1 : end]):
        raise _ambiguous()
    return lines[:end], end


def _changes(lines: list[str]) -> bool:
    return any(line.startswith(("+", "-", "@@")) for line in lines)


def parse_patch(reply: str) -> str:
    """Yanıttaki tek ```diff bloğu. Yoksa, birden fazlaysa, boşsa ya da sonu belirsizse ret.

    Çit satır satır okunur. Patch'in taşıdığı kodda da ``` geçebilir; yanlış yerde
    kesilen blok yarım patch demektir, bu yüzden iki okuması olan yanıt reddedilir.
    """
    lines = source_lines(reply)
    openings = [index for index, line in enumerate(lines) if _OPENING.match(line)]
    if not openings:
        raise PatchFormatError("The reply contains no ```diff block.")
    start = openings[0]
    before, ticks = _OPENING.match(lines[start]).groups()
    body, end = _block(lines[start + 1 :], "" if before.strip() else before, ticks)
    end += start + 1
    blocks = 1 + sum(index > end for index in openings)
    if blocks > 1:
        raise PatchFormatError(f"The reply contains {blocks} ```diff blocks; expected one.")
    _check_after(lines[end + 1 :])
    patch = "\n".join(body)
    if not patch.strip():
        raise PatchFormatError("The ```diff block is empty.")
    return patch + "\n"
