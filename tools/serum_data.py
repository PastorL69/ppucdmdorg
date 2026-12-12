"""Reading and writing the Serum data of ppucdmd.org.

The data lives in two places:
- data/serum.yml: what is shared (licenses, `default_license`, `default_displays`) and the explanation of
  every field;
- data/serum/authors/<id>.yml: one file per author, with their profile and the colorizations they are the
  main author of. The file name is the author's id.

Used by the MkDocs hook (hooks/serum.py) to read it all, and by the author portal (tools/portal_apply.py)
to write an author's file back. `dump_author()` writes a file in one fixed style, so a change made through
the portal only changes the lines that really changed.
"""
import json
import os
import re
from datetime import date

import yaml

SHARED = "data/serum.yml"
AUTHOR_DIR = "data/serum/authors"

# The order of the fields in an author file, and of a colorization in it. Fields not listed here are kept,
# after these.
PROFILE_FIELDS = ["name", "aka", "vpu", "github", "github_id", "signs", "website", "donate", "license", "bio",
                  "avatar", "color", "background"]
COLORIZATION_FIELDS = ["game", "maker", "year", "rom", "slug", "displays", "authors", "version", "updated",
                       "colors", "note", "license", "vpu", "file", "backglass", "video", "donate_to",
                       "released_by", "highlight", "description", "release_notes"]
NOTE_FIELDS = ["version", "date", "changes"]
# Fields that make a colorization too big for one line: it is then written one field per line.
LONG_FIELDS = {"highlight", "description", "release_notes"}

HEADER = (
    "# The Serum author {name} on ppucdmd.org: the profile, then the colorizations {name} is the main\n"
    "# author of. The fields are explained in data/serum.yml. Authors change this file through the author\n"
    "# portal (/serum/authors/edit/); editing it by hand is fine too.\n"
)


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def author_ids(root):
    folder = os.path.join(root, AUTHOR_DIR)
    if not os.path.isdir(folder):
        return []
    return sorted(n[:-4] for n in os.listdir(folder) if n.endswith(".yml"))


def read_author(root, aid):
    """The file of one author: {profile fields..., "colorizations": [...]}."""
    return load_yaml(os.path.join(root, AUTHOR_DIR, aid + ".yml"))


def read_all(root):
    """Everything, in the shape of the old single data/serum.yml: the shared data plus `authors` (each with
    its `id`) and `colorizations` (each with `authors`, the main author first, and `owner`, the id of the
    file it is in)."""
    data = load_yaml(os.path.join(root, SHARED))
    authors, cols = [], []
    for aid in author_ids(root):
        entry = read_author(root, aid)
        works = entry.pop("colorizations", None) or []
        if "id" in entry and entry["id"] != aid:
            raise ValueError("%s/%s.yml: the file name is the id, leave `id:` out" % (AUTHOR_DIR, aid))
        entry.pop("id", None)
        authors.append(dict(entry, id=aid))
        for c in works:
            if not isinstance(c, dict):
                raise ValueError("%s/%s.yml: every colorization must be a list item with fields" % (AUTHOR_DIR, aid))
            ids = c.get("authors") or [aid]
            if isinstance(ids, str):
                ids = [ids]
            if ids[0] != aid:
                raise ValueError("%s/%s.yml: %s: the first author must be %s (the file's author)"
                                 % (AUTHOR_DIR, aid, c.get("game"), aid))
            cols.append(dict(c, authors=list(ids), owner=aid))
    data["authors"] = authors
    data["colorizations"] = cols
    return data


# ---- Writing --------------------------------------------------------------------------------------------

_SPECIAL_START = set("-?:,[]{}#&*!|>'\"%@`")


def _needs_quotes(s, flow=False):
    if s == "" or s != s.strip() or "\n" in s or "\t" in s:
        return True
    if s[0] in _SPECIAL_START or ": " in s or " #" in s or s.endswith(":"):
        return True
    if flow and any(ch in s for ch in ",[]{}"):
        return True
    if any(ord(ch) < 32 for ch in s):
        return True
    try:
        back = yaml.safe_load(s)
    except yaml.YAMLError:
        return True
    return back != s


