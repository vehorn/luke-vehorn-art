#!/usr/bin/env python3
"""Build the static pages for lukevehorn.com.

Everything on the site comes from three data files:
  data/works.json    artworks, media, viewing rooms
  data/process.json  the mezzotint and woodblock process steps
  data/images.json   image sizes (written by tools/images.py)

    python3 tools/build.py            # pages for Vercel (clean URLs)
    python3 tools/build.py --preview DIR  # self-contained copy with relative
                                          # links, for a private preview

No dependencies beyond Python 3. The generated .html files are committed,
so Vercel serves them as-is with no build step.
"""
import argparse, html, json, os, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SITE = {
    "name": "Luke Vehorn",
    "domain": "https://lukevehorn.com",
    "tagline": "Painter and printmaker, Charleston, South Carolina",
    "description": "Luke Vehorn is a Charleston, South Carolina painter and woodblock printmaker working in portraiture and the figure: oil paintings, woodblock prints and mezzotints.",
    "instagram": "https://www.instagram.com/lukevehornart/",
    "instagram_handle": "@lukevehornart",
    "facebook": "https://www.facebook.com/lukevehorn",
    "pinterest": "https://www.pinterest.com/lukevehorn/",
    "heron": "https://heronandheir.com",
    # Web3Forms access key. Leave empty until the @lukevehorn.com key exists;
    # the forms then explain that they are not switched on yet.
    "web3forms_key": "7e7b9db4-318f-4992-9298-0874c20c9b80",
    # MailerLite embedded form ("Studio notes") for the newsletter signup. Its
    # reCAPTCHA must be off, because the site posts to it directly.
    "mailerlite_form": "https://assets.mailerlite.com/jsonp/2853653/forms/206222896982394590/subscribe",
    # True once double opt-in is on in MailerLite (the thank-you then says to confirm).
    "newsletter_double_optin": True,
    # The GO LIVE switch. While False the site carries noindex everywhere and has no
    # robots.txt or sitemap. Set it to True (and rebuild) only when Luke says "GO LIVE":
    # that removes noindex, writes robots.txt, sitemap.xml and the IndexNow key, and
    # sends the *.vercel.app address to lukevehorn.com.
    "live": True,
    # Site-ownership tags. Google: the tag from the old OtherPeoplesPixels site, kept so
    # that Search Console property (and its history) stays verified after the move.
    # Bing and Pinterest: paste the codes here when Luke claims the site.
    "verify": {
        "google-site-verification": ["VlGxDpL18Rxzy5LXmaom32_f6MLk1tpM22stZESYa1E"],
        "msvalidate.01": [],
        "p:domain_verify": ["f1136555b57758f9f8817ed82f849d2d"],   # Pinterest, claimed 2026-12-07
    },
    # Google Analytics 4 (property "lukevehorn.com" in the Luke Vehorn account, hello@heronandheir.com).
    # Loads only on the real domain, never on previews; advertising features off. Visiting
    # any page with ?notrack=1 stops counting that browser (?notrack=0 undoes it).
    "ga4": "G-KLJ8WLW8XJ",
    # IndexNow (Bing, Yandex, Seznam, Naver): lets the site announce new and changed pages.
    "indexnow_key": "1b70411c1cea17ff41a335ba635c23be",
}

# One identity for Luke across his sites, so search engines and AI tools join them up.
# heronandheir.com describes the same Luke Vehorn and points back here.
ID_PERSON = SITE["domain"] + "/#luke-vehorn"
ID_SITE = SITE["domain"] + "/#website"
ID_HERON = "https://heronandheir.com/#business"

D = json.loads((ROOT / "data/works.json").read_text())
P = json.loads((ROOT / "data/process.json").read_text())
IMG = json.loads((ROOT / "data/images.json").read_text())
MEDIA = D["media"]
WORKS = D["works"]
BY_SLUG = {w["slug"]: w for w in WORKS}
MEDIA_ORDER = ["painting", "woodblock", "intaglio"]
SIG_PATHS = re.findall(r'<path d="([^"]+)"', (ROOT / "assets/img/vehorn-signature.svg").read_text())

# Pen strokes that "write" the signature in the intro. Coordinates are in the
# signature's own 277.76 x 102.96 space, in the order the name is signed.
PEN = [
    "M2,38 C10,48 20,74 29,98", "M29,98 C31,70 38,34 59,4",
    "M84,36 C66,36 50,44 47,52 C46,60 66,56 88,54",
    "M86,56 C72,64 57,70 53,82 C50,94 62,96 74,94 C84,91 90,84 96,79",
    "M109,30 L108,92", "M110,60 C120,58 126,44 127,26", "M127,26 L127,93",
    "M131,55 C146,55 160,54 168,59 C182,66 184,92 166,98 C152,102 148,92 150,82 C151,72 156,64 166,62",
    "M191,47 L190,99", "M192,49 C206,45 220,50 216,61 C213,68 204,72 199,70",
    "M203,72 C215,78 226,82 233,84", "M199,88 C208,84 220,88 230,99",
    "M234,100 C232,82 231,62 240,54", "M240,54 C248,66 256,76 262,79",
    "M240,71 C247,80 256,90 268,100", "M262,79 C266,60 262,30 265,6",
    "M265,6 C270,40 274,70 270,100",
]
# Paint running from the bottom of a few letters, in the same stylised drip as the rules:
# straight runs of even width with a round end. (x, y where it leaves the letter, length, width)
DRIPS = [(28.6, 93, 38, 8.4), (127.2, 89, 54, 8.0), (166.2, 95, 27, 7.2), (270.6, 95, 43, 8.2)]

# ---------- paint drips (stylised: straight runs with round ends, like a paint can) ----------
# One look everywhere: a lip of paint on the line, with straight drips of even width
# that end in a full round. Section rules get three; the menu marker is a small copy.
RULE_DRIPS = {"w": 72, "h": 58, "band": 5.5, "width": 8.5, "fillet": 3.6,
              "drips": [(17, 54, 0.10, 1.6), (35, 33, 0.42, 1.25), (52, 19, 0.26, 0.95)]}  # (centre x, length, delay s, duration s)


def _f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def drip_band_path(g):
    """The lip of paint on the rule plus the start of each drip (flared, round-ended stubs)."""
    W, b, w, f = g["w"] - 2, g["band"], g["width"], g["fillet"]
    taper = 9
    d = f"M0,0 L{_f(W)},0 C{_f(W - 3)},0 {_f(W - taper + 3)},{_f(b)} {_f(W - taper)},{_f(b)}"
    for cx, *_ in sorted(g["drips"], reverse=True):
        r, l = cx + w / 2, cx - w / 2
        d += (f" L{_f(r + f)},{_f(b)} Q{_f(r)},{_f(b)} {_f(r)},{_f(b + f)}"
              f" A{_f(w / 2)},{_f(w / 2)} 0 0 1 {_f(l)},{_f(b + f)}"
              f" Q{_f(l)},{_f(b)} {_f(l - f)},{_f(b)}")
    d += f" L{_f(taper)},{_f(b)} C{_f(taper - 3)},{_f(b)} 3,0 0,0 Z"
    return d


def drips_svg(g=RULE_DRIPS, cls="drips"):
    """Inline drips for a section rule. Each run slides out of the lip when the heading arrives."""
    b, w, f = g["band"], g["width"], g["fillet"]
    stub = b + f + w / 2                    # how far the stub already reaches
    runs = ""
    for cx, ln, delay, dur in g["drips"]:
        hide = ln - stub
        runs += (f'<rect x="{_f(cx - w / 2)}" y="0" width="{_f(w)}" height="{_f(ln)}" rx="{_f(w / 2)}" '
                 f'style="--hide:{_f(-hide)}px;--d:{delay}s;--t:{dur}s"/>')
    return (f'<svg class="{cls}" viewBox="0 0 {g["w"]} {g["h"]}" width="{g["w"]}" height="{g["h"]}" '
            f'aria-hidden="true" focusable="false">{runs}<path d="{drip_band_path(g)}"/></svg>')


def drips_data_uri(g=RULE_DRIPS, fill="#2b2b2b"):
    """The same drips, fully run, as a CSS background (menu marker)."""
    w = g["width"]
    runs = "".join(f"<rect x='{_f(cx - w / 2)}' y='0' width='{_f(w)}' height='{_f(ln)}' rx='{_f(w / 2)}'/>"
                   for cx, ln, *_ in g["drips"])
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {g['w']} {g['h']}'>"
           f"<g fill='{fill}'>{runs}<path d='{drip_band_path(g)}'/></g></svg>")
    return "url(\"data:image/svg+xml," + svg.replace("<", "%3C").replace(">", "%3E").replace("#", "%23").replace('"', "'") + "\")"


esc = lambda s: html.escape(str(s), quote=True)


# ---------------------------------------------------------------- links
class Linker:
    def __init__(self, mode, page):
        self.mode, self.page = mode, page  # page: output path without .html, e.g. "work/painting/bill"

    def href(self, target, query=""):
        target = target.strip("/")
        if self.mode == "clean":
            return "/" + target + query
        dest = (target or "index") + ".html"
        here = os.path.dirname(self.page)
        return os.path.relpath(dest, here or ".") + query

    def asset(self, path):
        path = path.strip("/")
        if self.mode == "clean":
            return "/" + path
        return os.path.relpath(path, os.path.dirname(self.page) or ".")


def abs_url(target):
    return SITE["domain"] + "/" + target.strip("/")


# ---------------------------------------------------------------- helpers
def fmt_in(v):
    return ("%g" % v)


def size_text(w):
    if not w.get("h") or not w.get("w"):
        return None
    cm = lambda v: round(v * 2.54)
    return f"{fmt_in(w['h'])} × {fmt_in(w['w'])} in ({cm(w['h'])} × {cm(w['w'])} cm)"


def size_short(w):
    if not w.get("h") or not w.get("w"):
        return None
    return f"{fmt_in(w['h'])} × {fmt_in(w['w'])} in"


def work_path(w):
    return f"work/{w['medium']}/{w['slug']}"


SUBJECT_NOUN = {"portrait": "portrait", "figure": "figure study", "other": "print"}


def kind_text(w):
    """'oil on canvas portrait', 'mezzotint figure study', or just 'woodblock print' when the
    technique already names the thing (no 'woodblock print print')."""
    t = w["technique"].lower()
    noun = SUBJECT_NOUN[w["subject"]]
    return t if noun == "print" else f"{t} {noun}"


def alt_text(w):
    return f"{w['title']}, {kind_text(w)} by Luke Vehorn"


def picture(L, w, sizes, cls="", loading="lazy", fetchpriority=None):
    slug = w["slug"]
    m = IMG["work"][slug]
    src = lambda x: L.asset(f"assets/img/work/luke-vehorn-{slug}-{x}.webp")
    srcset = ", ".join(f"{src(x)} {x}w" for x in m["widths"])
    default = src(m["widths"][min(1, len(m["widths"]) - 1)])
    fp = f' fetchpriority="{fetchpriority}"' if fetchpriority else ""
    return (f'<img class="{cls}" src="{default}" srcset="{srcset}" sizes="{sizes}" '
            f'width="{m["w"]}" height="{m["h"]}" alt="{esc(alt_text(w))}" loading="{loading}" decoding="async"{fp}>')


def ratio(w):
    m = IMG["work"][w["slug"]]
    return m["w"] / m["h"]


def largest(L, w):
    m = IMG["work"][w["slug"]]
    return L.asset(f"assets/img/work/luke-vehorn-{w['slug']}-{m['widths'][-1]}.webp")


def proc_img(L, key, sizes, cls="", loading="lazy", alt=""):
    m = IMG["process"][key]
    srcset = ", ".join(f"{L.asset(f'assets/img/process/{key}-{x}.webp')} {x}w" for x in m["widths"])
    return (f'<img class="{cls}" src="{L.asset(f"assets/img/process/{key}-{m["widths"][0]}.webp")}" srcset="{srcset}" '
            f'sizes="{sizes}" width="{m["w"]}" height="{m["h"]}" alt="{esc(alt)}" loading="{loading}" decoding="async">')


