# Owl’ffer for Swelist

Swelist · From the makers of OfferPlus. Swelist uses Owl’ffer, the OfferPlus mascot, as its project icon. Don't add a custom skill icon. ClawHub removed custom skill icon selection in [openclaw/clawhub#2745](https://github.com/openclaw/clawhub/pull/2745) and shows category icons instead. The owner's personal GitHub account avatar stays unchanged, because changing it would affect every repository they own.

The sources are copied unchanged from [chenyuan99/offerplus](https://github.com/chenyuan99/offerplus) at commit `64b9dc2` on `develop`:

| File | OfferPlus source | Use |
| --- | --- | --- |
| `owlffer-portrait.png` | `mobile/OffersPlus/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png` | The calm mint portrait. README header |
| `owlffer.svg` | `frontend/public/icons/owlffer.svg` | Rounded tile with larger features for 16 to 48 px |
| `owlffer-maskable.svg` | `frontend/public/icons/owlffer-maskable.svg` | Full-bleed variant for platforms that crop their own corners |

## Exports

`python assets/brand/render.py` rebuilds these files and copies the ones the docs site needs into `docs/`. It needs `rsvg-convert` and Pillow.

| File | Size | Built from | Use |
| --- | --- | --- | --- |
| `favicon-16.png`, `favicon-32.png`, `favicon-48.png`, `favicon.ico` | 16, 32, 48 | `owlffer.svg` | Browser tabs |
| `apple-touch-icon.png` | 180 | `owlffer-maskable.svg` | iOS home screen |
| `owlffer-512.png` | 512 | `owlffer-portrait.png` | General-purpose square icon |
| `owlffer-portrait.png` | 1024 | unchanged source | README header and square previews |
| `social-preview.png` | 1280 × 640 | `social-preview.svg` | GitHub social preview (manual upload, under 1 MB) and Open Graph image |

## Guidelines

- Use the calm portrait as is. Don't recolor, redraw, crop the face or put a badge or text inside the icon.
- Put the `swelist` wordmark next to the icon, not on it.
- Use the line “Swelist · From the makers of OfferPlus” only where there is room.
- Keep the square aspect ratio. The mint tile carries its own background, so it works on light and dark pages.
- Give each image alt text, such as “Owl’ffer, the OfferPlus owl on mint”. Use empty alt text only when the wordmark sits right beside the icon in the same link.

Palette: burgundy `#861F41`, cream `#FFF1CE`, mint `#A9D6C5`.
