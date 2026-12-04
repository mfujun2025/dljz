#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代理记账.cn 静态化生成器
- 读取 tools/articles.json（由 extract_articles.js 从原 index.html 提取）
- 输出：
  * index.html                  首页（文章列表 + 摘要 + 分页，真实 <a href>）
  * news/page/N/index.html      分页归档页
  * articles/<slug>/index.html  98 个独立文章页（正文直接写入 HTML）
  * robots.txt / sitemap.xml
- 原哈希路由只保留为「旧链接跳转增强」，不再承载内容
"""
import json
import re
import html as html_mod
from pathlib import Path
from datetime import date

from pypinyin import lazy_pinyin, Style

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / 'tools'
BASE = 'https://xn--mnq481gjhq0kb.cn'
SITE_NAME = '代理记账.cn'
GENERATED = date.today().isoformat()

articles = json.loads((TOOLS / 'articles.json').read_text(encoding='utf-8'))
articles = sorted(articles, key=lambda a: a['date'], reverse=True)
STYLE = (TOOLS / 'style.css').read_text(encoding='utf-8')
HEADER = (TOOLS / 'tpl_header.html').read_text(encoding='utf-8')
FOOTER = (TOOLS / 'tpl_footer.html').read_text(encoding='utf-8')
HERO = (TOOLS / 'tpl_hero.html').read_text(encoding='utf-8')
SERVICES = (TOOLS / 'tpl_services.html').read_text(encoding='utf-8')
ABOUT = (TOOLS / 'tpl_about.html').read_text(encoding='utf-8')


def esc(s):
    return html_mod.escape(str(s), quote=True)


def real_links(fragment):
    """把原模板里的 hash 链接改成真实 URL，去掉 onclick（锚点除外）"""
    f = fragment
    f = f.replace('href="#/"', 'href="/"')
    f = f.replace('href="#news"', 'href="/#news"')
    f = f.replace('href="#services"', 'href="/#services"')
    f = f.replace('href="#about"', 'href="/#about"')
    f = re.sub(r'\s+onclick="(?:goHome\(\)|ensureHome\(\)|navTo\([^)]*\))"', '', f)
    return f


HEADER = real_links(HEADER)
FOOTER = real_links(FOOTER)


def slugify(a):
    """语义化 URL：标题拼音 + 文章 ID 保证唯一稳定"""
    py = lazy_pinyin(a['title'], style=Style.NORMAL)
    raw = ''.join(py)
    raw = re.sub(r'[^a-z0-9]+', '-', raw.lower()).strip('-')
    raw = '-'.join(raw.split('-')[:10])
    if len(raw) > 60:
        raw = raw[:60].rstrip('-')
    return f'{raw}-{a["id"]}' if raw else f'article-{a["id"]}'


for a in articles:
    a['slug'] = slugify(a)
    a['url'] = f'/articles/{a["slug"]}/'
    a['canonical'] = BASE + a['url']

SLUG2ARTICLE = {a['slug']: a for a in articles}

FEATURED_COUNT = 3
PER_PAGE = 12
ARCHIVE = articles[FEATURED_COUNT:]
TOTAL_PAGES = max(1, (len(ARCHIVE) + PER_PAGE - 1) // PER_PAGE)


def page_url(n):
    return '/' if n == 1 else f'/news/page/{n}/'


def card(a, featured=False):
    cls = 'news-card news-card-featured' if featured else 'news-card'
    extra = '' if featured else ' style="height: 160px;"'
    icon_style = '' if featured else ' style="width: 48px; height: 48px;"'
    svg_style = '' if featured else ' style="width: 24px; height: 24px;"'
    title_style = '' if featured else ' style="font-size: 16px;"'
    excerpt_style = '' if featured else ' style="-webkit-line-clamp: 2; font-size: 13px;"'
    return f'''<a class="{cls}" href="{a['url']}" title="{esc(a['title'])}">
<div class="news-card-image"{extra}>
<div class="news-card-icon"{icon_style}>
<svg viewBox="0 0 24 24"{svg_style}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
</div>
</div>
<div class="news-card-body">
<span class="news-card-tag">{esc(a['tag'])}</span>
<h3 class="news-card-title"{title_style}>{esc(a['title'])}</h3>
<p class="news-card-excerpt"{excerpt_style}>{esc(a['excerpt'])}</p>
<div class="news-card-meta">
<span class="date">{esc(a['date'])}</span>
<span class="views">{a['views']} 阅读</span>
</div>
</div>
</a>'''


def pagination(current):
    items = []
    if current > 1:
        items.append(f'<a class="pg-btn" href="{page_url(current-1)}">上一页</a>')
    else:
        items.append('<button class="pg-btn" disabled>上一页</button>')
    for n in range(1, TOTAL_PAGES + 1):
        if n == current:
            items.append(f'<span class="pg-btn active" aria-current="page">{n}</span>')
        else:
            items.append(f'<a class="pg-btn" href="{page_url(n)}" aria-label="第 {n} 页">{n}</a>')
    if current < TOTAL_PAGES:
        items.append(f'<a class="pg-btn" href="{page_url(current+1)}">下一页</a>')
    else:
        items.append('<button class="pg-btn" disabled>下一页</button>')
    info = len(ARCHIVE)
    items.append(f'<div class="pg-info">共 {info} 篇资讯 · 第 {current} / {TOTAL_PAGES} 页</div>')
    return '\n'.join(items)


def jsonld(obj):
    return '<script type="application/ld+json">\n' + json.dumps(obj, ensure_ascii=False, indent=2) + '\n</script>'


def head(title, description, canonical, extra=''):
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<style>{STYLE}</style>
{extra}
</head>
<body>
'''


def tail():
    return f'''
{FOOTER}
<script>
// 旧哈希路由兼容：仅用于把历史收藏链接跳转到新的静态文章 URL，不再承载内容
(function(){{
  var m = location.hash.match(/^#\\/article\\/(\\d+)/);
  if (m) {{
    var id = parseInt(m[1], 10);
    var map = {json.dumps({str(a['id']): a['url'] for a in articles}, ensure_ascii=False)};
    if (map[id]) location.replace(map[id]);
  }}
}})();
</script>
</body>
</html>
'''


def write_page(relpath, content):
    p = ROOT / relpath
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding='utf-8')
    return p


# ---------- 首页 ----------
home_ld = jsonld({
    '@context': 'https://schema.org',
    '@type': 'WebSite',
    'name': SITE_NAME,
    'url': BASE + '/',
    'description': '代理记账.cn提供最新代理记账资讯、财税政策解读、企业报税指南，专注为中小企业提供代理记账、工商注册、纳税申报、税务筹划等一站式企业财税服务。',
    'publisher': {'@type': 'Organization', 'name': SITE_NAME, 'url': BASE + '/'}
})
featured_html = '\n'.join(card(a, featured=True) for a in articles[:FEATURED_COUNT])
grid_html = '\n'.join(card(a) for a in ARCHIVE[:PER_PAGE])
home_body = f'''{HEADER}
<main id="home" class="article-home">
{HERO}
<section class="section" id="news">
<div class="container">
<div class="section-header">
<div>
<h2 class="section-title">最新资讯</h2>
<div class="section-subtitle">每日更新代理记账与财税政策前沿动态</div>
</div>
<a href="{page_url(TOTAL_PAGES)}" class="section-more">查看全部 →</a>
</div>
<div class="news-featured" id="featured-news">
{featured_html}
</div>
<div class="news-grid" id="news-grid">
{grid_html}
</div>
<nav class="news-pagination" id="news-pagination" aria-label="资讯分页">
{pagination(1)}
</nav>
</div>
</section>
{SERVICES}
{ABOUT}
</main>
'''
home_desc = '代理记账.cn提供最新代理记账资讯、财税政策解读、企业报税指南，专注为中小企业提供代理记账、工商注册、纳税申报、税务筹划等一站式企业财税服务。'
write_page('index.html', head(f'{SITE_NAME} - 专业代理记账资讯与财税服务平台', home_desc, BASE + '/', home_ld) + home_body + tail())

# ---------- 分页归档页 ----------
for n in range(2, TOTAL_PAGES + 1):
    chunk = ARCHIVE[(n - 1) * PER_PAGE: n * PER_PAGE]
    grid = '\n'.join(card(a) for a in chunk)
    t = f'代理记账最新资讯 - 第{n}页 | {SITE_NAME}'
    d = f'{SITE_NAME}代理记账资讯归档第{n}页，收录最新财税政策解读、记账实务与税务合规文章。'
    canonical = BASE + page_url(n)
    ld = jsonld({
        '@context': 'https://schema.org',
        '@type': 'CollectionPage',
        'name': t,
        'url': canonical,
        'isPartOf': {'@type': 'WebSite', 'name': SITE_NAME, 'url': BASE + '/'}
    })
    body = f'''{HEADER}
<main class="article-home">
<section class="section" id="news" style="padding-top: 48px;">
<div class="container">
<div class="section-header">
<div>
<h1 class="section-title">代理记账最新资讯（第{n}页）</h1>
<div class="section-subtitle">每日更新代理记账与财税政策前沿动态</div>
</div>
<a href="/" class="section-more">返回首页 →</a>
</div>
<div class="news-grid" id="news-grid">
{grid}
</div>
<nav class="news-pagination" aria-label="资讯分页">
{pagination(n)}
</nav>
</div>
</section>
{SERVICES}
{ABOUT}
</main>
'''
    write_page(f'news/page/{n}/index.html', head(t, d, canonical, ld) + body + tail())

# ---------- 文章页 ----------
for idx, a in enumerate(articles):
    tags = [t.strip() for t in re.split(r'[、,，]', a['tag']) if t.strip()]
    tags_html = '\n'.join(f'<a href="/#news" class="article-tag-link">{esc(t)}</a>' for t in tags)
    prev_a = articles[idx - 1] if idx > 0 else None
    next_a = articles[idx + 1] if idx < len(articles) - 1 else None
    nav_parts = []
    if prev_a:
        nav_parts.append(f'<a class="prev" href="{prev_a["url"]}">← 上一篇：{esc(prev_a["title"])}</a>')
    if next_a:
        nav_parts.append(f'<a class="next" href="{next_a["url"]}">下一篇：{esc(next_a["title"])} →</a>')
    nav_html = '<div class="article-nav">' + ('<span></span>' if not prev_a else '') + ''.join(nav_parts) + ('<span></span>' if not next_a else '') + '</div>'

    related = [x for x in articles if x['id'] != a['id'] and x['tag'] == a['tag']][:4]
    if len(related) < 4:
        related += [x for x in articles if x['id'] != a['id'] and x not in related][:4 - len(related)]
    related_html = '\n'.join(
        f'<li><a href="{x["url"]}">{esc(x["title"])}</a> <span class="date">{esc(x["date"])}</span></li>'
        for x in related
    )

    desc = a['excerpt'][:160]
    ld = jsonld({
        '@context': 'https://schema.org',
        '@type': 'Article',
        'headline': a['title'],
        'description': desc,
        'image': [],
        'datePublished': a['date'],
        'dateModified': a['date'],
        'author': {'@type': 'Organization', 'name': '代理记账.cn编辑部', 'url': BASE + '/'},
        'publisher': {'@type': 'Organization', 'name': SITE_NAME, 'url': BASE + '/'},
        'mainEntityOfPage': {'@type': 'WebPage', '@id': a['canonical']},
        'articleSection': a['tag'],
        'inLanguage': 'zh-CN'
    })
    breadcrumb_ld = jsonld({
        '@context': 'https://schema.org',
        '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': '首页', 'item': BASE + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': '最新资讯', 'item': BASE + '/#news'},
            {'@type': 'ListItem', 'position': 3, 'name': a['title'], 'item': a['canonical']}
        ]
    })
    body = f'''{HEADER}
<article class="article-page active">
<div class="container">
<div class="article-container">
<a class="article-back" href="/#news">← 返回资讯列表</a>
<div id="article-content">
<div class="article-header">
<span class="article-tag">{esc(a['tag'])}</span>
<h1 class="article-title">{esc(a['title'])}</h1>
<div class="article-meta">
<span>代理记账.cn编辑部</span>
<span>{esc(a['date'])}</span>
<span>{a['views']} 阅读</span>
</div>
</div>
<div class="article-content">
{a['content']}
</div>
{nav_html}
<div class="article-footer">
<div class="article-tags">{tags_html}</div>
<span style="font-size: 13px; color: var(--text-muted);">来源：{SITE_NAME}</span>
</div>
<section class="article-related" style="margin-top:32px;padding-top:24px;border-top:1px solid var(--border);">
<h2 style="font-size:20px;margin-bottom:16px;">相关文章推荐</h2>
<ul style="list-style:none;padding:0;">
{related_html}
</ul>
</section>
</div>
</div>
</div>
</article>
'''
    write_page(f'articles/{a["slug"]}/index.html', head(f'{a["title"]} | {SITE_NAME}', desc, a['canonical'], ld + '\n' + breadcrumb_ld) + body + tail())

# ---------- robots.txt ----------
write_page('robots.txt', f'''User-agent: *
Allow: /

Sitemap: {BASE}/sitemap.xml
''')

# ---------- sitemap.xml ----------
urls = [(BASE + '/', GENERATED, '1.0', 'daily')]
for n in range(2, TOTAL_PAGES + 1):
    urls.append((BASE + page_url(n), GENERATED, '0.6', 'daily'))
for a in articles:
    urls.append((a['canonical'], a['date'], '0.8', 'weekly'))
xml = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for loc, lastmod, pri, freq in urls:
    xml.append('  <url>')
    xml.append(f'    <loc>{esc(loc)}</loc>')
    xml.append(f'    <lastmod>{lastmod}</lastmod>')
    xml.append(f'    <changefreq>{freq}</changefreq>')
    xml.append(f'    <priority>{pri}</priority>')
    xml.append('  </url>')
xml.append('</urlset>')
write_page('sitemap.xml', '\n'.join(xml) + '\n')

print(f'OK: {len(articles)} articles, {TOTAL_PAGES-1} archive pages, homepage, robots.txt, sitemap.xml')
print(f'URL sample: {articles[0]["url"]}')
