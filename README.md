# ppucdmd.org

Source of [ppucdmd.org](https://ppucdmd.org), the website of PPUC/DMD: a full-colour replacement dot
matrix display for real and virtual pinball machines. It uses libraries maintained by
[PPUC](https://ppuc.org), the open-source Pinball Power-Up Controller project, which is not involved in
selling the displays.

## Structure

| URL | Page |
| --- | --- |
| `/` | Home: hero, specifications and the display line-up (`pages/index.md`, `theme/home.html`) |
| `/displays/` | The display line-up (`pages/displays/index.md`, `theme/displays.html`) |
| `/displays/<id>/` | One display: where to buy it and its colorizations (generated, `theme/display.html`) |
| `/serum/` | Serum (`pages/serum/index.md`, `theme/serum.html`) |
| `/serum/colorizations/` | All colorizations (`pages/serum/colorizations.md`, `theme/serum-list.html`) |
| `/serum/colorizations/<slug>/` | One colorization with its screenshots (generated, `theme/serum-colorization.html`) |
| `/serum/authors/`, `/serum/authors/<id>/` | Colorization authors and their profiles (generated, `theme/serum-author*.html`) |
| `/about/` | About (`pages/about.md`) |
| `/distributors/` | Distributors (`pages/distributors.md`, `theme/distributors.html`) |
| `/firmware/` | Docs: firmware & updates, with `rev3/` and `legacy/` guides (`pages/firmware/`, `theme/firmware.html`) |
| `/imprint/`, `/privacy/`, `/terms/` | Imprint, Privacy policy and Terms of use (`pages/*.md`, `theme/legal.html`) |

The site is commercial, so EU law requires the Imprint and Privacy pages. Their operator details live in
`mkdocs.yml` under `extra.legal`; the deploy fails while one of them is still `TODO`. Keep the site free of
third-party requests (fonts, embeds, analytics): fonts are served from `theme/assets/fonts/`, so the
Privacy page can say no data goes to third parties. Adding any external service means updating that page.

The site is built with [MkDocs](https://www.mkdocs.org/) and its own small theme in `theme/`. Pages are
Markdown files in `pages/`. The display variants, the distributors and the header navigation are data in
`mkdocs.yml` under `extra:`, so adding a distributor or a display size only needs a change there.
Distributor logos go into `theme/assets/img/distributors/`, dot matrix frames (`.raw`) into
`theme/assets/dmd/`.

The Serum colorizations and their authors are in `data/serum.yml`; `hooks/serum.py` reads it and generates
the author, colorization and display pages. A colorization's backglass picture is
`theme/assets/img/serum/backglass/<name>.webp` (sources in `data/backglass.yml`), its screenshots are
`theme/assets/img/serum/shots/<slug>/*.webp`, and `displays:` says which displays it is made for.

`source/` holds working files for the artwork (photos, cutouts) and is not part of the built site.

## Build / run locally

1. `python3 -m venv venv`
2. `source venv/bin/activate` or `.\venv\Scripts\activate`
3. `pip install -r requirements.txt`
4. `mkdocs serve` and open `http://localhost:8000`, or `mkdocs build` to build into `site/`

## Deployment

The `main` branch is built and deployed to GitHub Pages by `.github/workflows/deploy.yml`. In the repo's
Settings > Pages, the source is "GitHub Actions" and the custom domain is `ppucdmd.org`.
