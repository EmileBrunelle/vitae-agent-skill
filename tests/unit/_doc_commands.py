"""The command lines of the docs that run one of the scripts: SKILL.md, references/**/*.md, README*.md, templates/**/README*.

A command is what follows `<script>.py` in a fenced code line or an inline code span, cut at the shell's own
separators; a bare mention (`pick_design.py` FONTS, no argument) is a reference, not a command. Placeholders are
replaced by dummies so the arguments can go to the parser, which is all the tests do with them: nothing is run."""
import re
import shlex
from dataclasses import dataclass
from pathlib import Path

from _paths import REPO_ROOT, ROOT

SCRIPTS = ("gen_palette", "harvest_icons", "measure_fill", "pick_design", "vary", "verify_academic", "verify_guide", "verify_letter", "verify")
_CALL = re.compile(r"(?<![\w.-])(?:[\w./~<>-]*/)?(" + "|".join(SCRIPTS) + r")\.py\b(?P<rest>[^`]*)")
_CUT = re.compile(r"\s(?:\||>|<(?=\s)|&&|;|#|--\s)|;|\)\s|\)$|\s\(|[,.:]\s|[,.:]$|\s(?:—|–|and|or|then|and)\s")
_ANGLE = re.compile(r"<([^<>\n]*)>")
_DUMMIES = (                                           # placeholder text -> a value the parsers accept
    (re.compile(r"LEADING_?LO|^lo$", re.IGNORECASE), "0.5"), (re.compile(r"LEADING_?HI|^hi$", re.IGNORECASE), "1.0"),
    (re.compile(r"FILL_?MIN", re.IGNORECASE), "80"), (re.compile(r"FILL_?MAX", re.IGNORECASE), "90"),
    (re.compile(r"PAGES|^N$|^n$", re.IGNORECASE), "2"), (re.compile(r"\bppi\b|^dpi$", re.IGNORECASE), "150"),
    (re.compile(r"hue", re.IGNORECASE), "200"), (re.compile(r"^(iso(639\S*)?|lang\w*|code)$", re.IGNORECASE), "fr"), (re.compile(r"^(cc|region|country|iso3166\S*)$", re.IGNORECASE), "ca"),
    (re.compile(r"png", re.IGNORECASE), "page-1.png"), (re.compile(r"pdf", re.IGNORECASE), "cv.pdf"), (re.compile(r"toml", re.IGNORECASE), "data.toml"),
    (re.compile(r"facts", re.IGNORECASE), "facts.md"), (re.compile(r"typ|cv|letter|guide", re.IGNORECASE), "cv.typ"),
)


@dataclass(frozen=True)
class DocCommand:
    script: str          # "verify" ...
    argv: tuple[str, ...]
    file: str            # relative to the repo
    line: int
    text: str            # what the doc shows, for the failure message

    @property
    def where(self) -> str:
        return f"{self.file}:{self.line}"


def doc_files() -> list[Path]:
    return [ROOT / "SKILL.md", *sorted(REPO_ROOT.glob("README*.md")), *sorted((ROOT / "references").rglob("*.md")),
            *sorted(p for p in (ROOT / "templates").rglob("README*") if p.is_file())]


def _dummy(token: str) -> str:
    """A placeholder or a bare word of a doc line, as a value."""
    inner = token.strip("<>[]")
    for pattern, value in _DUMMIES:
        if pattern.search(inner):
            return value
    return "dummy"


def _tokens(rest: str) -> list[str]:
    rest = re.sub(r"\[|\]", " ", rest)                                       # [optional] arguments are given
    rest = _ANGLE.sub(lambda m: _dummy(m.group(1)), rest)
    rest = rest.replace("…", " ").replace("...", " ")
    try:
        words = shlex.split(rest)
    except ValueError:
        words = rest.split()
    out: list[str] = []
    for raw in words:
        word = raw if raw.startswith("-") or "|" not in raw else raw.split("|")[0]      # early|mid|senior: the first
        word = word.split("|")[0] if word.startswith("--") else word
        if not word or re.fullmatch(r"[.…]+", word):
            continue
        out.append(_dummy(word) if re.fullmatch(r"[A-Z][A-Z_]+|N", word) else word)      # EXPECTED_PAGES, FILL_MIN, N
    return out


def _spans(line: str, in_fence: bool) -> list[str]:
    if in_fence:
        return [line.strip().removeprefix("$ ")]
    return re.findall(r"`+([^`]+)`+", line)


def commands_of(path: Path) -> list[DocCommand]:
    rel = path.relative_to(REPO_ROOT).as_posix()
    out: list[DocCommand] = []
    fence = False
    pending: tuple[int, str] | None = None
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if raw.lstrip().startswith("```"):
            fence, pending = not fence, None
            continue
        for span in _spans(raw, fence):
            number_of, text = (pending[0], pending[1] + " " + span) if pending is not None and fence else (number, span)
            pending = (number_of, text.rstrip("\\").rstrip()) if fence and text.rstrip().endswith("\\") else None
            if pending is not None:
                continue
            call = _CALL.search(text)
            if call is None:
                continue
            rest = _CUT.split(call.group("rest"), maxsplit=1)[0]
            if not rest.strip():
                continue                                                # a mention, not a command
            argv = _tokens(rest)
            if argv:
                out.append(DocCommand(call.group(1), tuple(argv), rel, number_of, text.strip()))
    return out


def all_commands() -> list[DocCommand]:
    return [c for p in doc_files() for c in commands_of(p)]