def studio_img(L, sizes, cls="", loading="lazy"):
    m = IMG["studio"]["press"]
    srcset = ", ".join(f"{L.asset(f'assets/img/studio/luke-vehorn-studio-press-{x}.webp')} {x}w" for x in m["widths"])
    return (f'<img class="{cls}" src="{L.asset(f"assets/img/studio/luke-vehorn-studio-press-{m["widths"][0]}.webp")}" srcset="{srcset}" sizes="{sizes}" '
            f'width="{m["w"]}" height="{m["h"]}" alt="The etching press in Luke Vehorn\'s print studio, with VEHORN lettered in reverse in the foreground" loading="{loading}" decoding="async">')


ICONS = {
    "instagram": '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="4.2" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="17.4" cy="6.6" r="1.1" fill="currentColor"/></svg>',
    "facebook": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M13.6 21v-7.7h2.6l.4-3h-3V8.4c0-.9.3-1.5 1.5-1.5h1.6V4.2c-.3 0-1.2-.1-2.3-.1-2.3 0-3.9 1.4-3.9 4v2.2H7.9v3h2.6V21h3.1z"/></svg>',
    "pinterest": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12.2 2.5c-5.3 0-8 3.8-8 7 0 1.9.7 3.6 2.3 4.3.3.1.5 0 .6-.3l.2-.9c.1-.3 0-.4-.2-.7-.5-.6-.8-1.3-.8-2.4 0-3.1 2.3-5.8 6-5.8 3.3 0 5.1 2 5.1 4.7 0 3.5-1.6 6.5-3.9 6.5-1.3 0-2.2-1-1.9-2.3.4-1.5 1.1-3.2 1.1-4.3 0-1-.5-1.8-1.6-1.8-1.3 0-2.3 1.3-2.3 3.1 0 1.1.4 1.9.4 1.9l-1.5 6.5c-.4 1.9-.1 4.3 0 4.5 0 .1.2.2.3 0 .1-.1 1.5-1.9 2-3.6l.8-3c.4.7 1.5 1.4 2.7 1.4 3.6 0 6-3.3 6-7.6 0-3.3-2.8-6.3-7.1-6.3z"/></svg>',
    "link": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1.2 1.2M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1.2-1.2"/></svg>',
    "share": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" d="M12 3v12M7.5 7.5 12 3l4.5 4.5M5 12v7.5h14V12"/></svg>',
    "cube": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" d="M12 3 4 7.5v9L12 21l8-4.5v-9L12 3Zm0 0v0M4 7.5 12 12l8-4.5M12 12v9"/></svg>',
    "arrow": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" d="M4 12h15m-5-5 5 5-5 5"/></svg>',
    "close": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" d="M6 6l12 12M18 6 6 18"/></svg>',
}


def socials():
    out = [("instagram", "Instagram", SITE["instagram"])]
    if SITE["facebook"]:
        out.append(("facebook", "Facebook", SITE["facebook"]))
    if SITE["pinterest"]:
        out.append(("pinterest", "Pinterest", SITE["pinterest"]))
    return out


def social_links(cls="social"):
    items = "".join(f'<li><a href="{u}" rel="me noopener" target="_blank" aria-label="{n} (opens in a new tab)">{ICONS[k]}</a></li>' for k, n, u in socials())
    return f'<ul class="{cls}">{items}</ul>'


def signature_svg(cls="sig", title=True):
    paths = "".join(f'<path d="{d}"/>' for d in SIG_PATHS)
    t = '<title>Luke Vehorn</title>' if title else ""
    return f'<svg class="{cls}" viewBox="0 0 277.76 102.96" role="img" aria-label="Luke Vehorn" fill="currentColor">{t}{paths}</svg>'


def intro_overlay():
    mask = "".join(f'<path class="pen" d="{d}"/>' for d in PEN)
    paths = "".join(f'<path d="{d}"/>' for d in SIG_PATHS)
    drips, clips = "", ""
    for i, (x, y, ln, w) in enumerate(DRIPS):
        f = 0.8                                        # a slight flare where the paint leaves the letter
        top = y - 5                                    # start inside the letter so the join is seamless
        stub = (f"M{_f(x - w / 2 - f)},{_f(y)} Q{_f(x - w / 2)},{_f(y)} {_f(x - w / 2)},{_f(y + f)} "
                f"A{_f(w / 2)},{_f(w / 2)} 0 0 0 {_f(x + w / 2)},{_f(y + f)} Q{_f(x + w / 2)},{_f(y)} {_f(x + w / 2 + f)},{_f(y)} "
                f"L{_f(x + w / 2)},{_f(top)} L{_f(x - w / 2)},{_f(top)} Z")
        clips += f'<clipPath id="dc{i}"><rect x="{_f(x - w)}" y="{_f(y)}" width="{_f(2 * w)}" height="{_f(ln + w)}"/></clipPath>'
        drips += (f'<g class="drip" data-len="{_f(ln - f - w / 2)}"><path class="drip__stub" d="{stub}"/>'
                  f'<g clip-path="url(#dc{i})"><rect class="drip__run" x="{_f(x - w / 2)}" y="{_f(top)}" '
                  f'width="{_f(w)}" height="{_f(y + ln - top)}" rx="{_f(w / 2)}"/></g></g>')
    return f'''<div class="intro" aria-hidden="true">
  <svg class="intro__sig" viewBox="-4 -4 286 160">
    <defs><mask id="pen" maskUnits="userSpaceOnUse" x="-4" y="-4" width="286" height="160">{mask}</mask>{clips}</defs>
    <g class="intro__ink" mask="url(#pen)">{paths}</g>
    <g class="intro__drips">{drips}</g>
  </svg>
  <p class="intro__skip">Click to skip</p>
</div>'''


NAV = [("work", "Work"), ("viewing-room", "Viewing Room"), ("process", "Process"), ("about", "About"), ("contact", "Contact")]


STUDIO_JPG = "assets/img/studio/luke-vehorn-studio-press.jpg"
STUDIO_ALT = "The etching press in Luke Vehorn's print studio, with VEHORN lettered in reverse in the foreground"


def analytics_head():
    """GA4, loaded only on lukevehorn.com and only for browsers that haven't opted out."""
    if not SITE.get("ga4"):
        return ""
    host = SITE["domain"].split("//")[1]
    return ('<script>(function(){var id="' + SITE["ga4"] + '",k="lv-notrack",off=false;'
            'window.dataLayer=window.dataLayer||[];window.gtag=function(){dataLayer.push(arguments)};'
            'try{var q=location.search;if(/[?&]notrack=1(&|$)/.test(q))localStorage.setItem(k,"1");'
            'else if(/[?&]notrack=0(&|$)/.test(q))localStorage.removeItem(k);off=localStorage.getItem(k)==="1"}catch(e){}'
            'if(off||location.hostname!=="' + host + '")return;'
            'var s=document.createElement("script");s.async=true;s.src="https://www.googletagmanager.com/gtag/js?id="+id;document.head.appendChild(s);'
            'gtag("js",new Date());gtag("config",id,{allow_google_signals:false,allow_ad_personalization_signals:false})})();</script>')


def layout(L, *, title, description, body, section="", canonical, page_title=None, og_image=None, og_alt=None, og_type="website",
           page_type="WebPage", main=None, about_luke=False, trail=None, ld=(), scripts=(), modules=(), body_class="", hide_intro=False):
    full_title = page_title or (f"{title} — {SITE['name']}" if title != SITE["name"] else f"{SITE['name']} — {SITE['tagline']}")
    og_image = og_image or STUDIO_JPG
    og_alt = og_alt or STUDIO_ALT
    ow, oh = jpeg_size(ROOT / og_image)
    nav = "".join(
        f'<li><a href="{L.href(t)}"{" aria-current=\"page\"" if section == t else ""}>{n}</a></li>' for t, n in NAV)
    robots = ('<meta name="robots" content="index, follow, max-image-preview:large">' if SITE["live"]
              else '<meta name="robots" content="noindex, nofollow">')
    verify = "".join(f'<meta name="{k}" content="{esc(v)}">\n' for k, vs in SITE["verify"].items() for v in vs)
    rel_me = "".join(f'<link rel="me" href="{u}">\n' for _, _, u in socials())
    graph = page_graph(canonical=canonical, name=full_title, description=description, page_type=page_type, main=main,
                       about_luke=about_luke, trail=trail, image=og_image, image_alt=og_alt, extra=ld)
    ld = f'<script type="application/ld+json">{ld_json(graph)}</script>'
    extra = "".join(f'<script src="{L.asset(s)}" defer></script>' for s in scripts)
    extra += "".join(f'<script type="module" src="{L.asset(s)}"></script>' for s in modules)
    intro = "" if hide_intro else intro_overlay()
    intro_boot = "<script>document.documentElement.classList.add('js');try{if(sessionStorage.getItem('lv-drip'))document.documentElement.classList.add('drip-in')}catch(e){}</script>" + ("" if hide_intro else """<script>try{if(!sessionStorage.getItem('lv-intro')&&!matchMedia('(prefers-reduced-motion: reduce)').matches){document.documentElement.classList.add('has-intro')}}catch(e){}</script>""")
    year = "2026"
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="author" content="Luke Vehorn">
{robots}
<link rel="canonical" href="{canonical}">
{verify}{rel_me}<meta property="og:site_name" content="{SITE['name']}">
<meta property="og:locale" content="en_US">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{abs_url(og_image)}">
<meta property="og:image:width" content="{ow}">
<meta property="og:image:height" content="{oh}">
<meta property="og:image:alt" content="{esc(og_alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image:alt" content="{esc(og_alt)}">
<meta name="theme-color" content="#ffffff">
<link rel="icon" href="{L.asset('assets/img/favicon.svg')}" type="image/svg+xml">
<link rel="icon" href="{L.asset('assets/img/favicon-32.png')}" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{L.asset('assets/img/apple-touch-icon.png')}">
<link rel="preload" href="{L.asset('assets/fonts/schibsted-grotesk-latin-wght-normal.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{L.asset('assets/fonts/ibm-plex-mono-latin-400-normal.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{L.asset('css/styles.css')}">
{intro_boot}{analytics_head()}
{ld}
<script src="{L.asset('js/site.js')}" defer></script>{extra}
</head>
<body class="{body_class}">
{intro}
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <a class="brand" href="{L.href('')}">{signature_svg()}</a>
  <button class="menu-toggle" type="button" aria-expanded="false" aria-controls="site-nav"><span class="menu-toggle__bar"></span><span class="visually-hidden">Menu</span></button>
  <nav id="site-nav" class="site-nav" aria-label="Main">
    <ul>{nav}</ul>
    {social_links("social social--nav")}
  </nav>
</header>
<main id="main">
{body}
</main>
<footer class="site-footer">
  <div class="site-footer__grid">
    <section class="notes" aria-labelledby="notes-title">
      <h2 id="notes-title" class="label">Studio notes</h2>
      <p>New work, shows and print releases, a few times a year. People on the list see new pieces first.</p>
      {signup_form()}
    </section>
    <section aria-labelledby="follow-title">
      <h2 id="follow-title" class="label">Follow the studio</h2>
      <p>Works in progress and the full archive live on Instagram.</p>
      <a class="text-link" href="{SITE['instagram']}" rel="me noopener" target="_blank">{SITE['instagram_handle']}</a>
      {social_links()}
    </section>
    <section aria-labelledby="more-title">
      <h2 id="more-title" class="label">Also</h2>
      <ul class="footer-links">
        <li><a href="{L.href('commissions')}">Commissions</a></li>
        <li><a href="{L.href('cv')}">CV</a></li>
        <li><a href="{SITE['heron']}" rel="noopener" target="_blank">Heron &amp; Heir</a></li>
      </ul>
    </section>
  </div>
  <div class="site-footer__base">
    <a class="brand brand--footer" href="{L.href('')}">{signature_svg(title=False)}</a>
    <p>© {year} Luke Vehorn. Charleston, South Carolina. All artwork images are the property of the artist.<br>Visits are counted with Google Analytics, with its advertising features off. <a href="{L.href('privacy')}">Privacy</a></p>
  </div>
