#!/usr/bin/env python3
"""Builds the blog from posts/*.md into blog/, plus rss.xml and sitemap.xml.

Usage: python3 tools/build_blog.py

A post is a markdown file in posts/. Name it YYYY-MM-DD-some-slug.md. The date
and slug come from the filename. A front matter block is optional:

    ---
    title: Post title
    description: One sentence for search results and link previews.
    ---

Without front matter, the title is the first "# Heading" and the description is
the first paragraph. Pasting a post from HeyCatch straight into a new .md file
is enough.
"""
import datetime, glob, html, json, os, re, subprocess

SOCIAL = ['https://www.instagram.com/getprosody/', 'https://www.tiktok.com/@getprosody', 'https://x.com/getprosody', 'https://www.youtube.com/@getprosody']
SAME_AS = SOCIAL + ['https://apps.apple.com/us/app/prosody-speak-with-confidence/id6806432482']
AUTHOR = {'name': 'Lucas Whittle', 'slug': 'lucas-whittle', 'job': 'Developer, Prosody',
          'short': 'Lucas Whittle is a high school student and the developer of Prosody, an iPhone app for practicing conversations out loud.',
          'bio': ["Hi, I'm Lucas Whittle. I'm a high school student, and I'm building Prosody, an iPhone app for practicing conversations out loud.",
                  'I started it because I struggle with the same problem the app is made for: feeling nervous and unprepared when a conversation matters. I realized other people could benefit from a tool like it too.',
                  "This blog collects practical advice for the same kinds of conversations, from first dates and interviews to hard talks. If you try Prosody, I'd love to hear what works for you and what doesn't."]}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://www.getprosody.com'
APP = 'https://apps.apple.com/us/app/prosody-speak-with-confidence/id6806432482'
KEY = 'hck_pk_M0jviB5mfKpnyQaExUgstf2dN0yoAArJ'
esc = html.escape


def img_dims(src):
    """Intrinsic width and height of a local image, or None (remote images and unknown formats)."""
    if not src.startswith('/'):
        return None
    path = os.path.join(ROOT, src.lstrip('/'))
    try:
        if path.endswith('.svg'):
            svg = open(path, encoding='utf-8').read(2000)
            w = re.search(r'\swidth="(\d+(?:\.\d+)?)"', svg)
            h = re.search(r'\sheight="(\d+(?:\.\d+)?)"', svg)
            if w and h:
                return int(float(w.group(1))), int(float(h.group(1)))
            vb = re.search(r'viewBox="[\d.\s-]+?\s([\d.]+)\s([\d.]+)"', svg)
            return (int(float(vb.group(1))), int(float(vb.group(2)))) if vb else None
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except (OSError, ImportError):
        return None


def inline(t):
    t = esc(t, quote=False)
    keep = []
    def hold(m):
        keep.append(m.group(0)); return '\x00%d\x00' % (len(keep) - 1)
    t = re.sub(r'`([^`]+)`', lambda m: hold(re.match(r'(.*)', '<code>%s</code>' % m.group(1))), t)
    t = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', lambda m: hold(re.match(r'(.*)', '<img src="%s" alt="%s"%s loading="lazy">' % (m.group(2), m.group(1), ' width="%d" height="%d"' % img_dims(m.group(2)) if img_dims(m.group(2)) else ''))), t)
    t = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', lambda m: hold(re.match(r'(.*)', '<a href="%s">%s</a>' % (m.group(2), m.group(1)))), t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', t)
    t = re.sub(r'(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])', r'<em>\1</em>', t)
    return re.sub(r'\x00(\d+)\x00', lambda m: keep[int(m.group(1))], t)


