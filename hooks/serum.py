"""Serum pages of ppucdmd.org: authors and colorizations from data/serum.yml and data/serum/authors/.

MkDocs hook (see `hooks:` in mkdocs.yml). It
- reads data/serum.yml (licenses and other shared data) and data/serum/authors/<id>.yml (one file per
  author, with their colorizations; see tools/serum_data.py), checks it all, and puts it in
  `config.extra.serum` for the templates;
- adds a profile page for every author at /serum/authors/<id>/ (template serum-author.html);
- adds a page for every colorization at /serum/colorizations/<slug>/ (template serum-colorization.html);
- adds a page for every display of `extra.variants` at /displays/<id>/ (template display.html), with the
  colorizations made for it, and lists those on the variant as `v.colorizations`;
- gives the templates `serum_avatar(author)`: the author's avatar as a dot-matrix SVG (or picture);
- writes /serum/portal-data.json: the data as it is in the files, for the author portal
  (/serum/authors/edit/), which starts its forms from it.
"""
import copy
import json
import os
import re
import struct
import sys
from datetime import date

import yaml
from markupsafe import Markup, escape
from mkdocs.exceptions import PluginError
from mkdocs.structure.files import File

DATA = "data/serum.yml"
PORTAL_DATA = "serum/portal-data.json"  # in the built site
BACKGLASS_DATA = "data/backglass.yml"
BACKGLASS_DIR = "assets/img/serum/backglass"  # in theme/
SHOTS_DIR = "assets/img/serum/shots"  # in theme/: <slug>/<nn>.webp
VIDEO_DIR = "assets/img/serum/video"  # in theme/: <slug>.webp, the thumbnail of the video
RESERVED_IDS = {"edit", "index"}

# Avatar icons on a 12 x 12 dot matrix ("#" lit, "." unlit).
AVATARS = {
    "ball": [
        "....####....",
        "..########..",
        ".##########.",
        ".###..#####.",
        "####..######",
        "############",
        "############",
        "############",
        ".##########.",
        ".##########.",
        "..########..",
        "....####....",
    ],
    "flipper": [
        "............",
        ".###........",
        "#####.......",
        "######......",
        ".#######....",
        "..########..",
        "....#######.",
        "......#####.",
        "........###.",
        "............",
        "....####....",
        "....####....",
    ],
    "star": [
        ".....##.....",
        ".....##.....",
        "....####....",
        "....####....",
        "############",
        ".##########.",
        "..########..",
        "...######...",
        "...######...",
        "..###..###..",
        "..##....##..",
        ".##......##.",
    ],
    "heart": [
        "............",
        ".###....###.",
        "#####..#####",
        "############",
        "############",
        "############",
        ".##########.",
        "..########..",
        "...######...",
        "....####....",
        ".....##.....",
        "............",
    ],
    "skull": [
        "...######...",
        ".##########.",
        "############",
        "############",
        "##...##...##",
        "##...##...##",
        "############",
        ".#####.####.",
        "..########..",
        "..#.#..#.#..",
        "..########..",
        "...######...",
    ],
    "ghost": [
        "....####....",
        "..########..",
        ".##########.",
        ".##..##..##.",
        ".##..##..##.",
        ".##########.",
        ".##########.",
        ".##########.",
        ".##########.",
        ".##########.",
        ".##.##.##.#.",
        ".#..#..#..#.",
    ],
    "rocket": [
        ".....##.....",
        "....####....",
        "....####....",
        "...######...",
        "...##..##...",
        "...##..##...",
        "...######...",
        "...######...",
        "..########..",
        ".###.##.###.",
        ".##..##..##.",
        ".....##.....",
    ],
    "bolt": [
        "......####..",
        ".....####...",
        "....####....",
        "...####.....",
        "..#########.",
        ".#########..",
        ".....####...",
        "....####....",
        "...####.....",
        "..####......",
        "..###.......",
        ".##.........",
    ],
    "crown": [
        "............",
        "#....##....#",
        "##..####..##",
        "###.####.###",
        "############",
        "############",
        "############",
        ".##########.",
        ".##########.",
        "............",
        ".##########.",
        "............",
    ],
    "alien": [
        "....####....",
        "..########..",
        ".##########.",
        ".#..####..#.",
        ".#..####..#.",
        ".##########.",
        "..###..###..",
        "...######...",
        "....#..#....",
        "...##..##...",
        "..##....##..",
        "............",
    ],
}