</footer>
<dialog class="lightbox" aria-label="Artwork viewer">
  <button class="lightbox__close" type="button" aria-label="Close">{ICONS['close']}</button>
  <figure><img alt=""><figcaption></figcaption></figure>
</dialog>
</body>
</html>
'''


def signup_form():
    # Studio notes signup: goes to MailerLite; falls back to a Web3Forms email if no form is set
    ml = SITE.get("mailerlite_form")
    confirm = ' data-confirm="1"' if SITE.get("newsletter_double_optin") else ""
    if ml:
        action, extra, email_name = ml, ' data-provider="mailerlite"', "fields[email]"
        hidden = ('  <input type="hidden" name="ml-submit" value="1">\n'
                  '  <input type="hidden" name="anticsrf" value="true">')
    else:
        key = SITE["web3forms_key"]
        action, extra, email_name = "https://api.web3forms.com/submit", ("" if key else ' data-off="true"'), "email"
        hidden = (f'  <input type="hidden" name="access_key" value="{esc(key)}">\n'
                  '  <input type="hidden" name="subject" value="Studio notes signup — lukevehorn.com">\n'
                  '  <input type="hidden" name="from_name" value="lukevehorn.com">')
    return f'''<form class="signup" action="{action}" method="POST"{extra}{confirm}>
{hidden}
  <input type="checkbox" name="botcheck" class="visually-hidden" tabindex="-1" autocomplete="off" aria-hidden="true">
  <label class="visually-hidden" for="signup-email">Email address</label>
  <div class="signup__row">
    <input id="signup-email" type="email" name="{email_name}" placeholder="Email address" autocomplete="email" required>
    <button type="submit" class="btn btn--small">Join</button>
  </div>
  <p class="form-status" role="status"></p>
</form>'''


# ---------------------------------------------------------------- structured data (schema.org JSON-LD)
# Every page carries one @graph: the website, Luke himself, Heron & Heir, the page, its
# breadcrumb trail and whatever the page is about (an artwork, a collection, a process).
# Everything here is also visible on the site; nothing is claimed only to machines.

def jpeg_size(path):
    """Width and height of a JPEG, read from its header (no image library needed)."""
    data = Path(path).read_bytes()
    i = 2
    while i < len(data):
        while data[i] == 0xFF:
            i += 1
        kind, seg = data[i], int.from_bytes(data[i + 1:i + 3], "big")
        if kind in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(data[i + 6:i + 8], "big"), int.from_bytes(data[i + 4:i + 6], "big")
        i += 1 + seg
    raise ValueError(f"no JPEG size in {path}")


def ld_json(d):
    # "</" would end the <script> early; JSON allows the escaped form.
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def ref(i):
    return {"@id": i}


def image_node(path, alt, caption=None, about=None):
    w, h = jpeg_size(ROOT / path)
    url = abs_url(path)
    d = {"@type": "ImageObject", "@id": url, "url": url, "contentUrl": url, "width": w, "height": h,
         "description": alt, "creator": ref(ID_PERSON), "creditText": "Luke Vehorn",
         "copyrightHolder": ref(ID_PERSON), "copyrightNotice": "© Luke Vehorn"}
    if caption:
        d["caption"] = caption
    if about:
        d["about"] = about
    return d


def person_node():
    return {
        "@type": "Person", "@id": ID_PERSON, "name": "Luke Vehorn", "url": SITE["domain"] + "/",
        "jobTitle": "Painter and printmaker",
        "description": bio_short(),
        "knowsAbout": ["Portrait painting", "Figure painting", "Oil painting", "Woodblock printmaking",
                       "Reduction woodcut", "Mezzotint", "Intaglio printmaking", "Relief printmaking"],
        "workLocation": {"@type": "Place", "address": {"@type": "PostalAddress", "addressLocality": "Charleston",
                                                         "addressRegion": "SC", "addressCountry": "US"}},
        "homeLocation": {"@type": "Place", "name": "Charleston, South Carolina"},
        "alumniOf": [
            {"@type": "CollegeOrUniversity", "name": "College of Charleston",
             "sameAs": "https://en.wikipedia.org/wiki/College_of_Charleston"},
            {"@type": "EducationalOrganization", "name": "Queen's College",
             "address": {"@type": "PostalAddress", "addressCountry": "ZA"}},
        ],
        "hasCredential": {"@type": "EducationalOccupationalCredential", "credentialCategory": "degree",
                          "name": "BA, Studio Art", "recognizedBy": {"@type": "CollegeOrUniversity", "name": "College of Charleston"}},
        "award": "President's Choice Award, Halsey Institute of Contemporary Art",
        "affiliation": {"@type": "ArtGallery", "name": "Redux Contemporary Art Center", "url": "https://reduxstudios.org/",
                        "address": {"@type": "PostalAddress", "addressLocality": "Charleston", "addressRegion": "SC", "addressCountry": "US"}},
        "worksFor": ref(ID_HERON),
        "sameAs": [u for _, _, u in socials()],
    }


def heron_node():
    # Matches the description heronandheir.com gives of itself (same @id), so both sites
    # name one business with Luke as its founder.
    return {
        "@type": "ProfessionalService", "@id": ID_HERON, "name": "Heron & Heir", "alternateName": "Heron and Heir",
        "url": SITE["heron"] + "/",
        "description": "Commissioned still-life portraits in oil of the objects that stand for the men in his clients' lives, painted by Luke Vehorn.",
        "founder": ref(ID_PERSON),
        "address": {"@type": "PostalAddress", "addressLocality": "Charleston", "addressRegion": "SC", "addressCountry": "US"},
    }


def website_node():
    return {
        "@type": "WebSite", "@id": ID_SITE, "url": SITE["domain"] + "/", "name": SITE["name"],
        "alternateName": ["lukevehorn.com", "Luke Vehorn Art"], "description": SITE["description"],
        "inLanguage": "en-US", "publisher": ref(ID_PERSON), "author": ref(ID_PERSON), "copyrightHolder": ref(ID_PERSON),
    }


def page_graph(*, canonical, name, description, page_type, main, about_luke, trail, image, image_alt, extra):
    page_id = canonical + "#webpage"
    page = {"@type": page_type, "@id": page_id, "url": canonical, "name": name, "description": description,
            "isPartOf": ref(ID_SITE), "inLanguage": "en-US", "primaryImageOfPage": ref(abs_url(image))}
    if about_luke:
        page["about"] = ref(ID_PERSON)
    if main:
        page["mainEntity"] = main
    nodes = [website_node(), person_node(), heron_node(), page]
    if trail:
        items = [("", "Home")] + [(t if t is not None else canonical, n) for t, n in trail]
        page["breadcrumb"] = ref(canonical + "#breadcrumb")
        nodes.append({"@type": "BreadcrumbList", "@id": canonical + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": t if t.startswith("http") else abs_url(t)}
            for i, (t, n) in enumerate(items, 1)]})
    # the page's main image, unless an extra node already describes it
    if not any(isinstance(x, dict) and x.get("@id") == abs_url(image) for x in extra):
        nodes.append(image_node(image, image_alt))
    nodes.extend(extra)
    return {"@context": "https://schema.org", "@graph": nodes}


ARTFORM = {"painting": "Painting", "woodblock": "Print", "intaglio": "Print"}


def artwork_id(w):
    return abs_url(work_path(w)) + "#artwork"


def work_node(w):
    m = IMG["work"][w["slug"]]
    t = w["technique"]
    d = {
        "@type": "VisualArtwork", "@id": artwork_id(w), "name": w["title"], "url": abs_url(work_path(w)),
        "description": f"{t} by Luke Vehorn" + (f", {size_short(w)}" if w.get("h") else "") + ".",
        "image": ref(abs_url(f"assets/img/work/{m['jpg']}")),
        "creator": ref(ID_PERSON), "copyrightHolder": ref(ID_PERSON), "copyrightNotice": "© Luke Vehorn",
        "artform": ARTFORM[w["medium"]],
        "genre": {"portrait": "Portrait", "figure": "Figure"}.get(w["subject"], "Printmaking"),
        "isPartOf": ref(abs_url("work/" + w["medium"]) + "#webpage"),
        "mainEntityOfPage": ref(abs_url(work_path(w)) + "#webpage"),
    }
    if t.startswith("Oil"):
        medium, _, surface = t.partition(" on ")
        d["artMedium"] = medium.replace("Oil", "Oil paint", 1)
        d["artworkSurface"] = surface.capitalize()
    else:
        d["artMedium"] = t
        d["artworkSurface"] = "Paper"
    if w.get("h"):
        q = lambda v: {"@type": "QuantitativeValue", "value": v, "unitCode": "INH", "unitText": "in"}
        d["height"], d["width"] = q(w["h"]), q(w["w"])
    if w.get("edition"):
        e = w["edition"]
        d["artEdition"] = e["size"]
        d["offers"] = {"@type": "Offer", "url": abs_url(work_path(w)), "price": e["price"], "priceCurrency": "USD",
                       "availability": "https://schema.org/InStock" if e["available"] else "https://schema.org/SoldOut",
                       "seller": ref(ID_PERSON)}
    return d


def work_image_node(w):
    m = IMG["work"][w["slug"]]
    return image_node(f"assets/img/work/{m['jpg']}", alt_text(w), caption=f"{w['title']}. {w['technique']}" +
                      (f", {size_short(w)}." if w.get("h") else "."), about=ref(artwork_id(w)))


def item_list(url, name, works):
    return {"@type": "ItemList", "@id": url + "#works", "name": name, "numberOfItems": len(works),
            "itemListElement": [{"@type": "ListItem", "position": i, "url": abs_url(work_path(w)), "name": w["title"]}
                                for i, w in enumerate(works, 1)]}


def crumbs(L, items):
    lis = "".join(f'<li><a href="{L.href(t)}">{esc(n)}</a></li>' if t is not None else f'<li aria-current="page">{esc(n)}</li>' for t, n in items)
    return f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{lis}</ol></nav>'


def section_head(L, label, title, link=None, link_text=None, hid=None, tag="h2"):
    a = f'<a class="text-link" href="{L.href(link)}">{link_text}</a>' if link else ""
    idattr = f' id="{hid}"' if hid else ""
    return f'''<header class="chapter">{drips_svg()}
  <div class="chapter__text"><p class="label">{label}</p><{tag} class="display"{idattr}>{title}</{tag}></div>
  {a}
</header>'''


def thumb(L, w, cls="", loading="lazy"):
    m = IMG["work"][w["slug"]]
    return (f'<img class="{cls}" src="{L.asset(f"assets/img/work/luke-vehorn-{w["slug"]}-{m["widths"][0]}.webp")}" '
            f'width="{m["w"]}" height="{m["h"]}" alt="{esc(alt_text(w))}" loading="{loading}" decoding="async">')


def framed_in(w):
    """Size on the wall in inches: prints are matted and framed, paintings hang bare."""
    if w["medium"] == "painting":
        return w["h"], w["w"]
    mat = 3.5 if w["h"] < 20 else 2.5
    return w["h"] + 2 * (mat + .75), w["w"] + 2 * (mat + .75)


def scale_svg(w):
    """The work hung at gallery height beside a 5'9" figure, both to scale."""
    if not w.get("h"):
        return ""
    fh, fw = framed_in(w)
    eye, person = 57, 69
    top = max(person, eye + fh / 2) + 6
    s = 150 / top
    base = 156
    px = 18
    head = person * s * 0.125
    wx = 54
    vbw = max(140, wx + fw * s + 14)
    work_y = base - (eye + fh / 2) * s
    frame = ""
    if w["medium"] != "painting":
        frame = f'<rect x="{wx}" y="{work_y:.1f}" width="{fw * s:.1f}" height="{fh * s:.1f}" fill="#fff" stroke="#4a4a4a" stroke-width="1"/>'
        inset = (fh - w["h"]) / 2 * s
        art = f'<rect x="{wx + inset:.1f}" y="{work_y + inset:.1f}" width="{w["w"] * s:.1f}" height="{w["h"] * s:.1f}" fill="#2b2b2b"/>'
    else:
        art = f'<rect x="{wx}" y="{work_y:.1f}" width="{fw * s:.1f}" height="{fh * s:.1f}" fill="#2b2b2b"/>'
    return f'''<figure class="scale">
  <svg viewBox="0 0 {vbw:.0f} 162" role="img" aria-label="{esc(w['title'])} shown to scale beside a five foot nine inch figure">
    <line x1="0" x2="{vbw:.0f}" y1="{base}" y2="{base}" stroke="#cfcfca" stroke-width="1"/>
    <circle cx="{px}" cy="{base - person * s + head / 2:.1f}" r="{head / 2:.1f}" fill="#c2c2bd"/>
    <rect x="{px - person * s * .11:.1f}" y="{base - person * s + head * 1.1:.1f}" width="{person * s * .22:.1f}" height="{person * s - head * 1.1:.1f}" rx="{person * s * .07:.1f}" fill="#c2c2bd"/>
    {frame}{art}
  </svg>
  <figcaption>To scale, hung at eye level beside a 5′9″ figure</figcaption>