def md_to_html(md):
    out, para, lst, tbl = [], [], None, []
    def flush_p():
        if para:
            out.append('<p>%s</p>' % inline(' '.join(s.strip() for s in para)))
            para.clear()
    def flush_l():
        nonlocal lst
        if lst:
            out.append('<%s>%s</%s>' % (lst[0], ''.join('<li>%s</li>' % inline(i) for i in lst[1]), lst[0]))
            lst = None
    def flush_t():
        if tbl:
            rows = [[c.strip() for c in r.strip().strip('|').split('|')] for r in tbl if not re.match(r'^\|?\s*:?-{2,}', r.strip().lstrip('|').strip() or '-')]
            head, body = rows[0], rows[1:]
            out.append('<div class="tbl"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
                ''.join('<th>%s</th>' % inline(c) for c in head),
                ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % inline(c) for c in r) for r in body)))
            tbl.clear()
    for line in md.split('\n'):
        s = line.strip()
        m = re.match(r'^(#{1,6})\s+(.*)$', s)
        if s.startswith('|'):
            flush_p(); flush_l(); tbl.append(s); continue
        flush_t()
        if not s:
            flush_p(); flush_l()
        elif m:
            flush_p(); flush_l()
            level = max(2, len(m.group(1)))
            out.append('<h%d>%s</h%d>' % (level, inline(m.group(2)), level))
        elif re.match(r'^(-{3,}|\*{3,})$', s):
            flush_p(); flush_l(); out.append('<hr>')
        elif s.startswith('>'):
            flush_p(); flush_l(); out.append('<blockquote><p>%s</p></blockquote>' % inline(s.lstrip('> ')))
        elif re.match(r'^[-*+]\s+', s):
            flush_p()
            if not lst or lst[0] != 'ul': flush_l(); lst = ('ul', [])
            lst[1].append(re.sub(r'^[-*+]\s+', '', s))
        elif re.match(r'^\d+[.)]\s+', s):
            flush_p()
            if not lst or lst[0] != 'ol': flush_l(); lst = ('ol', [])
            lst[1].append(re.sub(r'^\d+[.)]\s+', '', s))
        else:
            flush_l(); para.append(s)
    flush_p(); flush_l(); flush_t()
    return '\n'.join(out)