# 5 x 7 letters for the "initials" avatar.
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "10001", "11001", "10101", "10011", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "10001", "01010", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
}

BACKGROUNDS = ["hex", "plasma", "sunset", "ocean", "lava", "matrix", "neon", "amber"]
COLORS = ["#3ee8ff", "#ffe31a", "#ff8a1c", "#ff3fa4", "#a66bff", "#5dffb0", "#ff4b4b", "#f2fbfd"]
GRID = 12


def initials(name):
    """Two letters for the initials avatar: the first letters of the words or capitals, else the first two."""
    chars = [c for c in name.upper() if c in FONT]
    words = re.findall(r"[A-Z0-9][a-z0-9]*|[a-z0-9]+", name)
    if len(words) >= 2:
        pick = (words[0][0] + words[1][0]).upper()
    else:
        pick = "".join(chars[:2])
    return "".join(c for c in pick if c in FONT)[:2] or "?"


def initials_bitmap(text):
    rows = ["." * GRID for _ in range(GRID)]
    width = len(text) * 6 - 1
    x0 = (GRID - width) // 2
    y0 = (GRID - 7) // 2
    grid = [list(r) for r in rows]
    for i, ch in enumerate(text):
        for y, line in enumerate(FONT[ch]):
            for x, bit in enumerate(line):
                if bit == "1":
                    grid[y0 + y][x0 + i * 6 + x] = "#"
    return ["".join(r) for r in grid]


def dots_svg(bitmap, color, label):
    """A square dot matrix: lit dots in the avatar colour (currentColor), unlit ones dark."""
    off, on = [], []
    for y, row in enumerate(bitmap):
        for x, bit in enumerate(row.ljust(GRID, ".")[:GRID]):
            (on if bit == "#" else off).append('<circle cx="%.1f" cy="%.1f" r="0.38"/>' % (x + 0.5, y + 0.5))
    return Markup(
        '<svg class="dmd-avatar-svg" viewBox="0 0 %d %d" role="img" aria-label="%s" style="color: %s">'
        '<g class="off">%s</g><g class="on">%s</g></svg>'
        % (GRID, GRID, escape(label), escape(color), "".join(off), "".join(on))
    )


def avatar_markup(author):
    av = author["avatar"]
    if av.get("image"):
        return Markup("")
    if av["preset"] == "initials":
        bitmap = initials_bitmap(initials(author["name"]))
    else:
        bitmap = AVATARS[av["preset"]]
    return dots_svg(bitmap, author["color"], author["name"])