</figure>'''


def work_card(L, w, sizes="(min-width: 1100px) 30vw, (min-width: 700px) 45vw, 90vw"):
    r = ratio(w)
    size = size_short(w)
    return f'''<li class="tile" data-subject="{w['subject']}" data-medium="{w['medium']}" style="--r:{r:.4f}">
  <a href="{L.href(work_path(w))}">
    <span class="tile__img">{picture(L, w, sizes)}</span>
    <span class="tile__cap"><span class="tile__title">{esc(w['title'])}</span><span class="tile__meta">{esc(w['technique'])}{f' <span class="mono">{size}</span>' if size else ''}</span></span>
  </a>
</li>'''


def index_rows(L, ws, show_medium=True):
    rows = ""
    for w in ws:
        size = size_short(w) or "—"
        m = IMG["work"][w["slug"]]
        prev = L.asset(f"assets/img/work/luke-vehorn-{w['slug']}-{m['widths'][min(1, len(m['widths']) - 1)]}.webp")
        rows += f'''<tr data-subject="{w['subject']}" data-medium="{w['medium']}" data-preview="{prev}" data-ratio="{ratio(w):.4f}">
  <td class="index__thumb">{thumb(L, w)}</td>
  <td class="index__title"><a href="{L.href(work_path(w))}">{esc(w['title'])}</a></td>
  <td>{esc(w['technique'])}</td>
  <td class="mono">{size}</td>
  {f'<td class="index__medium">{MEDIA[w["medium"]]["name"]}</td>' if show_medium else ''}
</tr>'''
    return rows


def work_browser(L, ws, current=None):
    """Tabs (links), subject filter and Grid/Index toggle over one set of works."""
    tabs = f'<a href="{L.href("work")}"{" aria-current=\"page\"" if current is None else ""}>All <span class="mono">{len(WORKS)}</span></a>'
    tabs += "".join(
        f'<a href="{L.href("work/" + m)}"{" aria-current=\"page\"" if m == current else ""}>{MEDIA[m]["name"]} <span class="mono">{sum(1 for x in WORKS if x["medium"] == m)}</span></a>'
        for m in MEDIA_ORDER)
    counts = {k: sum(1 for w in ws if w["subject"] == k) for k in ("portrait", "figure")}
    chip = lambda k, n, c, on=False: f'<button type="button" data-filter="{k}" aria-pressed="{"true" if on else "false"}">{n} <span class="mono">{c}</span></button>'
    tiles = "".join(work_card(L, w) for w in ws)
    return f'''<div class="browser" data-browser>
  <div class="browser__bar">
    <nav class="medium-tabs" aria-label="Media">{tabs}</nav>
    <div class="browser__tools">
      <div class="filters" role="group" aria-label="Filter by subject">{chip("all", "All", len(ws), True)}{chip("portrait", "Portraits", counts["portrait"])}{chip("figure", "Figures", counts["figure"])}</div>
      <div class="views" role="group" aria-label="View">
        <button type="button" data-view="grid" aria-pressed="true">Grid</button><button type="button" data-view="index" aria-pressed="false">Index</button>
      </div>
    </div>
  </div>
  <ul class="tiles" data-panel="grid">{tiles}</ul>
  <div class="index" data-panel="index" hidden>
    <table class="index__table">
      <thead><tr><th class="index__thumb"><span class="visually-hidden">Image</span></th><th>Title</th><th>Medium</th><th>Size</th>{'<th class="index__medium">Section</th>' if current is None else ''}</tr></thead>
      <tbody>{index_rows(L, ws, current is None)}</tbody>
    </table>
    <figure class="index__preview" aria-hidden="true"><img alt=""></figure>
  </div>
  <p class="tiles-empty" hidden>Nothing here yet.</p>
</div>'''


def next_medium_band(L, k):
    nk = MEDIA_ORDER[(MEDIA_ORDER.index(k) + 1) % len(MEDIA_ORDER)]
    ws = [w for w in WORKS if w["medium"] == nk][:5]
    strip = "".join(f'<li style="--r:{ratio(w):.4f}">{thumb(L, w)}</li>' for w in ws)
    return f'''<a class="continue" href="{L.href('work/' + nk)}">{drips_svg()}
  <span class="label">Next</span>
  <span class="continue__title">{MEDIA[nk]['plural']} {ICONS['arrow']}</span>
  <ul class="strip" aria-hidden="true">{strip}</ul>
</a>'''


def page_home(L):
    hero = BY_SLUG["i-know-what-i-know"]
    murray = BY_SLUG["mr-murray"]
    room = D["viewingRooms"][0]
    ed = murray["edition"]
    b3, l3, r3 = room_for(room)
    rows = ""
    for k in MEDIA_ORDER:
        ws = [w for w in WORKS if w["medium"] == k]
        strip = "".join(f'<li style="--r:{ratio(w):.4f}"><a href="{L.href(work_path(w))}" aria-label="{esc(w["title"])}">{thumb(L, w)}</a></li>' for w in ws[:6])
        rows += f'''<li class="medium-row">
  <div class="medium-row__text">
    <h3 class="medium-row__name"><a href="{L.href('work/' + k)}">{MEDIA[k]['plural']}</a></h3>
    <p>{esc(MEDIA[k]['blurb'])}</p>
    <a class="text-link" href="{L.href('work/' + k)}">All {len(ws)} {MEDIA[k]['plural'].lower()}</a>
  </div>
  <ul class="strip">{strip}</ul>
</li>'''
    body = f'''
<section class="hero">
  <div class="hero__text">
    <p class="label">Painting · Woodblock · Intaglio</p>
    <h1 class="hero__title">Portraits and the figure, in oil, wood and copper.</h1>
    <p class="hero__lede">Luke Vehorn is a painter and woodblock printmaker based in Charleston, South Carolina.</p>
    <p class="hero__links"><a class="btn" href="{L.href('work')}">View the work</a> <a class="text-link" href="{L.href('viewing-room/' + room['slug'])}">Enter the Viewing Room</a></p>
  </div>
  <figure class="hero__art">
    <a href="{L.href(work_path(hero))}">{picture(L, hero, "(min-width: 900px) 52vw, 92vw", loading="eager", fetchpriority="high")}</a>
    <figcaption><span>{esc(hero['title'])}</span> {esc(hero['technique'])}, <span class="mono">{size_short(hero)}</span></figcaption>
  </figure>
</section>

<section class="section" aria-labelledby="now-title">
  {section_head(L, "On view now", "In the Viewing Room, and a new edition", hid="now-title")}
  <div class="now">
    <a class="now__card now__card--room" href="{L.href('viewing-room/' + room['slug'])}">
      {room3d(L, b3, l3, r3)}
      <span class="label">Viewing Room</span>
      <span class="now__title">{esc(room['title'])}</span>
      <span class="now__text">{len(room['works'])} works hung at true relative size, from six-foot panels to plates that fit in your hand.</span>
      <span class="now__go">Walk the room {ICONS['arrow']}</span>
    </a>
    <div class="now__card now__card--release">
      <a class="now__art" href="{L.href(work_path(murray))}">{picture(L, murray, "(min-width: 900px) 22vw, 60vw")}</a>
      <div class="now__body">
        <span class="label">New edition</span>
        <a class="now__title" href="{L.href(work_path(murray))}">{esc(murray['title'])}</a>
        <span class="now__text">{esc(murray['technique'])}, <span class="mono">{size_short(murray)}</span>. Edition of {ed['size']}, <strong>{ed['available']} of {ed['size']} available</strong>.</span>
        <span class="price">${ed['price']}</span>
        <a class="btn btn--small" href="{L.href('contact', '?work=' + murray['slug'])}">Inquire to purchase</a>
      </div>
    </div>
  </div>
</section>

<section class="section" aria-labelledby="work-title">
  {section_head(L, "The work", "Three ways in", "work", "All work", hid="work-title")}
  <ul class="medium-rows">{rows}</ul>
</section>

<section class="section" aria-labelledby="studio-title">
  {section_head(L, "In the studio", "How the work gets made", "process", "Process", hid="studio-title")}
  <ul class="studio-cards">
    {process_card(L, 'mezzotint', 'mezzotint-07', 'A mezzotint plate with the figure scraped out of the dark ground', 'Process', 'Making a mezzotint', 'Eleven steps from bare copper to print. Hover to flip through.')}
    {process_card(L, 'woodblock', 'woodblock-06', 'Rolling ink onto a carved woodblock portrait', 'Process', 'Making a woodblock print', 'Ten steps from sanded block to print. Hover to flip through.')}
    <li><a href="{SITE['instagram']}" rel="me noopener" target="_blank">{studio_img(L, '(min-width: 900px) 30vw, 92vw')}<span class="label">Instagram</span><span class="studio-cards__name">Work in progress, daily</span><span class="studio-cards__meta">Studies, works in progress and the full archive. {SITE['instagram_handle']}</span></a></li>
  </ul>
</section>

<section class="section about-teaser" aria-labelledby="about-title">
  {section_head(L, "The artist", "Luke Vehorn", "about", "Read more", hid="about-title")}
  <div class="about-teaser__grid">
    <figure>{proc_img(L, 'mezzotint-03', '(min-width: 900px) 40vw, 92vw', alt='Luke Vehorn rocking a copper plate for a mezzotint')}</figure>
    <div class="prose">
      <p class="about-teaser__lede">{esc(bio_short())}</p>
      <p class="about-teaser__links"><a class="text-link" href="{L.href('about')}">About</a> <a class="text-link" href="{L.href('cv')}">CV</a> <a class="text-link" href="{L.href('commissions')}">Commissions</a> <a class="text-link" href="{L.href('contact')}">Contact</a></p>
    </div>
  </div>
</section>
'''
    return layout(L, title=SITE["name"], description=SITE["description"], body=body, canonical=abs_url(""),
                  main=ref(ID_PERSON), about_luke=True, body_class="page-home")


def page_work_index(L):
    body = f'''<section class="page-head">
  <p class="label">Work</p>
  <h1 class="page-title">Painting, woodblock and intaglio.</h1>
  <p class="page-lede">Portraits and figures across three media. Everything here is selected; the full archive and works in progress are on <a class="text-link" href="{SITE['instagram']}" rel="me noopener" target="_blank">Instagram</a>.</p>
</section>
<section class="section section--tight">{work_browser(L, WORKS)}</section>'''
    url = abs_url("work")
    return layout(L, title="Work", description="Paintings, woodblock prints and mezzotints by Luke Vehorn: portraits and the figure.", body=body, section="work", canonical=url,
                  page_type="CollectionPage", about_luke=True, main=ref(url + "#works"), trail=[(None, "Work")],
                  ld=[item_list(url, "Work by Luke Vehorn", WORKS)])


def page_medium(L, k):
    ws = [w for w in WORKS if w["medium"] == k]
    note = ""
    if k == "intaglio":
        note = f'<p class="page-note">Every plate is a mezzotint. <a class="text-link" href="{L.href("process/mezzotint")}">See how one is made</a>.</p>'
    if k == "woodblock":
        note = f'<p class="page-note"><a class="text-link" href="{L.href("process/woodblock")}">See how a woodblock print is made</a>.</p>'
    body = f'''<section class="page-head">
  {crumbs(L, [("work", "Work"), (None, MEDIA[k]["name"])])}
  <h1 class="page-title">{MEDIA[k]['plural']}</h1>
  <p class="page-lede">{esc(MEDIA[k]['blurb'])}</p>
  {note}
