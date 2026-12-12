# site/: the website

Live at **https://fencecraft.flyboybyte.com** (VPS, nginx, static files). The demo is a separate app at
https://demo.fencecraft.flyboybyte.com (`deploy/`).

| File | What it is |
|---|---|
| `index.html` | Home page for ranchers: problem, how it works, what a cow feels, the collar renders, honest status, FAQ, feedback. One file, its own CSS |
| `builders.html`, `style.css` | The page for people building or reviewing it |
| `manual.html` | Not in this folder: built from `docs/manual.md` by `tools/build_site.py` |
| `system.html` | Not in this folder: the interactive system map, built from `tools/system_map/` by `tools/build_site.py` (the public copy: no dose counts, no owner decisions). The owner's copy: `python3 tools/system_map/build.py --owner runs/system-map/index.html` |
| `img/` | Renders and screenshots (collar renders come from `hardware/collar/`; they are computer renders, never photos) |
| `fonts/` | Fraunces and Inter, self-hosted (SIL Open Font License) |

## Rules
- **No third-party requests:** no Google Fonts, analytics or trackers. A visitor's address goes to our server only.
- **Claims match the repo:** the status table on the home page follows `README.md` and `PLAN.md`. No weights, battery life,
  range, prices or cue limits until measured or decided (#127, #135).
- **The "Feedback" section** points at the demo's own form (Help, then "Tell us what you think"); it is stored by the engine.
- No customer or rancher details in this folder; the repo is public.

## Build and publish
```sh
pip install markdown                 # once
python3 tools/build_site.py _site    # build only; open _site/index.html
tools/deploy_site.sh                 # build and publish to the VPS (owner's word; it publishes)
```
`deploy_site.sh` unpacks and checks a private staged build before updating `/var/www/fencecraft.flyboybyte.com` over ssh.
The VPS needs `rsync`. Updates are delayed per file, with obsolete files deleted after copying. A transfer failure during
publication can still leave a mixed version. The nginx vhost and certificate are set up once
(`certbot --nginx`, renews itself). GitHub Pages is off; the old `ranch.flyboybyte.com` is retired.