def picture_name(game):
    """The file name of a game's backglass picture: "Sharkey's Shootout" -> sharkeys-shootout."""
    s = game.lower().replace("&", " and ").replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def webp_size(path):
    """Width and height of a WebP picture, read from its header (lossy, lossless or extended)."""
    with open(path, "rb") as f:
        head = f.read(30)
    if head[:4] != b"RIFF" or head[8:12] != b"WEBP":
        return None
    kind = head[12:16]
    if kind == b"VP8X":
        w = int.from_bytes(head[24:27], "little") + 1
        h = int.from_bytes(head[27:30], "little") + 1
    elif kind == b"VP8 ":
        w, h = struct.unpack("<HH", head[26:30])
        w, h = w & 0x3FFF, h & 0x3FFF
    elif kind == b"VP8L":
        bits = int.from_bytes(head[21:25], "little")
        w, h = (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    else:
        return None
    return w, h


def _fail(msg):
    raise PluginError("Serum data: " + msg)


def _serum_data(root):
    """tools/serum_data.py, which reads (and for the portal writes) the data files."""
    tools = os.path.join(root, "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import serum_data
    return serum_data


def _iso(value):
    if isinstance(value, date):
        return value.isoformat()
    return str(value) if value else ""


def _long_date(iso):
    """2026-01-15 -> 15 January 2026."""
    try:
        d = date.fromisoformat(iso)
    except ValueError:
        return iso
    return "%d %s %d" % (d.day, MONTHS[d.month - 1], d.year)


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]


def load(config):
    root = os.path.dirname(config.config_file_path)
    try:
        data = _serum_data(root).read_all(root)
    except (ValueError, yaml.YAMLError) as e:
        _fail(str(e))
    # The data as it is in the files, before it is filled in below: for the author portal.
    raw_authors = copy.deepcopy(data["authors"])
    raw_cols = copy.deepcopy(data["colorizations"])

    by_id = {}
    for a in data.get("authors") or []:
        aid = str(a.get("id", "")).strip()
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", aid) or aid in RESERVED_IDS:
            _fail("author id %r: use lower case letters, digits and dashes (not edit/index)" % aid)
        if aid in by_id:
            _fail("author id %r is used twice" % aid)
        a["id"] = aid
        a.setdefault("name", aid)
        a["aka"] = list(a.get("aka") or [])
        avatar = a.get("avatar") or "initials"
        if isinstance(avatar, dict):
            if not avatar.get("image"):
                _fail("author %s: avatar needs `image:`" % aid)
            a["avatar"] = {"image": avatar["image"]}
        else:
            if avatar != "initials" and avatar not in AVATARS:
                _fail("author %s: unknown avatar %r (use %s or initials)" % (aid, avatar, ", ".join(AVATARS)))
            a["avatar"] = {"preset": avatar}
        a["color"] = a.get("color") or COLORS[0]
        bg = a.get("background") or "hex"
        if isinstance(bg, dict):
            if not bg.get("image"):
                _fail("author %s: background needs `image:`" % aid)
            a["background"] = {"image": bg["image"]}
        else:
            if bg not in BACKGROUNDS:
                _fail("author %s: unknown background %r (use %s)" % (aid, bg, ", ".join(BACKGROUNDS)))
            a["background"] = {"preset": bg}
        a["works"] = []
        by_id[aid] = a

    # Backglass pictures: theme/assets/img/serum/backglass/<picture>.webp, credits in data/backglass.yml.
    credits = {}
    path = os.path.join(root, BACKGLASS_DATA)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            credits = {str(k): v for k, v in (yaml.safe_load(f) or {}).items()}
    glass_dir = os.path.join(root, "theme", BACKGLASS_DIR)
    shots_dir = os.path.join(root, "theme", SHOTS_DIR)
    video_dir = os.path.join(root, "theme", VIDEO_DIR)

    # The displays (extra.variants in mkdocs.yml) a colorization can be made for.
    variants = {str(v["id"]): v for v in config.extra.get("variants") or []}
    default_displays = [str(d) for d in data.get("default_displays") or []]
    for d in default_displays:
        if d not in variants:
            _fail("default_displays: unknown display %r (use %s)" % (d, ", ".join(variants)))

    # Licenses: a colorization's own `license:`, else its main author's, else `default_license`. An id from
    # `licenses:` gets its name, explanation and link; anything else is shown as plain text.
    licenses = {str(k): v or {} for k, v in (data.get("licenses") or {}).items()}

    def license_of(value):
        if not value:
            return None
        value = str(value)
        lic = licenses.get(value)
        if lic is None:
            return {"id": "", "name": value, "text": "", "url": ""}
        return {"id": value, "name": str(lic.get("name") or value), "text": str(lic.get("text") or ""),
                "url": str(lic.get("url") or "")}

    cols = []
    slugs = {}
    for c, raw in zip(data.get("colorizations") or [], raw_cols):
        c["raw"] = raw
        if not c.get("game"):
            _fail("a colorization without `game:`")
        ids = c.get("authors") or []
        if not ids:
            _fail("%s: no authors" % c["game"])
        for aid in ids:
            if aid not in by_id:
                _fail("%s: unknown author %r" % (c["game"], aid))
        c["updated"] = _iso(c.get("updated"))
        c["updated_text"] = _long_date(c["updated"])
        c["license"] = license_of(c.get("license") or by_id[ids[0]].get("license") or data.get("default_license"))
        c["version"] = str(c.get("version") or "")
        c["rom"] = str(c.get("rom") or "")
        c["year"] = c.get("year") or ""
        c["maker"] = c.get("maker") or ""
        # The page of the colorization (/serum/colorizations/<slug>/), also the anchor of its row in the list.
        slug = str(c.get("slug") or picture_name(c["game"]))
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug) or slug in RESERVED_IDS:
            _fail("%s: slug %r: use lower case letters, digits and dashes" % (c["game"], slug))
        if slug in slugs:
            _fail("%s: the page name %r is taken by another colorization; give one of them `slug:`" % (c["game"], slug))
        slugs[slug] = c
        c["slug"] = c["key"] = slug
        c["author_list"] = [by_id[aid] for aid in ids]
        # Whose donation buttons the page shows: every author's, or only those of `donate_to`.
        donate_to = c.get("donate_to") or []
        if isinstance(donate_to, str):
            donate_to = [donate_to]
        for aid in donate_to:
            if aid not in by_id:
                _fail("%s: donate_to: unknown author %r" % (c["game"], aid))
        c["donate_authors"] = [by_id[aid] for aid in donate_to] if donate_to else c["author_list"]
        # Whose release on VPUniverse it is: the main author, unless `released_by` says otherwise.
        released_by = c.get("released_by") or ids[0]
        if released_by not in by_id:
            _fail("%s: released_by: unknown author %r" % (c["game"], released_by))
        c["released_by"] = by_id[released_by]
        # The description, as paragraphs (a blank line starts a new one), and the release notes.
        c["highlight"] = str(c.get("highlight") or "").strip()
        c["description"] = [p.strip() for p in re.split(r"\n\s*\n", str(c.get("description") or "")) if p.strip()]
        notes = []
        for n in c.get("release_notes") or []:
            if not isinstance(n, dict) or not n.get("version"):
                _fail("%s: every release note needs a version" % c["game"])
            day = _iso(n.get("date"))
            changes = n.get("changes") or []
            notes.append({"version": str(n["version"]), "date": day, "date_text": _long_date(day) if day else "",
                          "changes": [str(x) for x in (changes if isinstance(changes, list) else [changes])]})
        c["release_notes"] = notes
        c["displays"] = [str(d) for d in (c.get("displays") or default_displays)]
        for d in c["displays"]:
            if d not in variants:
                _fail("%s: unknown display %r (use %s)" % (c["game"], d, ", ".join(variants)))
        # Screenshots: theme/assets/img/serum/shots/<slug>/*.webp, in the order of their names.
        c["shots"] = []
        folder = os.path.join(shots_dir, slug)
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                if name.endswith(".webp"):
                    size = webp_size(os.path.join(folder, name)) or (0, 0)
                    c["shots"].append({"src": "%s/%s/%s" % (SHOTS_DIR, slug, name), "width": size[0], "height": size[1]})
        # The video (a YouTube link) and its thumbnail, kept on the site: theme/assets/img/serum/video/<slug>.webp.
        c["video"] = str(c.get("video") or "")
        thumb = os.path.join(video_dir, slug + ".webp")
        c["video_thumb"] = "%s/%s.webp" % (VIDEO_DIR, slug) if c["video"] and os.path.exists(thumb) else ""
        glass = str(c.get("backglass") or picture_name(c["game"]))
        if os.path.exists(os.path.join(glass_dir, glass + ".webp")):
            c["backglass"] = {"src": "%s/%s.webp" % (BACKGLASS_DIR, glass),
                              "credit": str((credits.get(glass) or {}).get("credit") or "")}
        elif c.get("backglass"):
            _fail("%s: no backglass picture %s/%s.webp" % (c["game"], BACKGLASS_DIR, glass))
        else:
            c["backglass"] = None
        cols.append(c)
        for aid in ids:
            by_id[aid]["works"].append(c)

    for a in by_id.values():
        a["works"].sort(key=lambda c: c["game"].lower())
        a["works"].sort(key=lambda c: c["updated"], reverse=True)
        a["latest"] = a["works"][0]["updated"] if a["works"] else ""

    cols.sort(key=lambda c: (c["game"].lower().lstrip("'\""), c["updated"]))
    authors = sorted(by_id.values(), key=lambda a: a["name"].lower())

    # Other colorizations of the same game, for the colorization pages.
    for c in cols:
        c["siblings"] = [o for o in cols if o is not c and o["game"] == c["game"]]

    # The colorizations of every display, in the order of the list.
    for vid, v in variants.items():
        v["colorizations"] = [c for c in cols if vid in c["displays"]]

    return {
        "authors": authors,
        "by_id": by_id,
        "colorizations": cols,
        "by_slug": slugs,
        "variants": variants,
        "makers": sorted({c["maker"] for c in cols if c["maker"]}),
        "hosted": sum(1 for c in cols if c.get("file")),
        "avatar_presets": ["initials"] + list(AVATARS),
        "avatar_bitmaps": AVATARS,
        "font": FONT,
        "backgrounds": BACKGROUNDS,
        "colors": COLORS,
        "raw_authors": raw_authors,
        "licenses": licenses,
        "default_license": str(data.get("default_license") or ""),
        "default_displays": default_displays,
    }