</section>
<section class="section section--tight">{work_browser(L, ws, k)}</section>
<section class="section section--tight">{next_medium_band(L, k)}</section>'''
    url = abs_url("work/" + k)
    return layout(L, title=MEDIA[k]["plural"], description=f"{MEDIA[k]['plural']} by Luke Vehorn. {MEDIA[k]['blurb']}", body=body, section="work",
                  canonical=url, page_title=f"{MEDIA[k]['plural']} by Luke Vehorn", page_type="CollectionPage", about_luke=True,
                  og_image=f"assets/img/work/{IMG['work'][ws[0]['slug']]['jpg']}", og_alt=alt_text(ws[0]),
                  main=ref(url + "#works"), trail=[("work", "Work"), (None, MEDIA[k]["name"])],
                  ld=[item_list(url, f"{MEDIA[k]['plural']} by Luke Vehorn", ws), work_image_node(ws[0])])


def ar_block(L, w):
    """'See it on your wall': a true-size model for phones that can place it with the camera (js/ar.js)."""
    if not (ROOT / "assets/models" / f"{w['slug']}.glb").exists():
        return ""
    return f'''<div class="ar" data-ar data-src="{L.asset(f"assets/models/{w['slug']}.glb")}" data-lib="{L.asset("js/vendor/model-viewer.min.js")}" data-title="{esc(w['title'])}" hidden>
        <button class="btn btn--ghost ar__go" type="button">{ICONS['cube']} See it on your wall</button>
        <p class="ar__note">Opens your camera. Point it at a wall and {esc(w['title'])} appears at its real size{', framed' if w['medium'] != 'painting' else ''}.</p>
      </div>'''


def page_artwork(L, w):
    ws = [x for x in WORKS if x["medium"] == w["medium"]]
    i = ws.index(w)
    prev_w, next_w = ws[i - 1], ws[(i + 1) % len(ws)]
    m = IMG["work"][w["slug"]]
    size = size_text(w)
    rows = f'<div><dt>Medium</dt><dd>{esc(w["technique"])}</dd></div>'
    if size:
        rows += f'<div><dt>Size</dt><dd class="mono">{size}</dd></div>'
    if w["subject"] != "other":
        rows += f'<div><dt>Subject</dt><dd>{w["subject"].capitalize()}</dd></div>'
    rooms = [r for r in D["viewingRooms"] if w["slug"] in r["works"]]
    if rooms:
        r = rooms[0]
        rows += f'<div><dt>On view</dt><dd><a class="text-link" href="{L.href("viewing-room/" + r["slug"])}">Viewing Room: {esc(r["title"])}</a></dd></div>'
    if w.get("edition"):
        e = w["edition"]
        avail = f'''<div class="avail avail--edition">
  <p class="avail__line">Edition of {e['size']} · <strong>{e['available']} of {e['size']} available</strong></p>
  <p class="price">${e['price']}</p>
  <a class="btn" href="{L.href('contact', '?work=' + w['slug'])}">Inquire to purchase</a>
</div>'''
    else:
        avail = f'''<div class="avail">
  <p class="avail__line">For availability and pricing, get in touch.</p>
  <a class="btn" href="{L.href('contact', '?work=' + w['slug'])}">Inquire about this work</a>
</div>'''
    url = abs_url(work_path(w))
    img_abs = abs_url(f"assets/img/work/{m['jpg']}")
    kind = kind_text(w)
    desc = (f"{w['title']}, {'an' if kind[0] in 'aeiou' else 'a'} {kind} by Charleston painter and printmaker Luke Vehorn"
            + (f", {size_short(w)}." if size else ".")
            + (f" Edition of {w['edition']['size']}." if w.get("edition") else ""))
    pin = f"https://www.pinterest.com/pin/create/button/?url={html.escape(url)}&media={html.escape(img_abs)}&description={html.escape(desc)}"
    share = f'''<div class="share" aria-label="Share">
  <span class="label">Share</span>
  <a class="share__btn" href="{esc(pin)}" target="_blank" rel="noopener" data-popup aria-label="Save to Pinterest">{ICONS['pinterest']}</a>
  <a class="share__btn" href="https://www.facebook.com/sharer/sharer.php?u={esc(url)}" target="_blank" rel="noopener" data-popup aria-label="Share on Facebook">{ICONS['facebook']}</a>
  <button class="share__btn" type="button" data-copy="{esc(url)}" aria-label="Copy link">{ICONS['link']}</button>
  <button class="share__btn" type="button" data-share data-url="{esc(url)}" data-title="{esc(w['title'] + ' — Luke Vehorn')}" aria-label="Share" hidden>{ICONS['share']}</button>
  <span class="share__status" role="status"></span>
</div>'''
    pager = lambda x, rel, lab: f'''<a href="{L.href(work_path(x))}" rel="{rel}" class="pager__{rel}">
  <span class="pager__img" style="--r:{ratio(x):.4f}">{thumb(L, x)}</span>
  <span class="pager__text"><span class="label">{lab}</span><span class="pager__title">{esc(x['title'])}</span></span>
</a>'''
    n = len(ws)
    body = f'''<article class="artwork">
  {crumbs(L, [("work", "Work"), ("work/" + w["medium"], MEDIA[w["medium"]]["name"]), (None, w["title"])])}
  <div class="artwork__grid">
    <figure class="artwork__art" style="--r:{ratio(w):.4f}">
      <button class="artwork__zoom" type="button" data-zoom="{largest(L, w)}" data-caption="{esc(w['title'] + ' — ' + w['technique'])}" aria-label="View larger">
        {picture(L, w, "(min-width: 1000px) 60vw, 94vw", loading="eager", fetchpriority="high")}
      </button>
      <figcaption class="artwork__hint">Click to view larger · <span class="mono">{i + 1} / {n}</span> in {MEDIA[w['medium']]['plural'].lower()}<span class="keys-hint"> · ← → to browse</span></figcaption>
    </figure>
    <div class="artwork__info">
      <p class="label">{MEDIA[w['medium']]['name']}</p>
      <h1 class="artwork__title">{esc(w['title'])}</h1>
      <dl class="facts">{rows}</dl>
      {avail}
      {ar_block(L, w)}
      {scale_svg(w)}
      {share}
    </div>
  </div>
  <nav class="pager" aria-label="More {MEDIA[w['medium']]['plural'].lower()}">
    {pager(prev_w, "prev", "Previous")}
    {pager(next_w, "next", "Next")}
  </nav>
</article>'''
    return layout(L, title=w["title"], description=desc, body=body, section="work", canonical=url,
                  page_title=f"{w['title']} — {w['technique']} by Luke Vehorn",
                  og_image=f"assets/img/work/{m['jpg']}", og_alt=alt_text(w), og_type="article",
                  page_type="ItemPage", main=ref(artwork_id(w)),
                  trail=[("work", "Work"), ("work/" + w["medium"], MEDIA[w["medium"]]["name"]), (None, w["title"])],
                  ld=[work_node(w), work_image_node(w)], scripts=["js/ar.js"], body_class="page-artwork")


ROOM_IN = {"W": 240, "H": 150, "D": 300}   # the 3D gallery, in inches: 20 ft wide, 12.5 ft high, 25 ft deep
R3K = 70 / 240                               # container-width units (cqw) per inch


def room3d(L, back, left, right, href=None, label=None, cls=""):
    """A small 3D gallery like a white-cube room: back wall, two side walls,
    concrete floor and a track-lit ceiling, with real works hung at true size
    and eye level. back/left/right are lists of (slug, inches from the front)."""
    W, H, D, k = ROOM_IN["W"], ROOM_IN["H"], ROOM_IN["D"], R3K
    c = lambda v: f"{v * k:.3f}cqw"

    def hang(slug, x):
        w = BY_SLUG[slug]
        fh, fw = framed_in(w)
        framed = w["medium"] != "painting"
        top = H - (57 + fh / 2)
        mat = ((fh - w["h"]) / 2 - .75) if framed else 0
        light = max(fw * 1.9, 80)
        return (f'<span class="r3-wash" style="left:{c(x - light / 2)};width:{c(light)};height:{c(top + fh * .8)}"></span>'
                f'<span class="r3-work{" is-framed" if framed else ""}" style="left:{c(x - fw / 2)};top:{c(top)};width:{c(fw)};height:{c(fh)};--mat:{c(mat)};--frame:{c(.75)}">{thumb(L, w)}</span>')

    back_html = "".join(hang(s, W / 2 + off) for s, off in back)
    left_html = "".join(hang(s, x) for s, x in left)            # local left = nearest the viewer
    right_html = "".join(hang(s, D - x) for s, x in right)      # local left = far end
    rails = "".join(f'<span class="r3-rail" style="left:{c(x)}"></span>' for x in (W * .22, W * .78))
    spots = "".join(f'<span class="r3-spot" style="left:{c(x)};top:{c(z)}"></span>' for x in (W * .22, W * .78) for z in (40, 110, 180, 250))
    bench = f'''<div class="r3-bench" style="--bw:{c(60)};--bh:{c(17)};--bd:{c(18)};transform:translate3d(-50%,-50%,0) translateY({c(H / 2 - 8.5)}) translateZ({c(D / 2 - 175)})">
      <i class="r3-bench__front"></i><i class="r3-bench__top"></i><i class="r3-bench__side r3-bench__side--l"></i><i class="r3-bench__side r3-bench__side--r"></i></div>'''
    tag = "a" if href else "div"
    attrs = f' href="{href}"' if href else ""
    aria = f' aria-label="{esc(label)}"' if label else ' aria-hidden="true"'
    return f'''<{tag} class="r3 {cls}"{attrs}{aria} data-room3d style="--W:{c(W)};--H:{c(H)};--D:{c(D)}">
  <div class="r3__cam"><div class="r3__box">
    <div class="r3__face r3__face--back">{back_html}</div>
    <div class="r3__face r3__face--left">{left_html}</div>
    <div class="r3__face r3__face--right">{right_html}</div>
    <div class="r3__face r3__face--floor"></div>
    <div class="r3__face r3__face--ceiling">{rails}{spots}</div>
    {bench}
  </div></div>
</{tag}>'''


def room_for(r):
    """Hang a viewing room's first works in the 3D room: one on the back wall, two per side."""
    ws = r["works"]
    pick = [s for s in ws if BY_SLUG[s].get("h")]
    back = [(pick[0], 0)]
    left = [(pick[1], 110), (pick[3], 215)] if len(pick) > 3 else []
    right = [(pick[2], 105), (pick[4], 205)] if len(pick) > 4 else []
    return back, left, right


def page_vr_index(L):
    cards = ""
    for r in D["viewingRooms"]:
        b, l, rt = room_for(r)
        cards += f'''<li class="room-card">
  {room3d(L, b, l, rt, href=L.href('viewing-room/' + r['slug']), label="Enter the room: " + r['title'])}
  <div class="room-card__text"><span class="label">{esc(r['kicker'])}</span><a class="room-card__title" href="{L.href('viewing-room/' + r['slug'])}">{esc(r['title'])}</a><span>{esc(r['intro'])}</span><span class="room-card__count mono">{len(r['works'])} works</span></div>
</li>'''
    body = f'''<section class="page-head">
  <p class="label">Viewing Room</p>
  <h1 class="page-title">Shows and new work, hung as they would be in the gallery.</h1>
  <p class="page-lede">Each room hangs a body of work at true relative scale, with wall labels, so you can see how big the pieces really are. New shows open here first.</p>
