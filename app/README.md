# Ranch app

`web/`: a phone-first PWA in plain JavaScript (no build step), served by the engine. Tabs: map (herd, one animal's
track, grazing heat map), fence (draw, edit, check, send, delivery), alerts, herd, more (history charts, collar
settings, export). Map library: MapLibre GL JS 5.24.0, bundled in `web/vendor/` with its licence.

Checked by screenshot against the simulator in desktop Chrome at phone and desktop sizes; not yet used on a real phone.
Map background: USGS aerial photos (default), OpenStreetMap, or plain.
Not built: the TWA wrapper, offline data. Features wanted: [../docs/features.md](../docs/design/features.md).
