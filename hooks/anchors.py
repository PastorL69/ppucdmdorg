"""Anchors that templates add to a page, made known to MkDocs' link check.

MkDocs only knows the anchors in a page's Markdown, so a link such as
`distributors.md#retrocity` is reported as broken although theme/distributors.html gives
each distributor card that id. This adds those ids to the page's known anchors.
"""


def on_page_content(html, page, config, files):
    if page.file.src_uri == "distributors.md" and page.present_anchor_ids is not None:
        page.present_anchor_ids.update(d["id"] for d in config.extra["distributors"])
    return html