</section>
<section class="section section--tight"><ul class="room-cards">{cards}</ul></section>'''
    return layout(L, title="Viewing Room", description="Luke Vehorn's online viewing rooms: shows and new work at true scale.", body=body, section="viewing-room", canonical=abs_url("viewing-room"),
                  page_type="CollectionPage", about_luke=True, trail=[(None, "Viewing Room")])


def gallery3d(L, r):
    """The Viewing Room as a real 3D white cube (js/gallery3d.js). Hidden unless WebGL2 is there and motion is welcome."""
    data = {"title": r["title"], "works": []}
    ticks = ""
    for n, slug in enumerate(r["works"], 1):
        w = BY_SLUG[slug]
        m = IMG["work"][slug]
        size = size_short(w)
        tex = L.asset(f"assets/img/work/luke-vehorn-{slug}-{m['widths'][-1]}.webp")
        tex_small = L.asset(f"assets/img/work/luke-vehorn-{slug}-{m['widths'][min(1, len(m['widths']) - 1)]}.webp")
        data["works"].append({
            "slug": slug, "title": w["title"], "technique": w["technique"], "size": size or "", "medium": w["medium"],
            "h": w["h"], "w": w["w"], "tex": tex, "texSmall": tex_small, "href": L.href(work_path(w)),
            "inquire": L.href("contact", "?work=" + slug), "zoom": largest(L, w),
            "caption": w["title"] + " — " + w["technique"] + (", " + size if size else ""),
        })
        ticks += f'<li><button type="button" aria-label="{n:02d} {esc(w["title"])}"></button></li>'
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return f'''<section class="g3" data-g3 hidden aria-label="The room in 3D">
    <div class="g3__sticky">
      <canvas class="g3__canvas" aria-hidden="true"></canvas>
      <p class="g3__loading">Hanging the work…</p>
      <div class="g3__hud">
        <div class="g3__card" aria-live="polite">
          <p class="g3__n"></p>
          <p class="g3__title"></p>
          <p class="g3__meta"></p>
          <p class="g3__links" hidden><a data-g3-details href="#">Details</a> · <a data-g3-inquire href="#">Inquire</a> · <button type="button" data-g3-zoom data-zoom="" data-caption="">Look closer</button></p>
          <p class="g3__how"></p>
        </div>
        <nav class="g3__nav" aria-label="Works in the room">
          <button type="button" data-g3-prev aria-label="Previous work">{ICONS['arrow']}</button>
          <ol class="g3__ticks">{ticks}</ol>
          <button type="button" data-g3-next aria-label="Next work">{ICONS['arrow']}</button>
        </nav>
        <div class="g3__bar" aria-hidden="true"><span></span></div>
        <button class="g3__switch" type="button" data-g3-toggle hidden>Simple view</button>
      </div>
    </div>
  </section>
  <script type="application/json" id="g3-data">{blob}</script>'''


def page_vr(L, r):
    items = ""
    for n, slug in enumerate(r["works"], 1):
        w = BY_SLUG[slug]
        size = size_short(w)
        items += f'''<li class="vr-work" data-h="{w['h']}" data-w="{w['w']}" data-medium="{w['medium']}" style="--r:{ratio(w):.4f}">
  <button class="vr-work__frame" type="button" data-zoom="{largest(L, w)}" data-caption="{esc(w['title'] + ' — ' + w['technique'] + (', ' + size if size else ''))}" aria-label="Look closer at {esc(w['title'])}">
    {picture(L, w, "(min-width: 900px) 40vw, 80vw")}
  </button>
  <div class="vr-label">
    <span class="vr-label__n">{n:02d}</span>
    <span class="vr-label__title">{esc(w['title'])}</span>
    <span>{esc(w['technique'])}</span>
    <span class="mono">{size or ''}</span>
    <span class="vr-label__links"><a href="{L.href(work_path(w))}">Details</a> · <a href="{L.href('contact', '?work=' + slug)}">Inquire</a></span>
  </div>
  <svg class="vr-scale" viewBox="0 0 100 100" aria-hidden="true"></svg>
</li>'''
    b, l, rt = room_for(r)
    body = f'''<section class="vr" data-room>
  <div class="vr__hero">
    <div class="vr__intro">
      {crumbs(L, [("viewing-room", "Viewing Room"), (None, r["title"])])}
      <h1 class="page-title">{esc(r['title'])}</h1>
      <p class="page-lede">{esc(r['intro'])}</p>
      <p class="vr__how label"><span class="vr__how-desk">Scroll to walk along the wall · Click a work to look closer</span><span class="vr__how-mob">Scroll through the room · Tap a work to look closer</span></p>
      <p class="g3-try"><button class="btn btn--small" type="button" data-g3-toggle hidden>Walk the room in 3D</button></p>
    </div>
    {room3d(L, b, l, rt, cls="r3--hero")}
  </div>
  {gallery3d(L, r)}
  <div class="vr__track">
    <div class="vr__stage">
      <div class="vr__wall">
        <div class="vr__rail" aria-hidden="true"></div>
        <ol class="vr__works">{items}</ol>
        <div class="vr__floor" aria-hidden="true"></div>
      </div>
      <div class="vr__progress" aria-hidden="true"><span></span></div>
    </div>
  </div>
  <div class="vr__end">
    <p class="label">End of the room</p>
    <p class="display">Interested in a piece?</p>
    <p><a class="btn" href="{L.href('contact')}">Get in touch</a> <a class="text-link" href="{L.href('work')}">Browse all work</a></p>
  </div>
</section>'''
    url = abs_url("viewing-room/" + r["slug"])
    first = BY_SLUG[r["works"][0]]
    return layout(L, title=f"{r['title']} — Viewing Room", description=r["intro"], body=body, section="viewing-room",
                  canonical=url, page_type="CollectionPage", about_luke=True, main=ref(url + "#works"),
                  og_image=f"assets/img/work/{IMG['work'][first['slug']]['jpg']}", og_alt=alt_text(first),
                  trail=[("viewing-room", "Viewing Room"), (None, r["title"])],
                  ld=[item_list(url, f"{r['title']}: Luke Vehorn viewing room", [BY_SLUG[x] for x in r["works"]]), work_image_node(first)], scripts=["js/viewing-room.js"], modules=["js/gallery3d.js"], body_class="page-vr")


def cycle_attr(L, key):
    """Image list for a process card that flips through its steps on hover."""
    imgs = [L.asset(f"assets/img/process/{s['img']}-{IMG['process'][s['img']]['widths'][0]}.webp") for s in P[key]["steps"]]
    return " data-cycle=\"" + "|".join(imgs) + "\""


def process_card(L, key, img, alt, label, name, meta, cls="studio-cards"):
    return (f'<li><a href="{L.href("process/" + key)}"{cycle_attr(L, key)}><span class="cycle">{proc_img(L, img, "(min-width: 900px) 30vw, 92vw", alt=alt)}</span>'
            f'<span class="label">{label}</span><span class="{cls}__name">{name}</span><span class="{cls}__meta">{meta}</span></a></li>')


def page_process_index(L):
    body = f'''<section class="page-head">
  <p class="label">Process</p>
  <h1 class="page-title">How the prints are made.</h1>
  <p class="page-lede">Both kinds of print start as a slab of material and a lot of patience. Each page plays the process step by step, from the blank plate or block to the finished sheet. Pause it whenever you like.</p>
</section>
<section class="section section--tight">
  <ul class="studio-cards studio-cards--two">
    {process_card(L, 'mezzotint', 'mezzotint-07', 'A mezzotint plate with the figure scraped out of the dark ground', f'{len(P["mezzotint"]["steps"])} steps', 'Making a mezzotint', esc(P['mezzotint']['intro']))}
    {process_card(L, 'woodblock', 'woodblock-05', 'A carved woodblock portrait with gouges and wood shavings', f'{len(P["woodblock"]["steps"])} steps', 'Making a woodblock print', esc(P['woodblock']['intro']))}
  </ul>
</section>'''
    return layout(L, title="Process", description="How Luke Vehorn makes mezzotints and woodblock prints, step by step.", body=body, section="process", canonical=abs_url("process"),
                  about_luke=True, trail=[(None, "Process")])


def page_process(L, key):
    pr = P[key]
    n = len(pr["steps"])
    slides, texts, bars, thumbs = "", "", "", ""
    for i, s in enumerate(pr["steps"]):
        m = IMG["process"][s["img"]]
        slides += (f'<figure class="player__slide{" is-active" if i == 0 else ""}" data-i="{i}" style="--max:{min(m["w"] * 1.7, 1400):.0f}px">'
                   f'{proc_img(L, s["img"], "(min-width: 1000px) 60vw, 100vw", loading="eager" if i < 2 else "lazy", alt=s["title"])}</figure>')
        texts += f'''<div class="player__text{" is-active" if i == 0 else ""}" data-i="{i}">
  <p class="player__n mono"><span>{i + 1:02d}</span> / {n:02d}</p>
  <h2 class="player__title">{esc(s['title'])}</h2>
  <p class="player__body">{esc(s['text'])}</p>
</div>'''
        bars += f'<li><button type="button" data-go="{i}" aria-label="Step {i + 1}: {esc(s["title"])}"><span class="player__fill"></span></button></li>'
        thumbs += f'<li><button type="button" data-go="{i}">{proc_img(L, s["img"], "120px", alt="")}<span class="mono">{i + 1:02d}</span><span>{esc(s["title"])}</span></button></li>'
    other = "woodblock" if key == "mezzotint" else "mezzotint"
    medium = "intaglio" if key == "mezzotint" else "woodblock"
    final = ""
    if pr.get("finalSlug"):
        fw = BY_SLUG[pr["finalSlug"]]
        final = f'<a class="btn" href="{L.href(work_path(fw))}">See {esc(fw["title"])}</a> '
    icon_play = '<svg class="i-play" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M8 5.5v13l10.5-6.5z"/></svg>'
    icon_pause = '<svg class="i-pause" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>'
    chev = lambda d: f'<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" d="{"M14.5 6 8.5 12l6 6" if d == "l" else "M9.5 6l6 6-6 6"}"/></svg>'
    body = f'''<section class="page-head">
  {crumbs(L, [("process", "Process"), (None, pr["short"])])}
  <h1 class="page-title">{esc(pr['title'])}</h1>
  <p class="page-lede">{esc(pr['intro'])}</p>
</section>
<section class="player" data-player data-interval="5600" aria-label="{esc(pr['title'])}, step by step">
  <div class="player__frame">
    <div class="player__stage">{slides}<span class="player__wipe" aria-hidden="true"></span></div>
    <div class="player__side">
      <p class="player__ghost mono" aria-hidden="true">01</p>
      <div class="player__texts" aria-live="off">{texts}</div>
      <div class="player__ui">
        <div class="player__buttons">
          <button class="player__btn" type="button" data-act="prev" aria-label="Previous step">{chev("l")}</button>
          <button class="player__btn player__btn--play" type="button" data-act="toggle" aria-label="Pause">{icon_pause}{icon_play}</button>
          <button class="player__btn" type="button" data-act="next" aria-label="Next step">{chev("r")}</button>
          <span class="player__state mono" aria-hidden="true">Playing</span>
        </div>
        <ol class="player__bar">{bars}</ol>
      </div>
    </div>
  </div>
</section>
<section class="section steps-index" aria-labelledby="steps-title">
  {section_head(L, "All steps", "Jump to a step", hid="steps-title")}
  <ol class="steps-grid">{thumbs}</ol>
</section>
<section class="section section--tight">
  <div class="process-end">
    <p class="display">See the {MEDIA[medium]['plural'].lower()}.</p>
    <p>{final}<a class="btn" href="{L.href('work/' + medium)}">All {MEDIA[medium]['plural'].lower()}</a> <a class="text-link" href="{L.href('process/' + other)}">How a {P[other]['short'].lower()} is made</a></p>
  </div>
