/*
 * The author profile form (/serum/authors/edit/). Live preview of the avatar, colour and banner, and the
 * profile as YAML for data/serum.yml, sent as a prefilled GitHub issue or copied by hand.
 * ?author=<id> starts from that author's current profile. Nothing is sent anywhere by this page itself.
 */
(function () {
  "use strict";

  var root = document.querySelector("[data-serum-edit]");
  var dataEl = document.getElementById("serum-edit-data");
  if (!root || !dataEl) return;
  var DATA = JSON.parse(dataEl.textContent);
  var form = root.querySelector("form");
  var el = function (sel) { return root.querySelector(sel); };
  var GRID = 12;

  root.hidden = false;
  form.addEventListener("submit", function (e) { e.preventDefault(); });

  // ---- Avatars (the same drawing as hooks/serum.py) ----
  function initials(name) {
    var words = name.match(/[A-Z0-9][a-z0-9]*|[a-z0-9]+/g) || [];
    var pick = words.length >= 2 ? words[0][0] + words[1][0] : name.replace(/[^A-Za-z0-9]/g, "").slice(0, 2);
    pick = pick.toUpperCase().split("").filter(function (c) { return DATA.font[c]; }).join("").slice(0, 2);
    return pick || "?";
  }

  function initialsBitmap(text) {
    var grid = [];
    for (var y = 0; y < GRID; y++) grid.push(new Array(GRID + 1).join(".").split(""));
    var width = text.length * 6 - 1;
    var x0 = Math.floor((GRID - width) / 2), y0 = Math.floor((GRID - 7) / 2);
    text.split("").forEach(function (ch, i) {
      DATA.font[ch].forEach(function (line, yy) {
        line.split("").forEach(function (bit, xx) {
          if (bit === "1") grid[y0 + yy][x0 + i * 6 + xx] = "#";
        });
      });
    });
    return grid.map(function (r) { return r.join(""); });
  }

  function svg(bitmap, label) {
    var off = "", on = "";
    bitmap.forEach(function (row, y) {
      for (var x = 0; x < GRID; x++) {
        var c = '<circle cx="' + (x + 0.5) + '" cy="' + (y + 0.5) + '" r="0.38"/>';
        if (row.charAt(x) === "#") on += c; else off += c;
      }
    });
    return '<svg class="dmd-avatar-svg" viewBox="0 0 12 12" role="img" aria-label="' + label +
      '" style="color: var(--accent)"><g class="off">' + off + '</g><g class="on">' + on + "</g></svg>";
  }

  function avatarSvg(preset, name) {
    return svg(preset === "initials" ? initialsBitmap(initials(name || "?")) : DATA.bitmaps[preset], preset);
  }

  // ---- Form helpers ----
  function val(name) {
    var f = form.elements[name];
    return f ? (f.value || "").trim() : "";
  }
  function radio(name, value) {
    var list = form.querySelectorAll('input[name="' + name + '"]');
    for (var i = 0; i < list.length; i++) {
      if (value === undefined) { if (list[i].checked) return list[i].value; }
      else list[i].checked = list[i].value === value;
    }
    return "";
  }
  function color() {
    var c = radio("color");
    return c === "custom" ? form.elements.custom_color.value : c;
  }
  function vpuPath(v) {
    var m = v.match(/profile\/([^/?#]+)/);
    return m ? m[1] : v.replace(/^\/+|\/+$/g, "");
  }
  function isUrl(v) { return /^https?:\/\/\S+\.\S+/.test(v); }

  function load(id) {
    var a = DATA.authors.filter(function (x) { return x.id === id; })[0];
    if (!a) return;
    form.elements.name.value = a.name;
    form.elements.aka.value = a.aka.join(", ");
    form.elements.bio.value = a.bio;
    form.elements.donate.value = a.donate;
    form.elements.website.value = a.website;
    form.elements.github.value = a.github;
    form.elements.vpu.value = a.vpu ? DATA.vpuProfile + a.vpu + "/" : "";
    radio("avatar", a.avatar);
    radio("background", a.background);
    var preset = form.querySelector('input[name="color"][value="' + a.color.toLowerCase() + '"]');
    if (preset) preset.checked = true;
    else { radio("color", "custom"); form.elements.custom_color.value = a.color; }
  }

  // ---- YAML for data/serum.yml ----
  function q(s) { return JSON.stringify(s); }   // a JSON string is a valid YAML string
  function slug(s) {
    return s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "new-author";
  }

  function yaml() {
    var id = val("id") || slug(val("name"));
    var aka = val("aka").split(",").map(function (s) { return s.trim(); }).filter(Boolean);
    var lines = ["  - id: " + id, "    name: " + q(val("name") || id)];
    if (aka.length) lines.push("    aka: [" + aka.map(q).join(", ") + "]");
    if (val("vpu")) lines.push("    vpu: " + vpuPath(val("vpu")));
    if (val("github")) lines.push("    github: " + val("github"));
    if (val("website")) lines.push("    website: " + q(val("website")));
    if (val("donate")) lines.push("    donate: " + q(val("donate")));
    if (val("bio")) lines.push("    bio: " + q(val("bio").replace(/\s+/g, " ")));
    lines.push("    avatar: " + radio("avatar"));
    lines.push("    color: " + q(color()));
    lines.push("    background: " + radio("background"));
    return lines.join("\n");
  }

  function issueUrl(text) {
    var name = val("name") || "new author";
    var body = "Please " + (val("id") ? "update" : "add") + " my Serum author profile on ppucdmd.org.\n\n" +
      "```yaml\n" + text + "\n```\n\n" +
      "<!-- Attach your own avatar or banner picture here if you want one. -->\n";
    return DATA.requestUrl + "?title=" + encodeURIComponent("Serum author profile: " + name) +
      "&body=" + encodeURIComponent(body);
  }

  // ---- Preview ----
  function update() {
    var name = val("name");
    var c = color();
    root.style.setProperty("--accent", c);

    // Initials preset follows the name.
    var ini = root.querySelector('.picker--avatar [data-preset="initials"]');
    if (ini) ini.innerHTML = avatarSvg("initials", name || "AB");

    el("[data-preview-avatar]").innerHTML = avatarSvg(radio("avatar"), name);
    el("[data-preview-banner]").className = "preview-banner serum-bg serum-bg--" + radio("background");
    el("[data-preview-name]").textContent = name || "Your name";
    var aka = val("aka");
    el("[data-preview-aka]").hidden = !aka;
    el("[data-preview-aka]").textContent = aka ? "also " + aka : "";
    var bio = val("bio");
    el("[data-preview-bio]").hidden = !bio;
    el("[data-preview-bio]").textContent = bio;
    var donate = val("donate");
    el("[data-preview-donate]").hidden = !donate;
    el("[data-preview-donate]").textContent = "Support " + (name || "me");

    // Links must be web addresses; mark bad ones.
    ["donate", "website"].forEach(function (k) {
      var v = val(k);
      form.elements[k].setCustomValidity(v && !isUrl(v) ? "Start the address with https://" : "");
    });

    var text = yaml();
    el("[data-yaml]").value = text;
    var send = el("[data-send]");
    var ok = !!name && form.checkValidity();
    send.href = issueUrl(text);
    send.classList.toggle("btn--disabled", !ok);
    send.setAttribute("aria-disabled", ok ? "false" : "true");
  }

  el("[data-send]").addEventListener("click", function (e) {
    if (this.getAttribute("aria-disabled") === "true") {
      e.preventDefault();
      form.reportValidity();
      if (!val("name")) form.elements.name.focus();
    }
  });

  el("[data-copy]").addEventListener("click", function () {
    var ta = el("[data-yaml]");
    var btn = this;
    var done = function () { btn.textContent = "Copied"; setTimeout(function () { btn.textContent = "Copy"; }, 1600); };
    if (navigator.clipboard) navigator.clipboard.writeText(ta.value).then(done, function () { ta.select(); });
    else { ta.select(); document.execCommand("copy"); done(); }
  });

  form.elements.id.addEventListener("change", function () {
    if (this.value) load(this.value);
    else form.reset();
    update();
  });
  form.elements.custom_color.addEventListener("input", function () { radio("color", "custom"); });
  form.addEventListener("input", update);
  form.addEventListener("change", update);

  var start = new URLSearchParams(location.search).get("author");
  if (start && DATA.authors.some(function (a) { return a.id === start; })) {
    form.elements.id.value = start;
    load(start);
  }
  update();
})();