def on_config(config):
    config.extra["serum"] = load(config)
    return config


def on_files(files, config):
    for a in config.extra["serum"]["authors"]:
        names = ", ".join([a["name"]] + a["aka"])
        games = len(a["works"])
        content = (
            "---\n"
            "title: %s\n"
            "template: serum-author.html\n"
            "author: %s\n"
            "description: %s\n"
            "---\n"
        ) % (json.dumps(a["name"]), a["id"],
             json.dumps("Serum colorizations by %s: %d %s." % (names, games, "game" if games == 1 else "games")))
        files.append(File.generated(config, "serum/authors/%s.md" % a["id"], content=content))

    for c in config.extra["serum"]["colorizations"]:
        by = " and ".join(a["name"] for a in c["author_list"])
        made = "%s %s" % (c["maker"], c["year"]) if c["year"] else c["maker"]
        content = (
            "---\n"
            "title: %s\n"
            "template: serum-colorization.html\n"
            "colorization: %s\n"
            "description: %s\n"
            "---\n"
        ) % (json.dumps("%s · Serum colorization" % c["game"]), json.dumps(c["slug"]),
             json.dumps("Serum colorization of %s (%s) by %s, with screenshots and the displays it runs on."
                        % (c["game"], made, by)))
        files.append(File.generated(config, "serum/colorizations/%s.md" % c["slug"], content=content))

    for vid, v in config.extra["serum"]["variants"].items():
        n = len(v["colorizations"])
        content = (
            "---\n"
            "title: %s\n"
            "template: display.html\n"
            "display: %s\n"
            "description: %s\n"
            "---\n"
        ) % (json.dumps("DMD %d×%d" % (v["width"], v["height"])), json.dumps(vid),
             json.dumps("The PPUC/DMD %d×%d display: where to get it and the %d Serum %s made for it."
                        % (v["width"], v["height"], n, "colorization" if n == 1 else "colorizations")))
        files.append(File.generated(config, "displays/%s.md" % vid, content=content))
    return files


