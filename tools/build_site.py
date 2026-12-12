"""Build the website into _site/: site/ as is, plus docs/manual.md rendered as manual.html, so the manual
has one source (the repo doc), and the public system map (tools/system_map/) as system.html. Needs `pip install markdown`. Run: python tools/build_site.py [out_dir]"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/flyboy-byte/fencecraft/blob/main/"
HEAD = (ROOT / "site" / "builders.html").read_text().split("<main>")[0]


def main(out: Path):
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "site", out)
    md = markdown.Markdown(extensions=["tables", "toc", "sane_lists"], extension_configs={"toc": {"toc_depth": "2-3"}})
    body = md.convert((ROOT / "docs" / "manual.md").read_text())
    # Repo-relative links (`firmware/...`, `../SPEC.md`) point at GitHub; in-page and absolute links stay.
    body = re.sub(r'href="(?!https?:|#|mailto:)(?:\.\./)?([^"]+)"', lambda m: f'href="{REPO}{m.group(1)}"', body)
    head = HEAD.replace("<title>Fencecraft for builders: open design, manual, source</title>",
                        "<title>Fencecraft manual: how it all works</title>")
    page = (f'{head}<main class="wrap doc"><aside class="toc"><details open><summary><b>On this page</b></summary>'
            f'{md.toc}</details></aside><article class="content">{body}'
            f'<p><a href="{REPO}docs/manual.md">Source: docs/manual.md</a></p></article></main></body></html>\n')
    (out / "manual.html").write_text(page)
    sys.path.insert(0, str(ROOT / "tools" / "system_map"))
    import build as system_map  # the public system map, from tools/system_map/template.html
    (out / "system.html").write_text(system_map.build(owner=False))
    print(f"built {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site")