def _scalar(v, flow=False):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, date):
        return v.isoformat()
    if v is None:
        return "null"
    s = str(v)
    return json.dumps(s, ensure_ascii=False) if _needs_quotes(s, flow) else s


def _ordered(d, order):
    keys = [k for k in order if k in d] + [k for k in d if k not in order]
    return [(k, d[k]) for k in keys if d[k] not in (None, "", [], {})]


def _flow_value(v):
    if isinstance(v, dict):
        return "{ " + ", ".join("%s: %s" % (k, _flow_value(x)) for k, x in v.items()) + " }"
    if isinstance(v, list):
        return "[" + ", ".join(_flow_value(x) for x in v) + "]"
    return _scalar(v, flow=True)


def _is_simple_list(v):
    return isinstance(v, list) and all(not isinstance(x, (dict, list)) for x in v)


def _block_text(s, indent):
    """A text of several lines as a literal block (`|`)."""
    lines = [line.rstrip() for line in s.strip("\n").split("\n")]
    if not lines or lines[0][:1] == " ":
        return None
    pad = " " * indent
    return "|\n" + "\n".join((pad + line) if line else "" for line in lines)


def _field(key, value, indent):
    """One field of a block mapping, as text (without a line break at the end)."""
    pad = " " * indent
    if isinstance(value, str) and "\n" in value.strip("\n"):
        block = _block_text(value, indent + 2)
        if block:
            return "%s%s: %s" % (pad, key, block)
    if isinstance(value, dict) or (_is_simple_list(value) and len(_flow_value(value)) <= 70):
        return "%s%s: %s" % (pad, key, _flow_value(value))
    if isinstance(value, list):
        lines = ["%s%s:" % (pad, key)]
        for item in value:
            if isinstance(item, dict):
                lines.append(_mapping_item(item, indent + 2, NOTE_FIELDS))
            else:
                lines.append("%s  - %s" % (pad, _scalar(item)))
        return "\n".join(lines)
    return "%s%s: %s" % (pad, key, _scalar(value))


def _mapping_item(d, indent, order):
    """A mapping as a block list item ("- key: value" and the next fields under it)."""
    fields = _ordered(d, order)
    out = []
    for i, (k, v) in enumerate(fields):
        text = _field(k, v, indent + 2)
        if i == 0:
            text = " " * indent + "- " + text[indent + 2:]
        out.append(text)
    return "\n".join(out)


def _colorization(c, indent=2):
    c = {k: v for k, v in c.items() if k not in ("owner",)}
    fields = _ordered(c, COLORIZATION_FIELDS)
    if not any(k in LONG_FIELDS for k, _ in fields) and all(not isinstance(v, str) or "\n" not in v for _, v in fields):
        return " " * indent + "- { " + ", ".join("%s: %s" % (k, _flow_value(v)) for k, v in fields) + " }"
    return _mapping_item(dict(fields), indent, COLORIZATION_FIELDS)


def dump_author(aid, entry):
    """The text of data/serum/authors/<aid>.yml for an author: their profile fields and their colorizations
    (the ones they are the main author of; `authors` is left out when they are the only author)."""
    entry = dict(entry)
    entry.pop("id", None)
    works = entry.pop("colorizations", None) or []
    name = entry.get("name") or aid
    lines = [HEADER.format(name=name).rstrip("\n")]
    for k, v in _ordered(entry, PROFILE_FIELDS):
        lines.append(_field(k, v, 0))
    if works:
        lines.append("")
        lines.append("colorizations:")
        for c in works:
            c = dict(c)
            if list(c.get("authors") or [aid]) == [aid]:
                c.pop("authors", None)
            lines.append(_colorization(c))
    return "\n".join(lines) + "\n"


def write_author(root, aid, entry):
    os.makedirs(os.path.join(root, AUTHOR_DIR), exist_ok=True)
    text = dump_author(aid, entry)
    check = yaml.safe_load(text)
    if not isinstance(check, dict):
        raise ValueError("could not write the file of %s" % aid)
    with open(os.path.join(root, AUTHOR_DIR, aid + ".yml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return text


def picture_name(game):
    """The file name of a game's backglass picture, and the page name of its colorization:
    "Sharkey's Shootout" -> sharkeys-shootout."""
    s = game.lower().replace("&", " and ").replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")
