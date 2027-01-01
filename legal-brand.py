#!/usr/bin/env python3
"""Apply vyant.ai branding (fonts, header, footer, favicon) to the pages in legal/.

The legal hub is generated elsewhere from Markdown (build.py in the legal-site package).
If it is rebuilt and copied into legal/ again, run this script afterwards:

    python3 legal-brand.py

It is safe to run more than once. It only touches legal/*.html; the shared styles live in
legal/site.css (site tokens, header, footer) and legal/legal.css (document layout).
"""
import hashlib, pathlib, re, sys

root = pathlib.Path(__file__).resolve().parent
legal = root / "legal"
site = (root / "index.html").read_text(encoding="utf-8")

FONT = ('<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800'
        '&display=swap" rel="stylesheet">')
ICONS = ('<link rel="icon" href="/favicon.ico" sizes="48x48">'
         '<link rel="icon" href="/favicon.svg" type="image/svg+xml">'
         '<link rel="apple-touch-icon" href="/apple-touch-icon.png">'
         '<link rel="manifest" href="/site.webmanifest">')

def site_header():
    h = re.search(r'<header class="site">.*?</header>', site, re.S).group(0)
    h = h.replace('href="#" data-sec="contact"', 'href="/#contact"')
    h = re.sub(r'\s*data-go="[^"]*"', '', h)
    return h

def site_footer():
    f = re.search(r'<footer>.*?</footer>', site, re.S).group(0)
    # section links become /page/#section so they work from outside the single-page site
    f = re.sub(r'href="([^"#]*)" data-sec="([^"]+)"', r'href="\1#\2"', f)
    return f.replace('<footer>', '<footer class="sitefoot">', 1)

SUBNAV = ('<div class="legalbar"><div class="wrap legalbar-in">'
          '<a class="legalhome" href="/legal/">Platform legal</a>'
          '<nav class="topnav" aria-label="Legal">{links}</nav></div></div>')

SCRIPT = ('<script>(function(){var n=document.getElementById("nav"),b=document.getElementById("burger");'
          'if(n&&b)b.addEventListener("click",function(){var o=n.classList.toggle("open");'
          'b.setAttribute("aria-expanded",o)});'
          # outside vyant.ai (the claude.ai preview) the site is one page with #views beside legal/: rewrite /path/ links to it
          'if(/(^|\\.)vyant\\.ai$|^localhost$|^127\\.0\\.0\\.1$/.test(location.hostname))return;'
          'document.querySelectorAll("a[href^=\\"/\\"]").forEach(function(a){var h=a.getAttribute("href"),'
          'l=/^\\/legal\\/([a-z-]+\\.html)$/.exec(h),m=/^\\/([a-z-]*)\\/?(#.*)?$/.exec(h);'
          'if(l){a.setAttribute("href",l[1]);return}if(!m)return;'
          'if(m[1]==="legal"){a.setAttribute("href","index.html");return}'
          'if(/^(privacy|terms|cookies|licenses)$/.test(m[1])){a.setAttribute("href",m[1]+".html");return}'
          'a.setAttribute("href","../index.html"+(m[1]?"#"+m[1]:""))})})();</script>')

header, footer = site_header(), site_footer()
changed = 0
for page in sorted(legal.glob("*.html")):
    s = page.read_text(encoding="utf-8")
    before = s
    s = re.sub(r'(href="(?:site|legal)\.css)\?v=[0-9a-f]+"', r'\1"', s)      # put back at the end of this script
    # fonts and favicon
    s = re.sub(r'<link href="https://fonts\.googleapis\.com/css2\?family=[^"]+" rel="stylesheet">', FONT, s)
    if 'href="/favicon.svg"' not in s:
        s = s.replace('<link rel="preconnect" href="https://fonts.googleapis.com">', ICONS + '<link rel="preconnect" href="https://fonts.googleapis.com">', 1)
    if 'href="site.css"' not in s:
        s = s.replace('<link rel="stylesheet" href="legal.css">', '<link rel="stylesheet" href="site.css"><link rel="stylesheet" href="legal.css">')
    # header: the site header, then the legal document bar
    m = re.search(r'<header class="top">.*?</header>', s, re.S)
    if m:
        nav = re.search(r'<nav class="topnav">(.*?)</nav>', m.group(0), re.S)
        links = nav.group(1) if nav else ''
        s = s[:m.start()] + header + s[m.end():]
    else:  # already branded: refresh the site header from index.html
        s = re.sub(r'<header class="site">.*?</header>', lambda _: header, s, count=1, flags=re.S)
    # footer: keep the legal contacts strip, add the site footer under it
    s = s.replace('<footer class="foot">', '<div class="foot">', 1)
    s = re.sub(r'(<div class="foot"><div class="wrap footin">.*?</div>)</footer>', r'\1</div>', s, count=1, flags=re.S)
    s = re.sub(r'<footer class="sitefoot">.*?</footer>', '', s, flags=re.S)
    s = re.sub(r'(<div class="foot"><div class="wrap footin">.*?</div></div>)', lambda m: m.group(1) + footer, s, count=1, flags=re.S)
    s = re.sub(r'<script>\(function\(\)\{var n=document\.getElementById\("nav"\).*?</script>\n?', '', s, flags=re.S)
    # no "On this page" chip row on the document pages
    s = re.sub(r'<nav class="toc[^"]*" aria-label="On this page">.*?</nav>\n?', '', s, flags=re.S)
    # no legal sub-bar under the site header (the breadcrumb, sidebar and footer link cover it)
    s = re.sub(r'<div class="legalbar">.*?</nav></div></div>', '', s, count=1, flags=re.S)
    s = s.replace('<p class="navg">Agreement</p>', '<p class="navg">Platform agreement</p>', 1)
    if 'id="burger"' in s:
        anchor = '<!-- vyant-consent:' if '<!-- vyant-consent:' in s else '</body>'
        s = s.replace(anchor, SCRIPT + '\n' + anchor, 1)
    if s != before:
        page.write_text(s, encoding="utf-8"); changed += 1
print(f"branded {changed} legal page(s)")

# then the Legal page, the site policy pages, their short addresses and the /policies redirect
import runpy
runpy.run_path(str(root / "legal-policies.py"))

# and the cookie banner on every page
runpy.run_path(str(root / "sync-consent.py"))

# stylesheet addresses carry a hash of their content: browsers keep the CSS for hours, and a new page must never
# load with an old copy of its styles
ver = {f: hashlib.sha256((legal / f).read_bytes()).hexdigest()[:10] for f in ("site.css", "legal.css")}
n = 0
for page in [*legal.glob("*.html"), *(root / d / "index.html" for d in ("privacy", "terms", "cookies", "licenses"))]:
    s = page.read_text(encoding="utf-8")
    new = re.sub(r'href="(site|legal)\.css(?:\?v=[0-9a-f]+)?"', lambda m: f'href="{m[1]}.css?v={ver[m[1] + ".css"]}"', s)
    if new != s:
        page.write_text(new, encoding="utf-8"); n += 1
print(f"stylesheet versions set on {n} page(s)")
