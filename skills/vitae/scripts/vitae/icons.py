# CLI module behind scripts/harvest_icons.py. Run the script rather than reading this file to save context.
# Usage: python3 scripts/harvest_icons.py <cv folder> | --print-pins   (writes <cv folder>/icons.typ; --print-pins prints the PINNED table)
"""Fetch the contact/platform mark path data into a generated `icons.typ`.

Run this at CV-BUILD time, in the folder that holds the `.typ` and its
`lib.typ` copy, just before `typst compile`:

    python3 scripts/harvest_icons.py <folder>      # writes <folder>/icons.typ
    python3 scripts/harvest_icons.py --print-pins  # regenerate the PINNED table (SHA-256 pins); writes nothing

Why fetch instead of vendoring: the path data is third-party artwork (Bootstrap
Icons, Tabler, Phosphor — all MIT). This repo ships none of it; it ships the
address. `lib.typ` does `#import "icons.typ": *`, so the generated file must
sit beside the `lib.typ` that imports it — Typst resolves an import relative to
the importing file, symlinks included. Never point this at `templates/`: the
`icons.typ` committed there is the EMPTY fallback that makes that import
resolve with no network and no script run, and overwriting it would put
third-party artwork in the repo and noise in `git status`.

The file is ALWAYS written, including when the API is unreachable — then with
empty strings. Typst has no "if this file exists", so unconditional generation
is what makes graceful degradation possible without conditional logic in the
document: an empty body makes `pmark` render nothing, the contact line keeps
its URL in plain text, and the CV stays valid and ATS-readable. A failure is
loud on stderr but never fails the build (exit status stays 0).

Adding a kit: add its vars to ICONS below and teach `marks()` in lib.typ about
them. Prefer FILL-based sets (Tabler *-filled, Phosphor *-fill, Bootstrap
*-fill): a stroke icon is REFUSED here (it renders as a solid blob through
`pmark`, which substitutes the colour into `currentColor` and fills).
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import sys
import unicodedata
import urllib.request

from vitae.core.cliargs import Parser
from vitae.core.narrow import is_object_dict

API = "https://api.iconify.design"

# Typst variable name -> "<iconify prefix>:<icon name>". lib.typ reads
# `<var>-body` and `<var>-vb`.
ICONS: dict[str, str] = {
    # default kit: Bootstrap brand marks + Tabler filled generics
    "li": "bi:linkedin",
    "gh": "bi:github",
    "mail": "tabler:mail-filled",
    "web": "tabler:world-filled",
    "phone": "tabler:phone-filled",
    "pin": "tabler:map-pin-filled",
    # phosphor kit
    "ph-envelope_simple_fill": "ph:envelope-simple-fill",
    "ph-globe_fill": "ph:globe-fill",
    "ph-phone_fill": "ph:phone-fill",
    "ph-map_pin_fill": "ph:map-pin-fill",
    # bootstrap kit
    "bi-envelope_fill": "bi:envelope-fill",
    "bi-globe": "bi:globe",
    "bi-telephone_fill": "bi:telephone-fill",
    "bi-geo_alt_fill": "bi:geo-alt-fill",
}

# SHA-256 (body, viewBox) per ICONS var, of the exact strings main() writes to
# icons.typ. A harvested icon whose body or viewBox hashes differently, or whose
# var is absent here, is rejected like an unusable body (the mark is omitted).
# Regenerate after a deliberate upstream bump:
#   python3 scripts/harvest_icons.py --print-pins   (paste the output below)
PINNED: dict[str, tuple[str, str]] = {
    "li": ("d00a9d15e3244ecbda6da8ce58abf583d936dfd31cf46ff06a2cf02b7adbcaf7",
           "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "gh": ("1489a0adc5ee5af79db6e7d4870011c7bf92b89f0deab69b6e001ce9e2f55a1d",
           "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "bi-envelope_fill": ("1a7b3ce84b4180a6cb818e24937d8c1906bb9a921fd1726e16e30cb2ae43533a",
                         "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "bi-globe": ("c1e7317e565f823edcdf9c65f16b73244381096ec43e12975e0354cb962b92b8",
                 "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "bi-telephone_fill": ("9aee8eaf026f640ba932ca350cde3bc12251efdfe386b8aac5e04373e13f07c1",
                          "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "bi-geo_alt_fill": ("f0fc1eb2239e791cd50140f877f371c7c215eab6580559152505c0a74affb3da",
                        "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "mail": ("2d551229969ab69896b269a9897ad3a5257f6900ff0fe7bc9cb96d9bf7fb0ea7",
             "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "web": ("a91916aa37e34f952a004ae3e991674ae9d3aa32a055f39eb09b22016361d6a6",
            "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "phone": ("c0d53f866c2321df82883896ebd4ad6ef3b29a3e1fcfd27a5174fc5c21ea2a53",
              "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "pin": ("feca0b6f01aba42959c56db5c1b9e07509ece740820135c6ded53ed36016c977",
            "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "ph-envelope_simple_fill": ("707d6a4f22f127f1b4cb745d463e313ba14c79569f3e3ea629be25941f08ed4d",
                                "bb907cb5eaea23751042a034008fb1301e036b66d4c749b76bb58d6263625587"),
    "ph-globe_fill": ("da942d448aab6f5ad575d9497236bc811b872fc633dd57e4226f2f245bceb8a0",
                      "bb907cb5eaea23751042a034008fb1301e036b66d4c749b76bb58d6263625587"),
    "ph-phone_fill": ("acbb68c736424b54a2a8afdcd11d6ed375bcc426ea6957b1e9e0d4f066c33b69",
                      "bb907cb5eaea23751042a034008fb1301e036b66d4c749b76bb58d6263625587"),
    "ph-map_pin_fill": ("8f1c39cb3df4bad6d0c4b3d1dfb73434e7a0c9919a0b0bc2e62a221e799af5a5",
                        "bb907cb5eaea23751042a034008fb1301e036b66d4c749b76bb58d6263625587"),
}

# The kit `marks()` in templates/lib.typ uses by default (kit: "tabler"): the six
# contact marks. The phosphor and bootstrap kits are opt-in alternatives.
DEFAULT_KIT = ("mail", "web", "phone", "pin", "li", "gh")


def fetch(url: str) -> object:
    """The decoded JSON reply; the caller checks its shape."""
    req = urllib.request.Request(url, headers={"User-Agent": "vitae-harvest/2.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"response over {MAX_BYTES} bytes")
    return json.loads(raw)


MAX_BYTES = 2_000_000


def clean(v: object, cap: int = 80) -> str:
    """A fetched value made safe for a `//` comment: every whitespace, control,
    format and separator char (any Unicode line break included) becomes one
    space; capped in length."""
    s = "".join(" " if unicodedata.category(c)[0] in "CZ" else c
                for c in str(v))
    return " ".join(s.split())[:cap]
NUM = re.compile(r"\d{1,6}(?:\.\d{1,6})?\Z")


def typst_str(s: str) -> str:
    """A Typst string literal for `s`: backslash and quote escaped first, every
    control char / line separator as \\u{..}, so no content can leave the string."""
    out: list[str] = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ord(ch) < 32 or ord(ch) in (0x7f, 0x2028, 0x2029, 0x85):
            out.append(f"\\u{{{ord(ch):x}}}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def pinned(var: str, name: str, body: str, vb: str) -> bool:
    """True when body and viewBox both match PINNED[var]; else a warning and False."""
    pin = PINNED.get(var)
    if pin is None or pin != (sha256(body), sha256(vb)):
        print(f"WARN  ICONS: {var} ('{name}') content changed upstream; not pinned; omitted",
              file=sys.stderr)
        return False
    return True


def fetch_set(prefix: str, names: list[str]) -> tuple[dict[str, object], dict[str, object]]:
    """(icons dict, collection meta) for one set; ({}, {}) on any failure."""
    try:
        colls = fetch(f"{API}/collections?prefix={prefix}")
        coll = colls.get(prefix, {}) if is_object_dict(colls) else None
        data = fetch(f"{API}/{prefix}.json?icons={','.join(names)}")
        if not is_object_dict(data) or not is_object_dict(coll):
            raise ValueError("unexpected reply shape")
    except (OSError, http.client.HTTPException, ValueError, RecursionError) as e:   # network, DNS, HTTP, bad JSON (JSONDecodeError is a ValueError), JSON nested too deep
        print(f"WARN  ICONS: {prefix} unreachable ({e}) — marks will be omitted, "
              f"contact lines keep their URLs as text", file=sys.stderr)
        return {}, {}
    if data.get("not_found"):
        print(f"WARN  ICONS: {prefix}: not in set: {data['not_found']}", file=sys.stderr)
    return data, coll


def usable(var: str, name: str, icon: object) -> str | None:
    """Body of a fill-based icon, or None with a reason on stderr."""
    if not is_object_dict(icon) or not isinstance(body := icon.get("body"), str) or not body.strip():
        print(f"WARN  ICONS: {var} ('{name}') has no usable body; omitted",
              file=sys.stderr)
        return None
    try:
        body.encode("utf-8")
    except UnicodeEncodeError:
        print(f"WARN  ICONS: {var} ('{name}') body is not valid text; omitted",
              file=sys.stderr)
        return None
    if "<" not in body or len(body) > 50_000:
        print(f"WARN  ICONS: {var} ('{name}') body is not SVG markup; omitted",
              file=sys.stderr)
        return None
    if 'fill="none"' in body or re.search(r'\bstroke="(?!none)', body):
        print(f"WARN  ICONS: {var} ('{name}') is stroke-based — pmark fills the "
              f"path, so it would render as a blob; omitted", file=sys.stderr)
        return None
    if icon.get("hidden"):
        # Withdrawn-but-served marks (LinkedIn's, pulled over brand-guideline
        # enforcement): the licence grant holds, but the path stops tracking
        # the logo and may be purged. Say so rather than degrade silently.
        print(f"WARN  ICONS: {var} ('{name}') is hidden/deprecated upstream — "
              f"served for compatibility, no longer maintained", file=sys.stderr)
    return body


# ponytail: no cache — every CV build spends 2 requests per set (/collections + /{prefix}.json)
# and a build with no network gets no marks at all. Ceiling: fine at one CV per
# session. If builds get frequent or offline-first matters, cache the last good
# icons.typ under ~/.cache/vitae/ and copy it in when the fetch fails.
def build_parser() -> Parser:
    ap = Parser(description="Write icons.typ (the icon set the templates import) into a folder.",
                                 epilog="a folder starting with '-' needs '--' before it", allow_abbrev=False)
    ap.add_argument("folder", nargs="?", help="the folder icons.typ is written into (required unless --print-pins is given)")
    ap.add_argument("--print-pins", action="store_true",
                    help="fetch the icons and print the PINNED table (SHA-256 of each body and viewBox) "
                         "to paste into icons.py; writes nothing")
    return ap


def main() -> None:
    ap = build_parser()
    args = ap.parse_intermixed_args()
    if not args.print_pins and args.folder is None:
        ap.error("the following arguments are required: folder")
    out = "" if args.folder is None else args.folder.rstrip("/") + "/icons.typ"

    by_prefix: dict[str, list[tuple[str, str]]] = {}
    for var, ref in ICONS.items():
        prefix, name = ref.split(":", 1)
        by_prefix.setdefault(prefix, []).append((var, name))

    lines = ["// GENERATED by scripts/harvest_icons.py — do not edit, do not",
             "// commit. Icon path data fetched from the Iconify API",
             f"// ({API}) when this CV was built; the same data the npm icon",
             "// packages publish. An empty value means the fetch failed: the",
             "// mark is then simply not drawn.", ""]
    got = 0
    pins: list[str] = []
    ok_vars: set[str] = set()
    for prefix, wanted in by_prefix.items():
        data, coll = fetch_set(prefix, [n for _, n in wanted])
        icons = data.get("icons", {})
        if not is_object_dict(icons):
            icons = {}
        dw, dh = data.get("width", 16), data.get("height", 16)
        lic = coll.get("license", {})
        if not is_object_dict(lic):
            lic = {}
        lines.append(f"// {clean(coll.get('name', prefix))} — "
                     f"{clean(lic.get('title', '?'))} "
                     f"({clean(lic.get('url', '?'))}), set version "
                     f"{clean(coll.get('version', '?'))}")
        for var, name in wanted:
            icon = icons.get(name)
            body = usable(var, name, icon) if icon else None
            if body is None or not is_object_dict(icon):   # usable() only accepts a dict
                lines += [f'#let {var}-body = ""', f'#let {var}-vb = ""']
                continue
            w, h = str(icon.get("width", dw)), str(icon.get("height", dh))
            if not (NUM.match(w) and NUM.match(h)):
                print(f"WARN  ICONS: {var} ('{name}') has a non-numeric size; omitted",
                      file=sys.stderr)
                lines += [f'#let {var}-body = ""', f'#let {var}-vb = ""']
                continue
            vb = f"0 0 {w} {h}"
            if args.print_pins:
                pins.append(f'    "{var}": ("{sha256(body)}",\n{" " * 4}{" " * (len(var) + 5)}"{sha256(vb)}"),')
                continue
            if not pinned(var, name, body, vb):
                lines += [f'#let {var}-body = ""', f'#let {var}-vb = ""']
                continue
            got += 1
            ok_vars.add(var)
            lines += [f'#let {var}-body = {typst_str(body)}',
                      f'#let {var}-vb = {typst_str(vb)}']
        lines.append("")

    if args.print_pins:
        if len(pins) < len(ICONS):
            have = {p.split('"')[1] for p in pins}
            sys.exit(f"FAIL  ICONS: --print-pins got {len(pins)}/{len(ICONS)} icons; missing: "
                     + ", ".join(v for v in ICONS if v not in have))
        print("PINNED: dict[str, tuple[str, str]] = {\n" + "\n".join(pins) + "\n}")
        return

    if os.path.islink(out):
        sys.exit(f"FAIL  ICONS: {out} is a symlink — refusing to write through it")
    text = "\n".join(lines) + "\n"
    try:
        data_b = text.encode("utf-8")
    except UnicodeEncodeError as e:
        sys.exit(f"FAIL  ICONS: unencodable fetched text ({e}); {out} left untouched")
    tmp = f"{out}.tmp{os.getpid()}"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                 | getattr(os, "O_NOFOLLOW", 0), 0o644)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data_b)
    os.replace(tmp, out)
    print(f"{out}: {got}/{len(ICONS)} marks"
          + ("" if got == len(ICONS) else " — the rest render as no mark"))
    missing_default = [v for v in DEFAULT_KIT if v not in ok_vars]
    missing_generic = [v for v in missing_default if v not in ("li", "gh")]
    if missing_generic:
        print("WARN  ICONS: incomplete harvest — lib.typ `marks()` is all-or-nothing "
              "for the generic marks, so the contact line will be TEXT-ONLY (no generic icons). "
              f"Missing: {', '.join(missing_default)}. Re-run with network to get icons.",
              file=sys.stderr)
    elif missing_default:
        print("WARN  ICONS: incomplete harvest — "
              f"missing: {', '.join(missing_default)}; those brand marks fall back to the "
              "web (globe) mark, the other contact marks are kept. Re-run with network to get them.",
              file=sys.stderr)
    elif got != len(ICONS):
        print("NOTE  ICONS: the default kit is complete; only the optional phosphor/bootstrap "
              "kits are missing (used only if a template asks for them).", file=sys.stderr)