def lastmod(path):
    """Real last-modified date: the file's last git commit, or today if it has uncommitted changes."""
    rel = os.path.relpath(path, ROOT)
    try:
        dirty = subprocess.run(['git', 'status', '--porcelain', '--', rel], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        if dirty:
            return datetime.date.today().isoformat()
        d = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', rel], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        if d:
            return d
    except OSError:
        pass
    return datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat()


def org_ld():
    return {"@context": "https://schema.org", "@type": "Organization", "name": "Prosody", "url": SITE + "/", "logo": SITE + "/logo.png", "email": "help@getprosody.com", "sameAs": SAME_AS}


def person_ld():
    return {"@type": "Person", "@id": SITE + "/author/%s#person" % AUTHOR['slug'], "name": AUTHOR['name'], "url": SITE + "/author/" + AUTHOR['slug'],
            "jobTitle": AUTHOR['job'], "image": SITE + "/img/lucas-whittle.webp", "description": AUTHOR['short'], "sameAs": SOCIAL, "worksFor": {"@type": "Organization", "name": "Prosody", "url": SITE + "/"}}


def ld_tag(obj):
    return '  <script type="application/ld+json">%s</script>\n' % json.dumps(obj, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')


def webpage_ld(title, url, image):
    return {"@context": "https://schema.org", "@type": "WebPage", "headline": title, "url": url, "mainEntityOfPage": url, "image": image}


def sync_webpage_ld(file, image):
    """Keeps a hand-written page's WebPage JSON-LD in step with its own <title> and canonical URL."""
    path = os.path.join(ROOT, file)
    t = open(path, encoding='utf-8').read()
    title = html.unescape(re.search(r'<title>(.*?)</title>', t, re.S).group(1)).strip()
    url = re.search(r'<link rel="canonical" href="([^"]+)"', t).group(1)
    block = '<!--WEBPAGE_LD-->\n' + ld_tag(webpage_ld(title, url, image)) + '  <!--/WEBPAGE_LD-->'
    if '<!--WEBPAGE_LD-->' in t:
        t2 = re.sub(r'<!--WEBPAGE_LD-->.*?<!--/WEBPAGE_LD-->', lambda m: block, t, flags=re.S)
    else:
        t2 = t.replace('</head>', '  ' + block + '\n</head>', 1)
    if t2 != t:
        open(path, 'w', encoding='utf-8').write(t2)


def check(label, title, desc):
    if not 30 <= len(title) <= 60:
        print('WARN %s: title is %d chars (aim for 30-60): %s' % (label, len(title), title))
    if not 110 <= len(desc) <= 160:
        print('WARN %s: description is %d chars (aim for 110-160)' % (label, len(desc)))


def plain(t):
    t = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', t)
    return re.sub(r'[*_`#>]', '', t).strip()


def load_post(path):
    name = os.path.basename(path)[:-3]
    m = re.match(r'^(\d{4}-\d{2}-\d{2})-(.+)$', name)
    if not m:
        raise SystemExit('Name posts YYYY-MM-DD-slug.md, got: ' + name)
    date, slug = m.groups()
    raw = open(path, encoding='utf-8').read().replace('\r\n', '\n')
    meta = {}
    fm = re.match(r'^---\n(.*?)\n---\n', raw, re.S)
    if fm:
        for l in fm.group(1).split('\n'):
            if ':' in l:
                k, v = l.split(':', 1); meta[k.strip()] = v.strip().strip('"\'')
        raw = raw[fm.end():]
    raw = raw.strip()
    h1 = re.match(r'^#\s+(.*)\n', raw + '\n')
    title = meta.get('title') or (h1.group(1).strip() if h1 else slug.replace('-', ' ').title())
    if h1:
        raw = raw[h1.end():].strip()
    first = next((b for b in re.split(r'\n\s*\n', raw) if b.strip() and not b.lstrip().startswith(('#', '-', '*', '>', '!'))), '')
    desc = meta.get('description') or re.sub(r'\s+', ' ', plain(first))[:155].rstrip()
    return dict(slug=slug, date=meta.get('date', date), title=title, seo=meta.get('seo_title', title), tags=[t.strip().lower() for t in meta.get('tags', '').split(',') if t.strip()], desc=desc, body=md_to_html(raw), raw=raw, mod=max(meta.get('date', date), lastmod(path)))


CSS = '''
:root{--paper:#F5F9FD;--ink:#0E1520;--ink-2:#37455A;--ink-3:#66748A;--verm:#E4572E;--line:#D3E2F2;--display:"Lilita One",system-ui,sans-serif;--sans:"DM Sans",system-ui,sans-serif}
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{font-family:var(--sans);background:var(--paper);color:var(--ink);line-height:1.65;-webkit-font-smoothing:antialiased}
a{color:inherit}
:focus-visible{outline:2px solid var(--verm);outline-offset:3px}
.bar{background:var(--ink);color:#fff}
.bar-in{max-width:60rem;margin:0 auto;padding:0.9rem 1.25rem;display:flex;align-items:center;justify-content:space-between;gap:1rem}
.logo{display:flex;align-items:center;gap:0.55rem;text-decoration:none;font-family:var(--display);text-transform:uppercase;font-size:1.3rem;letter-spacing:0.02em}
.logo img{width:32px;height:32px;border-radius:9px}
.bar nav{display:flex;align-items:center;gap:1.1rem}
.bar nav a{text-decoration:none;font-size:0.95rem;color:rgba(255,255,255,0.8)}
.bar a.dl{background:#fff;color:var(--ink);font-weight:600;font-size:0.9rem;padding:0.6rem 1rem;border-radius:999px}
main{max-width:42rem;margin:0 auto;padding:3rem 1.25rem 4rem}
.crumb,.meta{font-size:0.9rem;color:var(--ink-3)}
.crumb a{color:var(--ink-3)}
h1{font-family:var(--display);font-weight:400;text-transform:uppercase;font-size:clamp(2rem,6vw,3.2rem);line-height:1.06;letter-spacing:0.01em;margin-top:0.75rem;text-wrap:balance}
.meta{margin-top:0.75rem}
.author-photo{float:right;width:9.5rem;height:auto;margin:0 0 1rem 1.5rem;border-radius:18px}@media(max-width:560px){.author-photo{float:none;display:block;margin:0 0 1rem}}
.post>p:first-of-type{margin-top:1.25rem;font-size:1.2rem;color:var(--ink-2)}
h2{font-family:var(--display);font-weight:400;text-transform:uppercase;font-size:1.45rem;line-height:1.15;letter-spacing:0.02em;margin-top:2.25rem}
h3{font-family:var(--display);font-weight:400;font-size:1.2rem;margin-top:1.75rem}
p{margin-top:0.6rem;color:var(--ink-2);font-size:1.0625rem}
ul,ol{margin:0.6rem 0 0 1.4rem;color:var(--ink-2);font-size:1.0625rem}
li{margin-top:0.3rem}
blockquote{margin-top:1.2rem;padding-left:1rem;border-left:4px solid var(--verm)}
table{width:100%;border-collapse:collapse;margin-top:1.2rem;font-size:1rem}
.tbl{overflow-x:auto}
th,td{text-align:left;padding:0.6rem 0.8rem;border-bottom:1px solid var(--line);color:var(--ink-2)}
th{font-weight:600;color:var(--ink)}
hr{border:0;border-top:1px solid var(--line);margin-top:2rem}
img{max-width:100%;height:auto;border-radius:16px;margin-top:1rem}
code{background:#E4F0FB;padding:0.1rem 0.35rem;border-radius:6px;font-size:0.95em}
.post a{color:var(--verm)}
.post a.btn,.btn{display:inline-block;margin-top:1.2rem;background:var(--ink);color:#fff;text-decoration:none;font-weight:600;padding:0.9rem 1.4rem;border-radius:999px}
.related{margin-top:3rem;padding-top:1.5rem;border-top:1px solid var(--line)}
.related h2{margin-top:0;font-size:1.2rem}
.related ul{list-style:none;margin:0.8rem 0 0;display:grid;gap:0.6rem}
.related li{margin:0}
.related a{color:var(--ink);font-weight:600;text-underline-offset:3px}
.related p{margin-top:0.6rem}
.try{margin-top:3rem;padding:1.6rem;border-radius:28px;background:#fff;border:1px solid var(--line);box-shadow:0 14px 34px rgba(30,90,190,0.12)}
.try h2{margin-top:0}
.list{margin-top:2rem;display:grid;gap:1rem}
.list a{display:block;text-decoration:none;padding:1.2rem 1.4rem;border-radius:24px;background:#fff;border:1px solid var(--line);box-shadow:0 10px 24px rgba(30,90,190,0.08)}
.list strong{display:block;font-family:var(--display);font-weight:400;text-transform:uppercase;font-size:1.3rem;letter-spacing:0.02em}
.list span{display:block;color:var(--ink-3);font-size:1rem}
.list time{display:block;color:var(--ink-3);font-size:0.85rem;margin-bottom:0.2rem}
footer{max-width:42rem;margin:0 auto;padding:0 1.25rem 3rem;color:var(--ink-3);font-size:0.9375rem}
footer a{color:var(--ink-3)}
'''

HEAD = '''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <meta name="description" content="{desc}">
  <link rel="canonical" href="{site}{path}">
  <link rel="alternate" type="application/rss+xml" title="Prosody blog" href="/blog/rss.xml">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{desc}">
  <meta property="og:type" content="{ogtype}">
  <meta property="og:url" content="{site}{path}">
  <meta property="og:image" content="{site}/screenshots/conversation-web.jpg">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="theme-color" content="#0E1520">
  <link rel="icon" type="image/png" href="/favicon-64.png?v=2">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600&family=Lilita+One&display=swap" rel="stylesheet">
{extra}  <style>{css}</style>
  <script type="module">
    import {{ analytics }} from 'https://esm.sh/@heycatch/sdk@0.8.5';

    analytics.init({{
      projectKey: '{key}',
      site: 'landing',
      requestBatching: false,
      install: {{ framework: 'web', agent: 'claude-code' }},
    }});
  </script>
</head>
<body>
<header class="bar"><div class="bar-in"><a class="logo" href="/"><img src="/logo-96.png" alt="Prosody logo, a smiling orange face" width="32" height="32">Prosody</a><nav><a href="/blog/">Blog</a><a class="dl" href="{app}">Download</a></nav></div></header>
'''
FOOT = '''<footer><a href="/">Home</a> &middot; <a href="/blog/">Blog</a> &middot; <a href="/blog/rss.xml">RSS</a> &middot; <a href="/privacy">Privacy</a> &middot; <a href="/terms">Terms</a> &middot; <a href="mailto:help@getprosody.com">help@getprosody.com</a></footer>
</body>
</html>
'''


def page(title, desc, path, body, ogtype='website', extra=''):
    return HEAD.format(title=esc(title), desc=esc(desc), site=SITE, path=path, ogtype=ogtype, extra=extra, css=CSS, key=KEY, app=APP) + body + FOOT


def nice(d):
    return datetime.date.fromisoformat(d).strftime('%B %-d, %Y')


def main():
    posts = [load_post(p) for p in glob.glob(os.path.join(ROOT, 'posts', '*.md'))]
    posts.sort(key=lambda p: (p['date'], p['slug']), reverse=True)
    out = os.path.join(ROOT, 'blog')
    os.makedirs(out, exist_ok=True)
    for f in glob.glob(os.path.join(out, '*.html')):
        os.remove(f)
    for p in posts:
        path = '/blog/%s' % p['slug']
        cta = '' if 'apps.apple.com' in p['raw'] else '<section class="try"><h2>Practice it out loud</h2><p>Reading about a conversation helps. Saying it out loud to someone who talks back helps more. Prosody lets you rehearse it, then shows you how it went.</p><a class="btn" href="%s">Download Prosody for iPhone</a></section>\n' % APP
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": p['title'], "description": p['desc'], "datePublished": p['date'], "dateModified": p['mod'],
              "mainEntityOfPage": SITE + path, "author": person_ld(),
              "publisher": {"@type": "Organization", "name": "Prosody", "logo": {"@type": "ImageObject", "url": SITE + "/logo.png"}, "sameAs": SAME_AS}}
        crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Blog", "item": SITE + "/blog/"},
            {"@type": "ListItem", "position": 3, "name": p['title'], "item": SITE + path}]}
        extra = ld_tag(ld) + ld_tag(crumbs)
        check(p['slug'], p['seo'] + ' | Prosody', p['desc'])
        sources = set(re.findall(r'href="(https?://(?!(?:www\\.)?(?:getprosody\\.com|apps\\.apple\\.com))[^"]+)"', p['body']))
        if len(sources) < 2:
            print('WARN %s: only %d external source link(s) (cite at least 2 primary sources, and check they resolve)' % (p['slug'], len(sources)))
        if '<img' not in p['body']:
            print('WARN %s: no image or diagram in the post (add one with meaningful alt text)' % p['slug'])
        first_p = re.search(r'<p>(.*?)</p>', p['body'], re.S)
        words = len(re.sub(r'<[^>]+>', '', first_p.group(1)).split()) if first_p else 0
        if not 40 <= words <= 60:
            print('WARN %s: opening paragraph is %d words (aim for a direct 40-60 word answer first)' % (p['slug'], words))
        others = sorted([q for q in posts if q is not p], key=lambda q: (len(set(q['tags']) & set(p['tags'])), q['date']), reverse=True)[:3]
        if others:
            related = '<aside class="related" aria-label="Related">\n<h2>Related</h2>\n<ul>\n%s</ul>\n</aside>\n' % ''.join('<li><a href="/blog/%s">%s</a></li>\n' % (q['slug'], esc(q['title'])) for q in others)
        else:
            related = '<aside class="related" aria-label="Related">\n<h2>More from the blog</h2>\n<p><a href="/blog/">Browse every post on the Prosody blog</a></p>\n</aside>\n'
        body = '<main>\n<p class="crumb"><a href="/">Home</a> &rsaquo; <a href="/blog/">Blog</a></p>\n<h1>%s</h1>\n<p class="meta">By <a href="/author/%s">%s</a> &middot; <time datetime="%s">%s</time></p>\n<article class="post">\n%s\n%s</article>\n%s</main>\n' % (esc(p['title']), AUTHOR['slug'], esc(AUTHOR['name']), p['date'], nice(p['date']), p['body'], cta, related)
        open(os.path.join(out, p['slug'] + '.html'), 'w', encoding='utf-8').write(page(p['seo'] + ' | Prosody', p['desc'], path, body, 'article', extra))
    items = ''.join('<a href="/blog/%s"><time datetime="%s">%s</time><strong>%s</strong><span>%s</span></a>\n' % (p['slug'], p['date'], nice(p['date']), esc(p['title']), esc(p['desc'])) for p in posts)
    idx = '<main>\n<h1>The Prosody blog</h1>\n<p class="meta" style="font-size:1.15rem;color:var(--ink-2)">The Prosody blog is practical advice for the conversations that make you nervous. Each post ends with a way to rehearse it out loud.</p>\n<div class="list">\n%s</div>\n</main>\n' % items
    IDX_TITLE = 'Prosody Blog: Tips for Hard Conversations'
    IDX_DESC = 'Practical advice for first dates, interviews, asking someone out, hard talks and apologies, each with a way to rehearse it out loud.'
    check('blog index', IDX_TITLE, IDX_DESC)
    idx_ld = {"@context": "https://schema.org", "@type": "Blog", "name": "The Prosody blog", "url": SITE + "/blog/", "description": IDX_DESC, "publisher": {"@type": "Organization", "name": "Prosody", "url": SITE + "/", "sameAs": SAME_AS}}
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(page(IDX_TITLE, IDX_DESC, '/blog/', idx, 'website', ld_tag(webpage_ld(IDX_TITLE, SITE + '/blog/', SITE + '/logo.png')) + ld_tag(idx_ld)))
    strip = ''.join('<a class="bs-card rv" href="/blog/%s"><time datetime="%s">%s</time><strong>%s</strong><span>%s</span></a>\n' % (p['slug'], p['date'], nice(p['date']), esc(p['title']), esc(p['desc'])) for p in posts[:3])
    home = os.path.join(ROOT, 'index.html')
    h = open(home, encoding='utf-8').read()
    h2 = re.sub(r'<!--BLOG_LATEST-->.*?<!--/BLOG_LATEST-->', lambda m: '<!--BLOG_LATEST-->\n%s<!--/BLOG_LATEST-->' % ('<section class="blogstrip" id="from-the-blog">\n  <div class="wrap">\n    <h2 class="rv">From the <em>blog.</em></h2>\n    <div class="bs-list">\n%s    </div>\n    <p class="bs-all rv"><a href="/blog/">See all posts</a></p>\n  </div>\n</section>\n' % strip if posts else ''), h, flags=re.S)
    if h2 != h:
        open(home, 'w', encoding='utf-8').write(h2)
    rfc = lambda d: datetime.date.fromisoformat(d).strftime('%a, %d %b %Y 00:00:00 GMT')
    rss = '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Prosody blog</title><link>%s/blog/</link><description>Practical advice for the conversations that make you nervous.</description><language>en-us</language>\n' % SITE
    for p in posts[:30]:
        rss += '<item><title>%s</title><link>%s/blog/%s</link><guid>%s/blog/%s</guid><pubDate>%s</pubDate><description>%s</description></item>\n' % (esc(p['title']), SITE, p['slug'], SITE, p['slug'], rfc(p['date']), esc(p['desc']))
    open(os.path.join(out, 'rss.xml'), 'w', encoding='utf-8').write(rss + '</channel></rss>\n')
    A_TITLE = '%s, Developer of Prosody' % AUTHOR['name']
    A_DESC = AUTHOR['short'] + ' Read his posts here.'
    check('author', A_TITLE + ' | Prosody', A_DESC)
    os.makedirs(os.path.join(ROOT, 'author'), exist_ok=True)
    a_url = SITE + '/author/' + AUTHOR['slug']
    names = {'instagram.com': 'Instagram', 'tiktok.com': 'TikTok', 'x.com': 'X', 'youtube.com': 'YouTube'}
    links = ''.join('<li><a href="%s" rel="me noopener">%s</a></li>\n' % (u, next(v for k, v in names.items() if k in u)) for u in SOCIAL)
    plist = ''.join('<a href="/blog/%s"><time datetime="%s">%s</time><strong>%s</strong><span>%s</span></a>\n' % (q['slug'], q['date'], nice(q['date']), esc(q['title']), esc(q['desc'])) for q in posts)
    a_body = ('<main>\n<p class="crumb"><a href="/">Home</a> &rsaquo; <a href="/blog/">Blog</a></p>\n<h1>%s</h1>\n<p class="meta">%s</p>\n<article class="post">\n<img class="author-photo" src="/img/lucas-whittle.webp" alt="Lucas Whittle" width="640" height="896">\n%s'
              '<h2>Find Prosody online</h2>\n<ul>\n%s</ul>\n<p>Questions or feedback: <a href="mailto:help@getprosody.com">help@getprosody.com</a>.</p>\n<h2>Posts by %s</h2>\n</article>\n<div class="list">\n%s</div>\n</main>\n') % (
        esc(AUTHOR['name']), esc(AUTHOR['job']), ''.join('<p>%s</p>\n' % esc(b) for b in AUTHOR['bio']), links, esc(AUTHOR['name']), plist)
    a_ld = {"@context": "https://schema.org", "@type": "ProfilePage", "url": a_url, "name": A_TITLE, "mainEntity": person_ld()}
    open(os.path.join(ROOT, 'author', AUTHOR['slug'] + '.html'), 'w', encoding='utf-8').write(
        page(A_TITLE + ' | Prosody', A_DESC, '/author/' + AUTHOR['slug'], a_body, 'profile', ld_tag(a_ld) + ld_tag(webpage_ld(A_TITLE + ' | Prosody', a_url, SITE + '/logo.png'))))
    newest = max([p['mod'] for p in posts] + [lastmod(os.path.join(out, 'index.html'))])
    entries = [('/', lastmod(os.path.join(ROOT, 'index.html'))), ('/blog/', newest)] + [('/blog/' + p['slug'], p['mod']) for p in posts] + [('/author/' + AUTHOR['slug'], lastmod(os.path.join(ROOT, 'author', AUTHOR['slug'] + '.html')))] + [
        ('/privacy', lastmod(os.path.join(ROOT, 'privacy.html'))), ('/terms', lastmod(os.path.join(ROOT, 'terms.html')))]
    open(os.path.join(ROOT, 'sitemap.xml'), 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join('  <url><loc>%s%s</loc><lastmod>%s</lastmod></url>\n' % (SITE, u, d) for u, d in entries) + '</urlset>\n')
    sync_webpage_ld('index.html', SITE + '/img/hills-2400.webp')
    sync_webpage_ld('privacy.html', SITE + '/logo.png')
    sync_webpage_ld('terms.html', SITE + '/logo.png')
    print('Built %d posts into blog/' % len(posts))


if __name__ == '__main__':
    main()