</section>'''
    url = abs_url("process/" + key)
    ld = {"@type": "HowTo", "@id": url + "#howto", "name": pr["title"], "description": pr["intro"],
          "author": ref(ID_PERSON), "mainEntityOfPage": ref(url + "#webpage"),
          "step": [{"@type": "HowToStep", "position": i + 1, "name": s["title"], "text": s["text"],
                    "image": abs_url(f"assets/img/process/{s['img']}-{IMG['process'][s['img']]['widths'][-1]}.webp")} for i, s in enumerate(pr["steps"])]}
    return layout(L, title=pr["title"], description=pr["intro"], body=body, section="process", canonical=url,
                  about_luke=True, main=ref(url + "#howto"), trail=[("process", "Process"), (None, pr["short"])], ld=[ld], scripts=["js/process.js"], body_class="page-process")


def bio_paragraphs():
    md = (ROOT / "data/bio.md").read_text()
    full = md.split("## Full bio", 1)[1].split("## Short version", 1)[0].strip()
    return [p.strip() for p in full.split("\n\n") if p.strip()]


def page_about(L):
    paras = bio_paragraphs()
    out = []
    for p in paras:
        t = esc(p)
        t = t.replace("Heron &amp; Heir", f'<a class="text-link" href="{SITE["heron"]}" rel="noopener" target="_blank">Heron &amp; Heir</a>')
        out.append(f"<p>{t}</p>")
    body = f'''<section class="about">
  <div class="about__head">
    <p class="label">About</p>
    <h1 class="page-title">Luke Vehorn</h1>
    <p class="page-lede">Painter and woodblock printmaker. Charleston, South Carolina.</p>
  </div>
  <figure class="about__img">{studio_img(L, "(min-width: 1000px) 50vw, 100vw", loading="eager")}<figcaption>The print studio.</figcaption></figure>
  <div class="about__body prose">
    {''.join(out)}
    <p class="about__links"><a class="btn" href="{L.href('cv')}">CV</a> <a class="text-link" href="{L.href('commissions')}">Commissions</a> <a class="text-link" href="{L.href('contact')}">Contact</a></p>
  </div>
</section>'''
    return layout(L, title="About", description=bio_short(), body=body, section="about", canonical=abs_url("about"),
                  page_type="ProfilePage", main=ref(ID_PERSON), trail=[(None, "About")])


def bio_short():
    md = (ROOT / "data/bio.md").read_text()
    return md.split("## Short version", 1)[1].strip().split("\n\n")[0].strip()


def page_privacy(L):
    body = f'''<section class="cv privacy">
  <div class="page-head">
    {crumbs(L, [(None, "Privacy")])}
    <h1 class="page-title">Privacy</h1>
    <p class="page-lede">What this site collects and why: anonymous visit statistics, and only what you choose to send.</p>
  </div>
  <div class="cv__grid prose">
    <section><h2 class="label">Visit statistics</h2>
      <p>This site uses Google Analytics to count visits: which pages are viewed, how people found the site, the kind of device and browser used, and the country or city a visit comes from. It sets cookies so a returning visitor isn't counted as a new one.</p>
      <p>Google uses your IP address only briefly, to work out that rough location and to filter out spam, and does not store it. Google's advertising features are switched off, so nothing collected here is used to show you ads.</p>
      <p>To opt out on every site, install <a class="text-link" href="https://tools.google.com/dlpage/gaoptout" rel="noopener" target="_blank">Google's opt-out browser add-on</a> or turn on your browser's tracking protection.</p>
    </section>
    <section><h2 class="label">Messages</h2>
      <p>When you use the contact form, your name, email address and message are sent to Luke by email through the form service Web3Forms. They are used only to reply to you.</p>
    </section>
    <section><h2 class="label">Studio notes</h2>
      <p>If you join the newsletter, your email address is kept with MailerLite and used only to send Studio notes. Every email has an unsubscribe link.</p>
    </section>
    <section><h2 class="label">Nothing else</h2>
      <p>Your information is never sold or shared for marketing. Questions about any of this? <a class="text-link" href="{L.href('contact')}">Get in touch</a>.</p>
      <p class="page-note">Last updated December 9, 2026.</p>
    </section>
  </div>
</section>'''
    return layout(L, title="Privacy", description="What lukevehorn.com collects: anonymous visit statistics through Google Analytics, and only what you choose to send.",
                  body=body, canonical=abs_url("privacy"), trail=[(None, "Privacy")])


def page_cv(L):
    body = f'''<section class="cv">
  <div class="page-head">
    {crumbs(L, [("about", "About"), (None, "CV")])}
    <h1 class="page-title">CV</h1>
  </div>
  <div class="cv__grid">
    <section><h2 class="label">Education</h2><ul class="cv-list">
      <li><span class="cv-list__year">2002</span><span>BA, Studio Art, College of Charleston, Charleston, SC</span></li>
      <li><span class="cv-list__year"></span><span>Queen's College, South Africa</span></li>
    </ul></section>
    <section><h2 class="label">Selected exhibitions</h2><ul class="cv-list">
      <li><span class="cv-list__year"></span><span>Halsey Institute of Contemporary Art, Charleston, SC</span></li>
      <li><span class="cv-list__year"></span><span>Redux Contemporary Art Center, Charleston, SC</span></li>
      <li><span class="cv-list__year"></span><span>Exhibited work in South Africa through the mid-to-late 2000s</span></li>
    </ul></section>
    <section><h2 class="label">Awards</h2><ul class="cv-list">
      <li><span class="cv-list__year">2006</span><span>President's Choice Award, Halsey Institute of Contemporary Art</span></li>
    </ul></section>
    <section><h2 class="label">Teaching and studio</h2><ul class="cv-list">
      <li><span class="cv-list__year"></span><span>Founding member, Redux Contemporary Art Center, Charleston, SC</span></li>
      <li><span class="cv-list__year"></span><span>Studio artist and printmaking instructor, Redux Contemporary Art Center</span></li>
    </ul></section>
    <section><h2 class="label">Also</h2><ul class="cv-list">
      <li><span class="cv-list__year"></span><span>Founder and painter, <a class="text-link" href="{SITE['heron']}" rel="noopener" target="_blank">Heron &amp; Heir</a></span></li>
    </ul></section>
  </div>
</section>'''
    return layout(L, title="CV", description="CV for Luke Vehorn: education, exhibitions and awards.", body=body, section="about", canonical=abs_url("cv"),
                  about_luke=True, trail=[("about", "About"), (None, "CV")])


def page_commissions(L):
    steps = [
        ("Start a conversation", "Tell Luke who the portrait is of, what it is for, and whether you are picturing a painting, a woodblock print or a mezzotint."),
        ("References", "Together you settle on the photographs or sitting the portrait will be made from."),
        ("Size, medium and quote", "Price depends on size and medium. You agree on both, and on timing, before work begins."),
        ("In the studio", "The portrait is made by hand, start to finish."),
        ("Delivery", "The finished piece is delivered or shipped to you."),
    ]
    lis = "".join(f'<li><span class="step__n"><span>{i:02d}</span></span><h3>{esc(t)}</h3><p>{esc(d)}</p></li>' for i, (t, d) in enumerate(steps, 1))
    examples = "".join(work_card(L, BY_SLUG[s], "(min-width: 900px) 22vw, 45vw") for s in ["time-nor-tide", "julie", "dow", "king-benedict"])
    body = f'''<section class="page-head">
  <p class="label">Commissions</p>
  <h1 class="page-title">Portrait commissions.</h1>
  <p class="page-lede">Luke takes a small number of portrait commissions in oil, woodblock and mezzotint: people, families and the faces that matter to you.</p>
  <p><a class="btn" href="{L.href('contact', '?type=commission')}">Ask about a commission</a></p>
</section>
<section class="section">
  <ol class="commission-steps">{lis}</ol>
</section>
<section class="section" aria-labelledby="ex-title">
  <div class="section__head">{drips_svg()}<h2 id="ex-title" class="display">Portraits from the studio</h2><a class="text-link" href="{L.href('work')}">All work</a></div>
  <ul class="tiles">{examples}</ul>
</section>
<section class="band band--wall heron">
  <p class="label">Looking for something different?</p>
  <p class="display">Still-life portraits of the objects that stand for someone.</p>
  <p>Luke also paints commissioned still lifes through Heron &amp; Heir, his studio for portraits of the things that stand for the men in his clients' lives.</p>
  <a class="text-link" href="{SITE['heron']}" rel="noopener" target="_blank">Visit Heron &amp; Heir</a>
</section>'''
    url = abs_url("commissions")
    service = {"@type": "Service", "@id": url + "#service", "name": "Portrait commissions", "serviceType": "Commissioned portrait",
               "description": "Portrait commissions in oil, woodblock and mezzotint: people, families and the faces that matter to you. Price depends on size and medium.",
               "provider": ref(ID_PERSON), "url": url,
               "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Commissioned portraits", "itemListElement": [
                   {"@type": "Offer", "itemOffered": {"@type": "Service", "name": f"Commissioned portrait, {m}"}} for m in ("oil painting", "woodblock print", "mezzotint")]}}
    return layout(L, title="Commissions", description="Commission a portrait from Luke Vehorn in oil, woodblock or mezzotint.", body=body, canonical=url,
                  page_title="Portrait commissions — Luke Vehorn", about_luke=True, main=ref(url + "#service"), trail=[(None, "Commissions")], ld=[service])


def page_contact(L):
    key = SITE["web3forms_key"]
    options = "".join(f'<option value="{v}">{t}</option>' for v, t in [("artwork", "An artwork"), ("print", "Buying a print"), ("commission", "A commission"), ("press", "Press or exhibitions"), ("other", "Something else")])
    work_opts = '<option value="">—</option>' + "".join(f'<option value="{w["slug"]}"{" data-edition=\"1\"" if w.get("edition") else ""}>{esc(w["title"])} ({MEDIA[w["medium"]]["name"]})</option>' for w in WORKS)
    off = "" if key else f'<p class="form-off">The contact form switches on once the studio email is set up. Until then, the quickest way to reach Luke is a message on <a class="text-link" href="{SITE["instagram"]}" rel="me noopener" target="_blank">Instagram</a>.</p>'
    body = f'''<section class="contact">
  <div class="contact__head">
    <p class="label">Contact</p>
    <h1 class="page-title">Get in touch.</h1>
    <p class="page-lede">Questions about a piece, prints, commissions, press or shows.</p>
    <p>Or find the studio on <a class="text-link" href="{SITE['instagram']}" rel="me noopener" target="_blank">Instagram {SITE['instagram_handle']}</a>.</p>
  </div>
  <form class="contact-form" action="https://api.web3forms.com/submit" method="POST"{'' if key else ' data-off="true"'}>
    {off}
    <input type="hidden" name="access_key" value="{esc(key)}">
    <input type="hidden" name="subject" value="New inquiry — lukevehorn.com">
    <input type="hidden" name="from_name" value="lukevehorn.com">
    <input type="checkbox" name="botcheck" class="visually-hidden" tabindex="-1" autocomplete="off" aria-hidden="true">
    <div class="field"><label for="c-name">Name</label><input id="c-name" name="name" autocomplete="name" required></div>
    <div class="field"><label for="c-email">Email</label><input id="c-email" name="email" type="email" autocomplete="email" required></div>
    <div class="field"><label for="c-type">About</label><select id="c-type" name="inquiry">{options}</select></div>
    <div class="field"><label for="c-work">Artwork <span class="optional">(optional)</span></label><select id="c-work" name="artwork">{work_opts}</select></div>
    <div class="field field--wide"><label for="c-msg">Message</label><textarea id="c-msg" name="message" rows="6" required></textarea></div>
    <div class="field field--wide"><button class="btn" type="submit">Send message</button><p class="form-status" role="status"></p></div>
  </form>
</section>'''
    return layout(L, title="Contact", description="Contact Luke Vehorn about artwork, prints, commissions or press.", body=body, section="contact", canonical=abs_url("contact"),
                  page_type="ContactPage", about_luke=True, trail=[(None, "Contact")])


def page_404(L):
    body = f'''<section class="page-head notfound">
  <p class="label">Not found</p>
  <h1 class="page-title">That page isn't hanging here.</h1>
  <p class="page-lede">It may have moved when the site was rebuilt.</p>
  <p><a class="btn" href="{L.href('work')}">View the work</a> <a class="text-link" href="{L.href('')}">Home</a></p>
