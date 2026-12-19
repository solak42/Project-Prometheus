# Project Prometheus — Imperial Frame Kit

Six original PNG assets with alpha transparency.

- window-frame.png — open-center decorative window border
- portrait-arch.png — open-center portrait arch; place over a portrait
- button-frame.png — blank button face; overlay a real HTML label
- inventory-socket.png — recessed slot; overlay an item icon
- chronicle-frame.png — dark journal panel with decorative border
- compass-rose.png — standalone compass ornament

## Integration notes
Keep text, controls, and content in React. Use the PNGs as decorative layers with
pointer-events: none and alt="" when decorative. Position portraits under the arch.
For resizable windows, keep corner details at their native proportions using
border-image or separate corner overlays, and render centered crests separately
if stretching the top edge looks distorted. The assets are raster artwork,
not pre-sliced nine-slice files; tune slice boundaries to your layout.

Bundle these files with the offline frontend and include them in the Windows
installer. Test on light and dark backgrounds, at 1280x800 and 1920x1080.
