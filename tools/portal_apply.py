"""Apply a submission of the author portal to the Serum data.

The author portal (/serum/authors/edit/) sends a submission to the portal worker (portal/worker.js),
which puts it on a branch `portal/<login>` as portal/request.json, with the uploaded pictures in
portal/uploads/, and opens a pull request. The "Author portal" workflow (.github/workflows/portal.yml)
then runs this script on that branch. It

- checks who sent it: the GitHub account the worker signed in (`login`), against the `github:` field of
  the authors;
- checks every field and every picture, and applies the submission to data/serum/authors/<id>.yml (and the
  pictures to theme/assets/img/...);
- decides whether the change may go live at once (`auto`): only a verified author changing their own
  profile and colorizations. A claim of a profile, a new author, removing a colorization or changing who
  made it waits for a review;
- removes portal/ again, and writes what it did for the workflow: a summary for the pull request, and
  the draft releases (uploaded .cROMc files) to publish when it is merged.

Run from the root of the repo: python tools/portal_apply.py --result result.json --summary summary.md
Exit status 0: applied (see `auto`); 2: the submission is refused (the summary says why).
"""
import argparse
import io
import json
import os
import re
import shutil
import sys
import urllib.request
from datetime import date, datetime, timezone

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serum_data as sd  # noqa: E402

REQUEST = "portal/request.json"
UPLOADS = "portal/uploads"
AVATAR_DIR = "theme/assets/img/authors"
BACKGLASS_DIR = "theme/assets/img/serum/backglass"
SHOTS_DIR = "theme/assets/img/serum/shots"
VIDEO_DIR = "theme/assets/img/serum/video"
BACKGLASS_DATA = "data/backglass.yml"

AVATAR_PRESETS = ["initials", "ball", "flipper", "star", "heart", "skull", "ghost", "rocket", "bolt", "crown",
                  "alien"]
BACKGROUNDS = ["hex", "plasma", "sunset", "ocean", "lava", "matrix", "neon", "amber"]
RESERVED_IDS = {"edit", "index"}
# Field names in words, for the summary of a change.
LABELS = {"aka": "also known as", "maker": "manufacturer", "vpu": "VPUniverse link", "rom": "ROM",
          "displays": "displays", "highlight": "important description", "release_notes": "release notes",
          "donate_to": "coffee", "released_by": "released by", "colors": "colours", "file": "download"}
MAX_SHOTS = 9


class Refused(Exception):
    """The submission cannot be applied; the message says why, in words for the author."""


def today():
    return datetime.now(timezone.utc).date()


# ---- Checking the fields ---------------------------------------------------------------------------------

def version_nums(v):
    """"1.05", "v2.1" or "1.0 beta" as numbers to compare; None for a text like "Not yet released"."""
    m = re.match(r"v?\s*(\d+(?:\.\d+)*)", str(v or "").strip(), re.I)
    if not m:
        return None
    nums = [int(x) for x in m.group(1).split(".")]
    while len(nums) > 1 and nums[-1] == 0:
        nums.pop()
    return nums


def text(value, field, limit, required=False, lines=False):
    if value is None:
        value = ""
    if not isinstance(value, (str, int, float)):
        raise Refused("%s: expected text" % field)
    value = str(value).replace("\r\n", "\n").replace("\r", "\n")
    value = value.strip() if lines else " ".join(value.split())
    if lines:
        value = re.sub(r"\n{3,}", "\n\n", "\n".join(line.rstrip() for line in value.split("\n")))
    if required and not value:
        raise Refused("%s is required" % field)
    if len(value) > limit:
        raise Refused("%s is too long (at most %d characters)" % (field, limit))
    if any(ord(ch) < 32 and ch != "\n" for ch in value):
        raise Refused("%s contains characters that are not allowed" % field)
    return value


def url(value, field):
    value = text(value, field, 300)
    if value and not re.fullmatch(r"https://[^\s<>\"']+\.[^\s<>\"']+", value):
        raise Refused("%s: give a web address starting with https://" % field)
    return value


def vpu_path(value, field, kind):
    """A VPUniverse link or the part after /profile/ or /files/file/: 12345-some-name."""
    value = text(value, field, 200)
    if not value:
        return ""
    m = re.search(r"vpuniverse\.com/(?:profile|files/file)/([^/?#\s]+)", value)
    if m:
        value = m.group(1)
    value = value.strip("/")
    if not re.fullmatch(r"\d+-[a-z0-9-]+", value):
        raise Refused("%s: give the link to your %s on vpuniverse.com" % (field, kind))
    return value


