# lukevehorn.com

Portfolio site for Luke Vehorn: paintings, woodblock prints and mezzotints.
Static HTML, CSS and JavaScript, hosted on Vercel. No framework and no build
step on Vercel: the pages in this repo are the site.

## Where things are

| Path | What it is |
|---|---|
| `index.html`, `work/`, `viewing-room/`, `process/`, `about.html`, `cv.html`, `commissions.html`, `contact.html`, `404.html` | The pages. Generated, so edit the data and rebuild rather than editing these by hand. |
| `data/works.json` | Every artwork (title, medium, size, subject, edition), the three media, and the Viewing Room hangs. |
| `data/process.json` | The mezzotint and woodblock process steps. |
| `data/bio.md` | The approved bio, used on the About page and in `llms.txt`. |
| `data/images.json` | Image sizes, written by `tools/images.py`. |
| `css/styles.css` | All styles. |
| `js/site.js` | Signature intro, menu, filters, lightbox, sharing, forms. |
| `js/viewing-room.js`, `js/process.js` | The Viewing Room wall and the process pages. |
| `assets/img/` | Web-ready images only. Originals stay on Luke's Mac. |
| `assets/fonts/` | Schibsted Grotesk and IBM Plex Mono (SIL Open Font License, see the `-OFL.txt` files). |
| `tools/` | `images.py` (make web images) and `build.py` (make pages). |
| `vercel.json` | Clean URLs, caching, and the pre-launch `noindex` header. |
| `llms.txt` | Plain-text summary of the site for AI search tools. |

## Changing the site

1. Edit `data/works.json` (or `process.json`, `bio.md`).
2. New or changed artwork images: `python3 tools/images.py --src "/path/to/originals"`.
3. Rebuild the pages: `python3 tools/build.py`.
4. Commit and push to `main`. Vercel deploys automatically.

Sizes in `works.json` are height × width in inches. Leave `h` and `w` as
`null` when a size is unknown. Works in a Viewing Room need a size.

## Before launch

The site is deliberately hidden from search engines until GO LIVE: every page
has `<meta name="robots" content="noindex">` and `vercel.json` sends
`X-Robots-Tag: noindex`. There is no `robots.txt` or `sitemap.xml` yet.
The GO LIVE checklist lives in the project status doc.