def portal_data(serum):
    """What the author portal needs: every author and colorization as written in the files (so a form
    starts from the real values, not the filled-in ones), with the pictures the site has for them."""
    def plain(v):
        return json.loads(json.dumps(v, default=str))

    cols = []
    for c in serum["colorizations"]:
        raw = plain(c["raw"])
        raw.pop("owner", None)
        cols.append({
            "slug": c["slug"],
            "owner": c["raw"]["owner"],
            "fields": raw,
            "backglass": c["backglass"]["src"] if c["backglass"] else "",
            "shots": [p["src"] for p in c["shots"]],
            "video_thumb": c["video_thumb"],
        })
    return {
        "authors": plain(serum["raw_authors"]),
        "colorizations": cols,
        "licenses": [{"id": k, "name": str(v.get("name") or k)} for k, v in serum["licenses"].items()],
        "default_license": serum["default_license"],
        "default_displays": serum["default_displays"],
        "displays": [{"id": vid, "width": v["width"], "height": v["height"]} for vid, v in serum["variants"].items()],
        "backgrounds": serum["backgrounds"],
        "colors": serum["colors"],
        "avatar_presets": serum["avatar_presets"],
    }


def on_post_build(config):
    path = os.path.join(config.site_dir, PORTAL_DATA)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(portal_data(config.extra["serum"]), f, ensure_ascii=False, separators=(",", ":"))


def on_env(env, config, files):
    # Escape everything a template prints, unless it is marked as HTML (Markup, `| safe`, macros, page
    # content). Authors change their texts through the author portal and a verified author's change goes
    # live without a review: a name or a description must never become HTML or a script on the site.
    env.autoescape = True

    def serum_avatar(author):
        """Dot-matrix avatar of an author (picture avatars are drawn by the templates, which know the page URL)."""
        if isinstance(author, str):
            author = config.extra["serum"]["by_id"][author]
        return avatar_markup(author)

    def serum_preset(name, color="#3ee8ff", text="AB"):
        bitmap = initials_bitmap(text) if name == "initials" else AVATARS[name]
        return dots_svg(bitmap, color, name)

    env.globals["serum_avatar"] = serum_avatar
    env.globals["serum_preset"] = serum_preset
    return env