def youtube(value, field):
    value = text(value, field, 200)
    if not value:
        return ""
    m = re.match(r"https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|live/)|youtu\.be/)"
                 r"([A-Za-z0-9_-]{11})", value)
    if not m:
        raise Refused("%s: give a YouTube link" % field)
    return "https://youtu.be/" + m.group(1)


def color(value):
    value = text(value, "Colour", 7)
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise Refused("Colour: pick one of the colours")
    return value.lower()


def name_list(value, field, limit=5):
    if isinstance(value, str):
        value = [x for x in value.split(",")]
    if not isinstance(value, list):
        raise Refused("%s: expected a list" % field)
    out = [text(x, field, 40) for x in value]
    out = [x for x in out if x]
    if len(out) > limit:
        raise Refused("%s: at most %d" % (field, limit))
    return out


def iso_date(value, field):
    if isinstance(value, date):
        return value
    value = text(value, field, 10)
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise Refused("%s: give a date like 2026-12-31" % field)


def slugify(s):
    return sd.picture_name(s)


# ---- Pictures -------------------------------------------------------------------------------------------

def upload_path(root, name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}\.(webp|png|jpg)", name):
        raise Refused("an uploaded picture has a name that is not allowed")
    path = os.path.join(root, UPLOADS, name)
    if not os.path.isfile(path):
        raise Refused("an uploaded picture is missing: %s" % name)
    return path


def save_picture(src, dest, mode, label):
    """Convert an uploaded picture to WebP, sized for its use: `avatar` 256x256 (cropped to a square),
    `backglass` 520 wide, `shot` at most 1280 wide, `video` 288x216 (cropped to 4:3)."""
    from PIL import Image, ImageOps

    try:
        im = Image.open(src, formats=["PNG", "JPEG", "WEBP"])
    except Exception:
        raise Refused("%s: the picture could not be read; use a PNG, JPEG or WebP file" % label)
    # The size from the header, before the picture is decoded: a small file can claim a huge picture.
    if im.width < 32 or im.height < 16 or im.width * im.height > 40_000_000:
        raise Refused("%s: the picture is too small or too large" % label)
    try:
        im.load()
    except Exception:
        raise Refused("%s: the picture could not be read; use a PNG, JPEG or WebP file" % label)
    im = ImageOps.exif_transpose(im).convert("RGB")
    if mode == "avatar":
        im = ImageOps.fit(im, (256, 256), Image.LANCZOS)
    elif mode == "video":
        im = ImageOps.fit(im, (288, 216), Image.LANCZOS)
    elif mode == "backglass":
        if im.width != 520:
            im = im.resize((520, max(1, round(im.height * 520 / im.width))), Image.LANCZOS)
    elif mode == "shot":
        if im.width > 1280:
            im = im.resize((1280, max(1, round(im.height * 1280 / im.width))), Image.LANCZOS)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    im.save(dest, "WEBP", quality=88 if mode == "shot" else 85, method=6)


