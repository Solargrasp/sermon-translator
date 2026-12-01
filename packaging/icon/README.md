# App icon

`icon.svg` is the source. The other icon files are generated from it:

- `packaging/icon.ico` (Windows app and installer), `packaging/icon.icns` (Mac app)
- `sermon_translator/web/favicon-32.png`, `apple-touch-icon.png`, `logo.png` (app pages)
- `site/favicon-32.png`, `site/apple-touch-icon.png`, `site/logo.png` (download page)

To change the icon, edit `icon.svg`, render it to PNGs at 16–1024 px (each size
rendered separately keeps small sizes sharp), and rebuild the files above with Pillow.