</section>'''
    return layout(L, title="Not found", description="Page not found.", body=body, canonical=abs_url(""), hide_intro=True)


# ---------------------------------------------------------------- files for search engines and AI tools
def work_line(w):
    bits = [w["technique"]] + ([size_short(w)] if w.get("h") else [])
    if w.get("edition"):
        e = w["edition"]
        bits.append(f"edition of {e['size']}, ${e['price']}")
    return f"- [{w['title']}]({abs_url(work_path(w))}): {', '.join(bits)}"


def llms_txt(full=False):
    """llms.txt: a plain summary of Luke and the site for AI tools (llmstxt.org).
    llms-full.txt adds the full bio and every work. Both are rebuilt from the same
    data as the pages, so they stay in sync with the site copy."""
    lines = ["# Luke Vehorn", "", f"> {bio_short()}", "",
             "Luke Vehorn's portfolio site: oil paintings, woodblock prints and mezzotints (intaglio), mostly portraits and the figure, "
             "with an online viewing room, step-by-step process pages and portrait commissions. Prices are shown only for print editions; "
             "other works are by inquiry through the contact page.", "",
             "- Name: Luke Vehorn", "- Work: painter and printmaker (oil painting, woodblock / reduction woodcut, mezzotint)",
             "- Based in: Charleston, South Carolina, USA", "- Education: BA, Studio Art, College of Charleston",
             "- Founding member of Redux Contemporary Art Center, Charleston",
             "- Award: President's Choice Award, Halsey Institute of Contemporary Art",
             f"- Also: founder and painter of Heron & Heir ({SITE['heron']}/), commissioned still-life portraits in oil", "",
             "## Pages", f"- [Home]({abs_url('')})", f"- [Work]({abs_url('work')}): all work by medium",
             *[f"- [{MEDIA[k]['plural']}]({abs_url('work/' + k)}): {MEDIA[k]['blurb']}" for k in MEDIA_ORDER],
             f"- [Viewing Room]({abs_url('viewing-room')}): shows and new work hung at true scale, in 3D",
             f"- [Process: Mezzotint]({abs_url('process/mezzotint')}): {P['mezzotint']['intro']}",
             f"- [Process: Woodblock]({abs_url('process/woodblock')}): {P['woodblock']['intro']}",
             f"- [About]({abs_url('about')}): biography", f"- [CV]({abs_url('cv')}): education, exhibitions and awards",
             f"- [Commissions]({abs_url('commissions')}): portrait commissions in oil, woodblock and mezzotint",
             f"- [Contact]({abs_url('contact')}): inquiries about work, prints, commissions or press", ""]
    if full:
        lines += ["## Biography", "", *[p + "\n" for p in bio_paragraphs()]]
        for k in MEDIA_ORDER:
            lines += [f"## {MEDIA[k]['plural']}", "", MEDIA[k]["blurb"], ""]
            lines += [work_line(w) for w in WORKS if w["medium"] == k] + [""]
    else:
        lines += ["## Current edition"] + [work_line(w) for w in WORKS if w.get("edition")] + [""]
        lines += ["## Optional", f"- [Full text]({abs_url('llms-full.txt')}): biography and every work with medium and size", ""]
    lines += ["## Elsewhere", *[f"- {n}: {u}" for _, n, u in socials()],
              f"- Heron & Heir (Luke's commissioned still-life studio): {SITE['heron']}/", ""]
    return "\n".join(lines)


# Crawlers that collect AI training data are asked to stay out (Luke's standing rule);
# search engines, AI search and AI assistants fetching a page for someone are welcome.
AI_TRAINING_BOTS = ["GPTBot", "ClaudeBot", "Google-Extended", "Applebot-Extended", "meta-externalagent",
                    "CCBot", "Bytespider", "cohere-training-data-crawler", "ImagesiftBot"]
AI_SEARCH_BOTS = ["OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User"]


def robots_txt():
    return "\n".join([
        "# lukevehorn.com",
        "# Search engines and AI search tools are welcome, so Luke Vehorn's work can be found and cited.",
        "# AI model-training crawlers are asked to stay out, to keep the artwork out of training data.",
        "", "# AI training crawlers: not allowed",
        *[f"User-agent: {b}" for b in AI_TRAINING_BOTS], "Disallow: /",
        "", "# AI search and assistants (ChatGPT, Claude, Perplexity): welcome",
        *[f"User-agent: {b}" for b in AI_SEARCH_BOTS], "Allow: /",
        "", "# Everyone else, including Google, Bing and DuckDuckGo: welcome",
        "User-agent: *", "Allow: /",
        "", f"Sitemap: {abs_url('sitemap.xml')}", ""])


def sitemap_xml(paths):
    rows = []
    for p in paths:
        if p == "404":
            continue
        loc = abs_url("" if p == "index" else p)
        imgs = ""
        w = next((x for x in WORKS if work_path(x) == p), None)
        if w:
            jpg = abs_url(f"assets/img/work/{IMG['work'][w['slug']]['jpg']}")
            imgs = f"\n    <image:image><image:loc>{esc(jpg)}</image:loc></image:image>"
        elif p == "about" or p == "index":
            imgs = f"\n    <image:image><image:loc>{abs_url(STUDIO_JPG)}</image:loc></image:image>"
        rows.append(f"  <url>\n    <loc>{esc(loc)}</loc>{imgs}\n  </url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
            + "\n".join(rows) + "\n</urlset>\n")


# ---------------------------------------------------------------- old OtherPeoplesPixels addresses
# Links and search results still point at the old site's pages. Each one is sent,
# permanently, to the same work (or the nearest page) on the new site.
OPP_ARTWORKS = {   # old /artwork/<id>-Title.html -> new work slug
    "3364049": "humor-nelson-mandela", "2170633": "i-aint-mad-at-cha", "2061005": "im-just-a-girl",
    "3364003": "diamonds-on-the-soles-of-her-shoes", "3364005": "i-know-what-i-know", "3364009": "gumboots",
    "3802435": "bill", "3364034": "tide", "2344452": "king-benedict", "2445281": "time-nor-tide",
    "1683207": "this-time-last-year", "1002999": "boetie-and-bon", "3802397": "mr-murray", "3802404": "julie",
    "3802402": "laura", "1123032": "a-belle", "1577126": "pedal", "1123030": "pressing-buttons", "1019673": "massi",
    "1172120": "fabric-snipper", "1054567": "dow", "1002960": "hot-under-the-collar", "1002955": "peeling-back-the-layers",
    "955419": "splendid", "955418": "damn-you", "955420": "the-spencers", "955423": "blc", "955422": "bourbon-and-ginger",
    "955382": "with-grace", "953413": "substitute-printmaker", "953460": "self-portrait",
}
OPP_GONE = {   # old works not on the new site -> the page for their old section
    "work/painting": ["3364052", "3364026", "3364025", "3364024", "3364023", "3364022", "3364016", "2305559", "2101833",
                      "2061003", "2061004", "2305556", "2305562", "3364010", "3364007",   # Faces (all oils)
                      "953407", "2191870", "1309828", "1261190", "1243372", "2936472", "1003000", "1003059",
                      "1003070", "1003071", "1003069", "1003073", "1003075"],                 # Painting
    "about": ["1320635", "1320636", "1320638", "1320637", "1320639", "1019600", "1019605", "1019611", "1019614",
              "1019616", "1019617", "1019618", "1019619", "1019620", "1019613", "1099053", "1088904", "1088901",
              "1088908", "955350", "955349", "955345", "955344", "955343", "955342", "955341", "955340",
              "955339", "955338", "955337", "955336"],                                       # REDUX studio photos
}
OPP_PAGES = [   # (old path pattern, new path)
    ("/home(\\.html)?", "/"), ("/section/120336(.*)", "/work"), ("/section/381723(.*)", "/work"),
    ("/section/120352(.*)", "/work/painting"), ("/section/120357(.*)", "/work"), ("/section/120577(.*)", "/about"),
    ("/news(\\.html)?", "/cv"), ("/section/(.*)", "/work"),
]


def redirects():
    r = []
    for old, slug in OPP_ARTWORKS.items():
        r.append((f"/artwork/{old}-(.*)", "/" + work_path(BY_SLUG[slug])))
    for dest, ids in OPP_GONE.items():
        r += [(f"/artwork/{old}-(.*)", "/" + dest) for old in ids]
    r += [("/artwork/(.*)", "/work")] + OPP_PAGES
    out = [{"source": s, "destination": d, "permanent": True} for s, d in r]
    if SITE["live"]:
        # the Vercel address is only a back door once the real domain is live
        out.append({"source": "/:path*", "has": [{"type": "host", "value": "luke-vehorn-art.vercel.app"}],
                    "destination": SITE["domain"] + "/:path*", "permanent": True})
    return out


def vercel_json():
    every = [{"key": "X-Content-Type-Options", "value": "nosniff"},
             {"key": "Referrer-Policy", "value": "strict-origin-when-cross-origin"},
             {"key": "Permissions-Policy", "value": "camera=(), microphone=(), geolocation=()"}]
    if not SITE["live"]:
        every.insert(0, {"key": "X-Robots-Tag", "value": "noindex, nofollow"})
    text = [{"key": "Content-Type", "value": "text/plain; charset=utf-8"}]
    return {
        "$schema": "https://openapi.vercel.sh/vercel.json",
        "cleanUrls": True,
        "trailingSlash": False,
        "redirects": redirects(),
        "headers": [
            {"source": "/(.*)", "headers": every},
            {"source": "/llms.txt", "headers": text},
            {"source": "/llms-full.txt", "headers": text},
            {"source": "/assets/fonts/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}]},
            {"source": "/assets/img/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=604800, stale-while-revalidate=2592000"}]},
        ],
    }


# ---------------------------------------------------------------- main
def build(out, mode):
    pages = {"index": page_home, "work": page_work_index, "viewing-room": page_vr_index, "process": page_process_index,
             "about": page_about, "cv": page_cv, "commissions": page_commissions, "contact": page_contact, "privacy": page_privacy, "404": page_404}
    written = []

    def emit(path, fn, *args):
        L = Linker(mode, path)
        dest = out / (path + ".html")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(fn(L, *args))
        written.append(path)

    for path, fn in pages.items():
        emit(path, fn)
    for k in MEDIA_ORDER:
        emit("work/" + k, page_medium, k)
    for w in WORKS:
        emit(work_path(w), page_artwork, w)
    for r in D["viewingRooms"]:
        emit("viewing-room/" + r["slug"], page_vr, r)
    for k in P:
        emit("process/" + k, page_process, k)
    (out / "llms.txt").write_text(llms_txt())
    (out / "llms-full.txt").write_text(llms_txt(full=True))
    if mode == "clean":
        (out / "vercel.json").write_text(json.dumps(vercel_json(), indent=2) + "\n")
        live_files = {"robots.txt": robots_txt(), "sitemap.xml": sitemap_xml(written),
                      SITE["indexnow_key"] + ".txt": SITE["indexnow_key"]}
        for name, text in live_files.items():
            if SITE["live"]:
                (out / name).write_text(text)
            else:
                (out / name).unlink(missing_ok=True)   # nothing that invites crawlers before GO LIVE
    return written


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write a relative-link copy (with assets) to this folder")
    a = ap.parse_args()
    if a.preview:
        out = Path(a.preview)
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        for d in ("assets", "css", "js"):
            shutil.copytree(ROOT / d, out / d)
        n = build(out, "file")
        # A claude.ai artifact wraps its main page in its own document
        # skeleton, so the preview's front page carries only its contents.
        idx = out / "index.html"
        h = idx.read_text()
        h = re.sub(r"<title>.*?</title>", "<title>lukevehorn.com Preview</title>", h, count=1)
        for tag in ("<!doctype html>", '<html lang="en">', "<head>", "</head>", "</body>", "</html>"):
            h = h.replace(tag, "", 1)
        h = re.sub(r'<body class="[^"]*">', "", h, count=1)
        idx.write_text(h.strip() + "\n")
    else:
        # remove previously generated pages, then rebuild
        for p in ["work", "viewing-room", "process"]:
            shutil.rmtree(ROOT / p, ignore_errors=True)
        n = build(ROOT, "clean")
    print(f"{len(n)} pages")


if __name__ == "__main__":
    main()
