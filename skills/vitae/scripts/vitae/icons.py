# CLI module behind scripts/harvest_icons.py. Run the script rather than reading this file to save context.
# Usage: python3 scripts/harvest_icons.py <cv folder> | --print-pins   (writes <cv folder>/icons.typ; --print-pins prints the PINNED table)
"""Fetch the contact/platform mark path data into a generated `icons.typ`.

Run this at CV-BUILD time, in the folder that holds the `.typ` and its
`lib.typ` copy, just before `typst compile`:

    python3 scripts/harvest_icons.py <folder>      # writes <folder>/icons.typ
    python3 scripts/harvest_icons.py --print-pins  # regenerate the PINNED table (SHA-256 pins); writes nothing

Why fetch instead of vendoring: the path data is third-party artwork (Bootstrap
Icons, Tabler, Phosphor — MIT; Simple Icons — CC0). This
repo ships none of it; it ships the address. `lib.typ` does `#import "icons.typ": *`, so the generated file must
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
    # more brand marks (same in every kit): design, video/audio, writing, research, code
    "behance": "simple-icons:behance",
    "dribbble": "bi:dribbble",
    "artstation": "simple-icons:artstation",
    "instagram": "bi:instagram",
    "vimeo": "bi:vimeo",
    "youtube": "bi:youtube",
    "soundcloud": "simple-icons:soundcloud",
    "medium": "bi:medium",
    "substack": "bi:substack",
    "orcid": "simple-icons:orcid",
    "scholar": "simple-icons:googlescholar",
    "gitlab": "bi:gitlab",
    "stackoverflow": "bi:stack-overflow",
    "x": "bi:twitter-x",  # journalism / social
    "bluesky": "bi:bluesky",
    "mastodon": "bi:mastodon",
    "threads": "bi:threads",
    # music, film, photography, research, data/AI, crafts, live
    "bandcamp": "simple-icons:bandcamp",
    "spotify": "bi:spotify",
    "applemusic": "bi:apple-music",
    "imdb": "simple-icons:imdb",
    "flickr": "simple-icons:flickr",
    "researchgate": "simple-icons:researchgate",
    "academia": "simple-icons:academia",
    "huggingface": "simple-icons:huggingface",
    "etsy": "simple-icons:etsy",
    "twitch": "bi:twitch",
    "kick": "simple-icons:kick",
    "patreon": "simple-icons:patreon",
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
    "dribbble": ("25e1f6d7f98f321cf7cfd6bfb45155937ebc5cb7c224ee341e22c035ee4726b6",
                 "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "instagram": ("a0c88e2b9677562d4abcfece2fffbef3bf3f4df14506619a8c8589d8e8ace916",
                  "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "vimeo": ("a1b9a88b93f6d8251264b70dd3de71a4fe26541ae05e836666f6d8395584b753",
              "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "youtube": ("9816528b16ee34b6592ec15c3b621335cb19ae1899e944a9a81da4bb7810e9d2",
                "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "medium": ("528f00ebc50961c2134c310b20c63d0cd88074194c91c3d75b3250213cdd5321",
               "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "substack": ("f180582ac3d509da50ad0bd380756532828f83d474cffd01b1f0e833135efbdf",
                 "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "gitlab": ("07d1157ba424b686f4f8249d96eb6fa820ef626006d068172e407861cdee2b54",
               "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "stackoverflow": ("6685e80a3bbcbcfe4cf436a40fb8f34b320a1fd009f77b15f58d591c522e09f3",
                      "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "x": ("cad9cd7f3d27fd81ad58d181d4b63346e77e2336d9245a69a441a13f76ea7dc0",
          "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "bluesky": ("33fd3a177166cb013a9de701c5c939a7555fa73c6831aef71ed0a34bf0f4a711",
                "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "mastodon": ("606c3d83b693bad5b9737828273e0b03cf453e44c698ec85d3f1c3b9769514b4",
                 "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "threads": ("6801fa4c1a62b2df600b24bc551ca3421e3f72ebb7a80703db72d54e40624e62",
                "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "spotify": ("85e68771d9be16e358df10c3eeee8aff27a92340eaf28f11d2e58ac25cc97e61",
                "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "applemusic": ("e0727cc9dfc5a0ceee4974104a4e168a56e019528f60f597e6ec7e4981aec5e3",
                   "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "twitch": ("bf9910296874209ca2e403c7d9016a3c0d30ab1c99c70907b3292d6ca28586a2",
               "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "bi-envelope_fill": ("1a7b3ce84b4180a6cb818e24937d8c1906bb9a921fd1726e16e30cb2ae43533a",
                         "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "bi-globe": ("c1e7317e565f823edcdf9c65f16b73244381096ec43e12975e0354cb962b92b8",
                 "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "bi-telephone_fill": ("9aee8eaf026f640ba932ca350cde3bc12251efdfe386b8aac5e04373e13f07c1",
                          "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "bi-geo_alt_fill": ("f0fc1eb2239e791cd50140f877f371c7c215eab6580559152505c0a74affb3da",
                        "38a46f9089feb12e8cfb52354594610902578427590a908036c7e9d856217bbd"),
    "behance": ("bb6228ec600a330bb40d809f6fce6204c293d4f4a4897e54342bdb99be05287f",
                "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "artstation": ("18b435a60520a31dd15bdbf1c9f9fc91ad380a74fd9fcefc2435391038834b93",
                   "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "soundcloud": ("1662329028f6d0a469ccbbcf0524ebd03c0af5e6305d9e723b74027f9585d14c",
                   "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "orcid": ("8d9e6374348144d1176361af2818c3dfa6f799038c35e59754449257a2ed7a6c",
              "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "scholar": ("27fde05eb278d9981b487daa05c062269b379f55f428128b5828135df2c46480",
                "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "bandcamp": ("8daf7cb14469dbdac380e70d0afef6317ab9f65bfbd0338d0ba9e303799bb3c5",
                 "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "imdb": ("6cc3045cff51fc791836025021db01f3d659518b8f959c8677ed2a938f54a061",
             "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "flickr": ("86987426cbe3491f5b2c4a4a76e34f5af419e6c840ec958930742680bf6cc66b",
               "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "researchgate": ("e2e42413c9db34c1cf400d835647b521ee5c239163fc818226d1ac0132338e6f",
                     "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "academia": ("618349295430ac8db5729de98aaf2e032ca100cd40738c4158f573f6e8b7d427",
                 "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "huggingface": ("4dd478afff7ea25d268127f6cbacc0ab2f8a541d1b33ebc274a74334a427d808",
                    "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "etsy": ("c3f2cf8f569b9adfc7d0942d53892fc73450840fb32b6c28ba2dd3430fa6fcdd",
             "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "kick": ("07c5745e46f2c7c7ddd139b985cfc304071db23b599909cd400058221d9fdedf",
             "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
    "patreon": ("f6899df03df6d8ac3e651a9780f6b78990d6ede4af4730f7fb73e07b964926ef",
                "274a6512af0337eb5fd42283ef375e28851e749c899fdaadcc443ccf832da03e"),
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