def youtube_thumbnail(video, dest):
    """A copy of the video's YouTube picture, so the page itself loads nothing from YouTube. False if it
    could not be fetched (the page then shows the backglass instead)."""
    vid = video.rsplit("/", 1)[-1]
    try:
        req = urllib.request.Request("https://i.ytimg.com/vi/%s/hqdefault.jpg" % vid,
                                     headers={"User-Agent": "ppucdmd-portal"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
        save_picture(io.BytesIO(data), dest, "video", "Video picture")
        return True
    except Exception:
        return False


def add_backglass_source(root, name, who):
    """A line for a new backglass picture in data/backglass.yml (where every picture's source is noted),
    in alphabetical order, unless it has one."""
    path = os.path.join(root, BACKGLASS_DATA)
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    key = re.compile(r'^"?([a-z0-9-]+)"?:')
    entry = '%s: { source: "Uploaded by %s through the author portal" }' % (name, who.replace('"', "'"))
    for i, line in enumerate(lines):
        m = key.match(line)
        if m and m.group(1) == name:
            lines[i] = entry
            break
        if m and m.group(1) > name:
            lines.insert(i, entry)
            break
    else:
        while lines and lines[-1] == "":
            lines.pop()
        lines.append(entry)
        lines.append("")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


# ---- Applying -------------------------------------------------------------------------------------------

class Apply:
    def __init__(self, root, request, repo=""):
        self.root = root
        self.req = request
        self.repo = repo         # owner/name: uploaded files must be releases of this repo
        self.shared = sd.load_yaml(os.path.join(root, sd.SHARED))
        self.licenses = set(str(k) for k in (self.shared.get("licenses") or {}))
        self.files = {aid: sd.read_author(root, aid) for aid in sd.author_ids(root)}
        self.changes = []        # what changed, in words, for the summary
        self.review = []         # why it waits for a review (empty: it may go live at once)
        self.releases = []       # draft releases with uploaded files, published when it is merged
        self.written = set()     # author files to write

    # -- who --
    def login(self):
        login = str(self.req.get("login") or "")
        if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", login):
            raise Refused("the submission has no valid GitHub login")
        return login

    def github_id(self):
        gid = self.req.get("github_id")
        if not isinstance(gid, int) or isinstance(gid, bool) or gid <= 0:
            raise Refused("the submission has no valid GitHub account number")
        return gid

    def authors_of(self, login):
        return [aid for aid, e in self.files.items() if str(e.get("github") or "").lower() == login.lower()]

    def displays(self):
        """The display ids of `extra.variants` in mkdocs.yml (read as text: mkdocs.yml has !ENV tags)."""
        with open(os.path.join(self.root, "mkdocs.yml"), encoding="utf-8") as f:
            block = f.read().split("\n  variants:", 1)[-1]
        return re.findall(r"^\s+- id: ['\"]?([0-9]+x[0-9]+)", block, re.M)

    # -- the profile --
    def profile(self, aid, entry, p):
        if not isinstance(p, dict):
            return
        before = dict(entry)
        if "name" in p:
            entry["name"] = text(p["name"], "Name", 32, required=True)
        checks = {
            "aka": lambda v: name_list(v or [], "Also known as"),
            "bio": lambda v: text(v, "About you", 300),
            "vpu": lambda v: vpu_path(v, "VPUniverse profile", "profile"),
            "website": lambda v: url(v, "Website"),
            "donate": lambda v: url(v, "Donation link"),
        }
        new = {k: check(p[k]) for k, check in checks.items() if k in p}
        if "license" in p:
            lic = text(p.get("license"), "License", 40)
            if lic and lic not in self.licenses:
                raise Refused("License: pick one of the licenses")
            new["license"] = lic
        for k, v in new.items():
            if v:
                entry[k] = v
            else:
                entry.pop(k, None)
        if "color" in p:
            entry["color"] = color(p["color"])
        bg = p.get("background")
        if isinstance(bg, dict) and bg.get("preset"):
            if bg["preset"] not in BACKGROUNDS:
                raise Refused("Banner: pick one of the banners")
            entry["background"] = bg["preset"]
        av = p.get("avatar")
        if isinstance(av, dict):
            if av.get("upload"):
                src = upload_path(self.root, av["upload"])
                rel = "assets/img/authors/%s.webp" % aid
                save_picture(src, os.path.join(self.root, "theme", rel), "avatar", "Avatar")
                entry["avatar"] = {"image": rel}
                self.changes.append("Profile: a new avatar picture")
            elif av.get("preset"):
                if av["preset"] not in AVATAR_PRESETS:
                    raise Refused("Avatar: pick one of the avatars")
                entry["avatar"] = av["preset"]
        changed = [k for k in sd.PROFILE_FIELDS if before.get(k) != entry.get(k) and k != "avatar"]
        if before.get("avatar") != entry.get("avatar") and not (isinstance(av, dict) and av.get("upload")):
            changed.append("avatar")
        if changed:
            self.changes.append("Profile: " + ", ".join(LABELS.get(k, k) for k in changed))

    # -- colorizations --
    def all_cols(self):
        for aid, e in self.files.items():
            for c in e.get("colorizations") or []:
                yield aid, c

    def slug_of(self, c):
        return str(c.get("slug") or slugify(str(c.get("game") or "")))

    def find(self, slug):
        for aid, c in self.all_cols():
            if self.slug_of(c) == slug:
                return aid, c
        return None, None

    def col_fields(self, c, f, owner, is_new):
        """Check the fields of a colorization and set them on `c`. Returns the names of what changed."""
        before = json.loads(json.dumps(c, default=str))
        displays = self.displays()
        if "game" in f or is_new:
            c["game"] = text(f.get("game"), "Game", 80, required=True)
        checks = {
            "maker": lambda v: text(v, "Manufacturer", 40),
            "rom": lambda v: text(v, "ROM", 32),
            "version": lambda v: text(v, "Version", 30),
            "colors": lambda v: text(v, "Colours", 40),
            "vpu": lambda v: vpu_path(v, "VPUniverse link", "colorization"),
            "video": lambda v: youtube(v, "Video"),
            "highlight": lambda v: text(v, "Important description", 400),
            "description": lambda v: text(v, "Description", 5000, lines=True),
        }
        simple = {k: check(f[k]) for k, check in checks.items() if k in f}
        if simple.get("rom") and not re.fullmatch(r"[A-Za-z0-9_.-]+", simple["rom"]):
            raise Refused("%s: ROM: use the PinMAME ROM name, like afm_113b" % c["game"])
        year = f.get("year")
        if "year" not in f:
            pass
        elif year in (None, ""):
            simple["year"] = ""
        else:
            try:
                year = int(year)
            except (TypeError, ValueError):
                raise Refused("%s: Year: give a year like 1993" % c["game"])
            if not 1930 <= year <= 2100:
                raise Refused("%s: Year: give a year like 1993" % c["game"])
            simple["year"] = year
        if "license" in f:
            lic = text(f.get("license"), "License", 40)
            if lic and lic not in self.licenses:
                raise Refused("%s: License: pick one of the licenses" % c["game"])
            simple["license"] = lic
        if "displays" in f:
            ds = f.get("displays") or []
            if not isinstance(ds, list) or any(d not in displays for d in ds):
                raise Refused("%s: Displays: pick from the displays listed" % c["game"])
            default = [str(d) for d in self.shared.get("default_displays") or []]
            simple["displays"] = [] if sorted(ds) == sorted(default) else [d for d in displays if d in ds]
        # A version can only go up: not below the highest version the colorization had.
        if not is_new and simple.get("version"):
            now = version_nums(simple["version"])
            known = [c.get("version")] + [n.get("version") for n in c.get("release_notes") or [] if isinstance(n, dict)]
            tops = [(version_nums(v), v) for v in known if version_nums(v)]
            if now and tops:
                top, top_text = max(tops, key=lambda t: t[0])
                if now < top:
                    raise Refused("%s: Version: %s is lower than %s, the latest version; a version can't go down"
                                  % (c["game"], simple["version"], top_text))
        for k, v in simple.items():
            if v not in ("", None, []):
                c[k] = v
            else:
                c.pop(k, None)
        # Who made it, whose coffee button it shows, whose release it is.
        if "authors" in f:
            ids = f.get("authors") or [owner]
            if not isinstance(ids, list):
                raise Refused("%s: Authors: expected a list" % c["game"])
            ids = [owner] + [a for a in ids[1:] if a != owner]
            for a in ids:
                if a not in self.files:
                    raise Refused("%s: Authors: unknown author %r" % (c["game"], a))
            if len(set(ids)) != len(ids) or len(ids) > 6:
                raise Refused("%s: Authors: each author once, at most 6" % c["game"])
            old = list(c.get("authors") or [owner])
            if ids != old:
                self.review.append("%s: who made it changes (%s)" % (c["game"], ", ".join(ids)))
            if ids == [owner]:
                c.pop("authors", None)
            else:
                c["authors"] = ids
        ids = list(c.get("authors") or [owner])
        if "donate_to" in f:
            dt = f.get("donate_to") or []
            if not isinstance(dt, list) or any(a not in ids for a in dt):
                raise Refused("%s: Coffee: pick from the authors of this colorization" % c["game"])
            if dt and sorted(dt) != sorted(ids):
                c["donate_to"] = dt[0] if len(dt) == 1 else dt
            else:
                c.pop("donate_to", None)
        if "released_by" in f:
            rb = text(f.get("released_by"), "Released by", 40)
            if rb and rb not in ids:
                raise Refused("%s: Released by: pick one of the authors" % c["game"])
            if rb and rb != ids[0]:
                c["released_by"] = rb
            else:
                c.pop("released_by", None)
        # Release notes, newest first.
        if "release_notes" in f:
            notes = f.get("release_notes") or []
            if not isinstance(notes, list) or len(notes) > 60:
                raise Refused("%s: Release notes: at most 60 versions" % c["game"])
            out = []
            for n in notes:
                if not isinstance(n, dict):
                    raise Refused("%s: Release notes: every version needs a version number" % c["game"])
                v = text(n.get("version"), "Release notes version", 30)
                changes = n.get("changes") or []
                if isinstance(changes, str):
                    changes = changes.split("\n")
                changes = [text(x, "Release notes", 300) for x in changes]
                changes = [x for x in changes if x]
                if not v and not changes:
                    continue
                if not v:
                    raise Refused("%s: Release notes: every version needs a version number" % c["game"])
                if len(changes) > 40:
                    raise Refused("%s: Release notes %s: at most 40 changes" % (c["game"], v))
                item = {"version": v}
                d = iso_date(n.get("date"), "Release notes date")
                if d:
                    item["date"] = d
                if changes:
                    item["changes"] = changes
                out.append(item)
            if out:
                c["release_notes"] = out
            else:
                c.pop("release_notes", None)
        after = json.loads(json.dumps(c, default=str))
        changed = [LABELS.get(k, k) for k in sd.COLORIZATION_FIELDS if before.get(k) != after.get(k)]
        if not is_new and before.get("version") != after.get("version"):
            changed = [k for k in changed if k != "version"]
            changed.insert(0, "version %s → %s" % (before.get("version") or "-", after.get("version") or "-"))
        return changed

    def colorization(self, me, item):
        if not isinstance(item, dict):
            raise Refused("a colorization in the submission is not readable")
        slug = item.get("slug")
        f = item.get("fields") or {}
        if not isinstance(f, dict):
            raise Refused("a colorization in the submission is not readable")
        if slug:
            owner, c = self.find(slug)
            if c is None:
                raise Refused("the colorization %r does not exist (any more)" % slug)
            if me not in (c.get("authors") or [owner]):
                raise Refused("%s is not one of your colorizations" % c.get("game"))
            if item.get("remove"):
                self.files[owner]["colorizations"].remove(c)
                self.written.add(owner)
                self.changes.append("%s: removed" % c.get("game"))
                self.review.append("%s: removing a colorization" % c.get("game"))
                return
            is_new = False
        else:
            owner, c, is_new = me, {}, True
            self.files[me].setdefault("colorizations", []).append(c)
        label = str(f.get("game") or c.get("game") or "A new colorization")
        old_slug = self.slug_of(c) if not is_new else None
        changed = self.col_fields(c, f, owner, is_new)
        # Its page name stays the same when the game is renamed (the screenshots live under it).
        if is_new:
            slug = slugify(c["game"])
            taken = {self.slug_of(x) for _, x in self.all_cols() if x is not c}
            if not slug:
                raise Refused("Game: give the name of the machine")
            if slug in taken:
                slug = "%s-%s" % (slug, owner)
                if slug in taken:
                    raise Refused("%s: you already have a colorization of this game" % c["game"])
                c["slug"] = slug
        else:
            slug = old_slug
            if slugify(c["game"]) != slug:
                c["slug"] = slug
            elif c.get("slug") == slug:
                c.pop("slug", None)
        # A new file: uploaded by the worker as a draft release; published when this is merged.
        upload = item.get("file_upload")
        if isinstance(upload, dict) and upload.get("url"):
            link = str(upload["url"])
            repo = re.escape(self.repo) if self.repo else r"[\w.-]+/[\w.-]+"
            if not re.fullmatch(r"https://github\.com/%s/releases/download/serum/[\w./%%+-]+" % repo, link):
                raise Refused("%s: the uploaded file has an unexpected address" % c["game"])
            c["file"] = link
            rid = upload.get("release_id")
            if isinstance(rid, int):
                self.releases.append(rid)
            changed.append("a new file to download")
        if is_new or "version" in " ".join(changed) or (isinstance(upload, dict) and upload.get("url")):
            c["updated"] = today()
        # Pictures.
        glass = item.get("backglass_upload")
        if glass:
            src = upload_path(self.root, glass)
            name = str(c.get("backglass") or sd.picture_name(c["game"]))
            others = [x for _, x in self.all_cols() if x is not c and
                      str(x.get("backglass") or sd.picture_name(str(x.get("game") or ""))) == name]
            if others:
                name = slug
                c["backglass"] = slug
            save_picture(src, os.path.join(self.root, BACKGLASS_DIR, name + ".webp"), "backglass", "Backglass")
            add_backglass_source(self.root, name, self.files[me].get("name") or me)
            changed.append("a new backglass picture")
        shots = item.get("shots")
        if isinstance(shots, dict):
            changed += self.shots(slug, shots, c["game"])
        thumb = os.path.join(self.root, VIDEO_DIR, slug + ".webp")
        if c.get("video") and ("video" in changed or is_new):
            if not youtube_thumbnail(c["video"], thumb) and os.path.exists(thumb):
                os.remove(thumb)
        elif not c.get("video") and "video" in changed and os.path.exists(thumb):
            os.remove(thumb)
        ordered = {k: c[k] for k in sd.COLORIZATION_FIELDS if k in c}
        ordered.update({k: v for k, v in c.items() if k not in ordered})
        c.clear()
        c.update(ordered)
        if changed or is_new:
            self.written.add(owner)
            self.changes.append(("New colorization: %s" % c["game"]) if is_new else
                                ("%s: %s" % (label, ", ".join(changed))))

    def shots(self, slug, shots, game):
        """The screenshots: `keep` (the names of current ones, in the new order) and `add` (uploads)."""
        folder = os.path.join(self.root, SHOTS_DIR, slug)
        current = sorted(n for n in os.listdir(folder) if n.endswith(".webp")) if os.path.isdir(folder) else []
        keep = shots.get("keep")
        keep = current if keep is None else keep
        add = shots.get("add") or []
        if not isinstance(keep, list) or not isinstance(add, list) or any(k not in current for k in keep):
            raise Refused("%s: the screenshots in the submission do not match the site" % game)
        if len(keep) + len(add) > MAX_SHOTS:
            raise Refused("%s: at most %d screenshots" % (game, MAX_SHOTS))
        if keep == current and not add:
            return []
        data = []
        for name in keep:
            with open(os.path.join(folder, name), "rb") as f:
                data.append(("keep", f.read()))
        for name in add:
            data.append(("add", upload_path(self.root, name)))
        if os.path.isdir(folder):
            for name in current:
                os.remove(os.path.join(folder, name))
        os.makedirs(folder, exist_ok=True)
        for i, (kind, value) in enumerate(data, 1):
            dest = os.path.join(folder, "%02d.webp" % i)
            if kind == "keep":
                with open(dest, "wb") as f:
                    f.write(value)
            else:
                save_picture(value, dest, "shot", "Screenshot")
        words = []
        if add:
            words.append("%d new screenshot%s" % (len(add), "" if len(add) == 1 else "s"))
        if len(keep) < len(current):
            n = len(current) - len(keep)
            words.append("%d screenshot%s removed" % (n, "" if n == 1 else "s"))
        if not words:
            words.append("screenshots in a new order")
        return words

    # -- all of it --
    def run(self):
        req = self.req
        if req.get("version") != 1:
            raise Refused("the submission comes from an older version of the portal; reload the page")
        login = self.login()
        gid = self.github_id()
        mine = self.authors_of(login)
        kind = req.get("kind")
        aid = str(req.get("author") or "")
        if kind == "claim" and aid in mine:
            kind = "edit"
        if kind == "edit":
            if aid not in mine:
                raise Refused("@%s is not verified for the profile %r" % (login, aid))
            # A GitHub login can be renamed, and then taken by someone else; the account number cannot.
            known = self.files[aid].get("github_id")
            if known not in (None, "") and str(known) != str(gid):
                raise Refused("this GitHub account is not the one linked to the profile %s; "
                              "contact the PPUC/DMD team on Discord" % aid)
            if known in (None, ""):
                self.files[aid]["github_id"] = gid
                self.written.add(aid)
        elif kind == "claim":
            if aid not in self.files:
                raise Refused("the profile %r does not exist" % aid)
            if self.files[aid].get("github"):
                raise Refused("the profile %s is already linked to a GitHub account; if it is yours, "
                              "contact the PPUC/DMD team on Discord" % (self.files[aid].get("name") or aid))
            self.review.append("@%s claims the profile %s" % (login, self.files[aid].get("name") or aid))
            self.files[aid]["github"] = login
            self.files[aid]["github_id"] = gid
            self.changes.append("Profile: linked to the GitHub account @%s" % login)
            self.written.add(aid)
        elif kind == "new":
            name = text((req.get("profile") or {}).get("name"), "Name", 32, required=True)
            aid = slugify(aid or name)
            if not aid or aid in RESERVED_IDS:
                raise Refused("Name: use letters or digits")
            base, n = aid, 2
            while aid in self.files:
                aid, n = "%s-%d" % (base, n), n + 1
            self.files[aid] = {"name": name, "github": login, "github_id": gid, "color": "#3ee8ff",
                               "background": "hex"}
            self.review.append("@%s is a new author (%s)" % (login, name))
            self.changes.append("New author: %s" % name)
            self.written.add(aid)
        else:
            raise Refused("the submission is not readable")
        self.author = aid
        entry = self.files[aid]
        before = json.dumps(entry, default=str, sort_keys=True)
        self.profile(aid, entry, req.get("profile"))
        if json.dumps(entry, default=str, sort_keys=True) != before:
            self.written.add(aid)
        cols = req.get("colorizations") or []
        if not isinstance(cols, list) or len(cols) > 60:
            raise Refused("the submission is not readable")
        for item in cols:
            self.colorization(aid, item)
        if not self.changes:
            raise Refused("there are no changes in the submission")
        # Write the files and check that everything still reads.
        for a in sorted(self.written):
            sd.write_author(self.root, a, self.files[a])
        try:
            sd.read_all(self.root)
        except (ValueError, yaml.YAMLError) as e:
            raise Refused("the result could not be read back: %s" % e)
        return {
            "auto": kind == "edit" and not self.review,
            "author": aid,
            "name": entry.get("name") or aid,
            "login": login,
            "kind": kind,
            "changes": self.changes,
            "review": self.review,
            "releases": self.releases,
        }


def md(s, login=""):
    """Text for the pull request comment, as plain text: no Markdown, HTML or @mentions (except of the
    author who sent it). Texts come from the submission."""
    def plain(part):
        part = re.sub(r"([\\`*_\[\]<>!#|~])", r"\\\1", part)
        return part.replace("@", "@\u200b")
    s = str(s)
    if not login:
        return plain(s)
    return ("@" + login).join(plain(p) for p in s.split("@" + login))


def summary_text(result, note=""):
    lines = []
    login = str(result.get("login") or "")
    if result.get("refused"):
        lines.append("**This submission could not be applied:** %s." % md(result["refused"], login))
        lines.append("")
        lines.append("Nothing was changed on the site. Fix it in the author portal and send it again.")
        return "\n".join(lines) + "\n"
    who = "%s (@%s)" % (md(result["name"]), login)
    if result["auto"]:
        lines.append("Changes by %s, a verified author: they go live as soon as the site has been built." % who)
    else:
        lines.append("Changes by %s, **waiting for a review**:" % who)
        for r in result["review"]:
            lines.append("- %s" % md(r, login))
        lines.append("")
        lines.append("Merging this pull request publishes them%s." % (
            " and makes @%s a verified author: their later changes go live without a review" % result["login"]
            if result["kind"] in ("claim", "new") else ""))
    lines.append("")
    lines.append("What changes:")
    for c in result["changes"]:
        lines.append("- %s" % md(c, login))
    if note:
        lines.append("")
        lines.append("Note from the author:")
        lines.append("> " + md(note).replace("\n", "\n> "))
    return "\n".join(lines) + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--result", default="portal-result.json")
    ap.add_argument("--summary", default="portal-summary.md")
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""),
                    help="owner/name of the site's repo: uploaded files must be its releases")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    with open(os.path.join(root, REQUEST), encoding="utf-8") as f:
        req = json.load(f)
    note = ""
    try:
        note = text(req.get("note"), "Note", 1000, lines=True)
        result = Apply(root, req, args.repo).run()
        status = 0
    except Refused as e:
        result = {"refused": str(e), "auto": False, "releases": [], "login": str(req.get("login") or "")}
        status = 2
    # Take the submission away, never the rest of portal/ (the worker and its docs live there).
    shutil.rmtree(os.path.join(root, "portal", "uploads"), ignore_errors=True)
    if os.path.exists(os.path.join(root, "portal", "request.json")):
        os.remove(os.path.join(root, "portal", "request.json"))
    with open(args.result, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    with open(args.summary, "w", encoding="utf-8") as f:
        f.write(summary_text(result, note))
    print(summary_text(result, note))
    return status


if __name__ == "__main__":
    sys.exit(main())
