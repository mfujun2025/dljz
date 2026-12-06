#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代理记账.cn 静态化生成器（P2 内容优化版）
- 读取 tools/articles.json（含固化 slug，保证线上 URL 永不变化）
- 读取 tools/title_overrides.json（标题去模板化，不改变 slug）
- 读取 tools/topics.json（8 个主题聚类，建设专题页与内链网络）
- 输出：
  * index.html                    首页（专题导航 + 文章列表 + 摘要 + 分页）
  * topics/<slug>/index.html      8 个专题页（hub 页，聚合该主题全部文章）
  * news/page/N/index.html        分页归档页
  * articles/<slug>/index.html    98 个独立文章页（正文直接写入 HTML）
  * assets/site.css               外置样式（全站共享缓存）
  * assets/legacy-route.js        外置旧路由兼容脚本（defer，不阻塞渲染）
  * robots.txt / sitemap.xml
- 性能：内联 CSS/JS 抽离为外部可缓存资源，HTML 体积显著下降
"""
import json
import re
import html as html_mod
from pathlib import Path
from datetime import date

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / 'tools'
BASE = 'https://xn--mnq481gjhq0kb.cn'
SITE_NAME = '代理记账.cn'
GENERATED = date.today().isoformat()

articles = json.loads((TOOLS / 'articles.json').read_text(encoding='utf-8'))
overrides = json.loads((TOOLS / 'title_overrides.json').read_text(encoding='utf-8'))
topics_cfg = json.loads((TOOLS / 'topics.json').read_text(encoding='utf-8'))
TOPICS = topics_cfg['topics']
raw_css = (TOOLS / 'style.css').read_text(encoding='utf-8')
HEADER = (TOOLS / 'tpl_header.html').read_text(encoding='utf-8')
FOOTER = (TOOLS / 'tpl_footer.html').read_text(encoding='utf-8')
HERO = (TOOLS / 'tpl_hero.html').read_text(encoding='utf-8')
SERVICES = (TOOLS / 'tpl_services.html').read_text(encoding='utf-8')
ABOUT = (TOOLS / 'tpl_about.html').read_text(encoding='utf-8')

# 保守压缩 CSS：仅折叠空白，不改动任何规则（原文件已是紧凑格式）
STYLE = re.sub(r'\s{2,}', ' ', raw_css).strip()

# 资源版本号（内容哈希，便于 CDN 缓存刷新）
import hashlib
CSS_VER = hashlib.md5(STYLE.encode()).hexdigest()[:8]
CSS_HREF = f'/assets/site.css?v={CSS_VER}'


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

# ---------- 标题去模板化 + slug 固化 ----------
for a in articles:
    if str(a['id']) in overrides:
        a['title'] = overrides[str(a['id'])]
    # slug 已固化在数据源中，绝不从 title 重新计算，保证线上 URL 稳定
    assert 'slug' in a, f"article {a['id']} missing frozen slug"
    a['url'] = f'/articles/{a["slug"]}/'
    a['canonical'] = BASE + a['url']

articles = sorted(articles, key=lambda a: a['date'], reverse=True)
SLUG2ARTICLE = {a['slug']: a for a in articles}

# ---------- 主题聚类：每篇文章归属一个专题 ----------
TAG2TOPIC = {}
for t in TOPICS:
    for tag in t['tags']:
        TAG2TOPIC[tag] = t['slug']
TOPIC_BY_SLUG = {t['slug']: t for t in TOPICS}
for a in articles:
    a['topic'] = TAG2TOPIC.get(a['tag'], 'agency-bookkeeping')
for t in TOPICS:
    t['url'] = f'/topics/{t["slug"]}/'
    t['canonical'] = BASE + t['url']
    t['articles'] = [a for a in articles if a['topic'] == t['slug']]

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
<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"{svg_style}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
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


def topic_nav(current=None):
    """专题导航区：全站统一的内链枢纽"""
    items = []
    for t in TOPICS:
        active = ' aria-current="page"' if t['slug'] == current else ''
        items.append(
            f'<a class="topic-chip" href="{t["url"]}"{active}>'
            f'{esc(t["name"])} <span class="topic-count">{len(t["articles"])}</span></a>'
        )
    return f'''<nav class="topic-nav" aria-label="按主题浏览">
<h2 class="topic-nav-title">按主题浏览</h2>
<p class="topic-nav-subtitle">按业务场景整理的专题入口，直达同一主题下的全部文章</p>
<div class="topic-chips">{''.join(items)}</div>
</nav>'''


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
    items.append(f'<div class="pg-info">共 {len(ARCHIVE)} 篇资讯 · 第 {current} / {TOTAL_PAGES} 页</div>')
    return '\n'.join(items)


def jsonld(obj):
    return '<script type="application/ld+json">\n' + json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + '\n</script>'


def head(title, description, canonical, extra=''):
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="#1a2b4a">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{esc(canonical)}">
<link rel="preload" href="{CSS_HREF}" as="style">
<link rel="stylesheet" href="{CSS_HREF}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
{extra}
</head>
<body>
'''


def tail():
    return f'''
{FOOTER}
<script src="/assets/legacy-route.js" defer></script>
</body>
</html>
'''


def write_page(relpath, content):
    p = ROOT / relpath
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding='utf-8')
    return p


# ---------- 外部资源 ----------
# 专题导航等新增组件的样式追加到外置 CSS
extra_css = '''
.topic-nav{margin:0 auto 8px;max-width:1200px;padding:28px 24px 4px}
.topic-nav-title{font-size:22px;color:var(--navy);margin-bottom:8px}
.topic-nav-subtitle{font-size:13px;color:var(--text-light);margin-bottom:18px}
.topic-chips{display:flex;flex-wrap:wrap;gap:10px}
.topic-chip{display:inline-flex;align-items:center;gap:8px;padding:9px 16px;border:1px solid var(--border);border-radius:24px;background:var(--white);color:var(--text);font-size:14px;text-decoration:none;transition:all .2s}
.topic-chip:hover{border-color:var(--gold);color:var(--navy);box-shadow:0 4px 12px rgba(201,169,97,.15)}
.topic-chip[aria-current="page"]{background:var(--navy);color:#fff;border-color:var(--navy)}
.topic-count{font-size:12px;color:var(--text-muted);background:var(--cream);border-radius:10px;padding:1px 7px}
.topic-chip[aria-current="page"] .topic-count{background:rgba(255,255,255,.2);color:#fff}
.topic-hero{background:var(--cream);padding:44px 0 36px;border-bottom:1px solid var(--border)}
.topic-hero-inner{max-width:1200px;margin:0 auto;padding:0 24px}
.topic-hero h1{font-size:32px;color:var(--navy);margin-bottom:14px}
.topic-hero p{font-size:15px;color:var(--text-light);line-height:1.9;max-width:820px}
.topic-list{max-width:1200px;margin:0 auto;padding:12px 24px 40px}
.topic-item{padding:18px 0;border-bottom:1px solid var(--border)}
.topic-item a{font-size:17px;color:var(--navy);text-decoration:none;font-weight:600}
.topic-item a:hover{color:var(--gold)}
.topic-item p{font-size:13px;color:var(--text-light);line-height:1.8;margin:7px 0}
.topic-item .meta{font-size:12px;color:var(--text-muted)}
.topic-siblings{margin-top:32px;padding-top:20px;border-top:1px solid var(--border)}
.topic-siblings h2{font-size:18px;margin-bottom:14px;color:var(--navy)}
.breadcrumb{max-width:1200px;margin:0 auto;padding:20px 24px 0;font-size:13px;color:var(--text-muted)}
.breadcrumb a{color:var(--text-light);text-decoration:none}
.breadcrumb a:hover{color:var(--gold)}
.article-topic-box{margin:24px 0;padding:16px 20px;background:var(--cream);border-left:4px solid var(--gold);border-radius:4px;font-size:14px;color:var(--text-light)}
.article-topic-box a{color:var(--navy);font-weight:600;text-decoration:none}
.article-topic-box a:hover{color:var(--gold)}
'''
# STYLE 末尾的移动端媒体查询块未闭合，直接拼接会把 extra_css 吞进 @media(max-width:640px)，
# 导致专题导航、专题页、面包屑在桌面端完全失去样式。这里补上闭合括号并基于完整 CSS 计算版本号。
FULL_CSS = STYLE + '\n}\n' + extra_css
CSS_VER = hashlib.md5(FULL_CSS.encode()).hexdigest()[:8]
CSS_HREF = f'/assets/site.css?v={CSS_VER}'
write_page('assets/site.css', FULL_CSS)
route_map = json.dumps({str(a['id']): a['url'] for a in articles}, ensure_ascii=False, separators=(',', ':'))
write_page('assets/legacy-route.js',
           "// 旧哈希路由兼容：仅用于把历史收藏链接跳转到新的静态文章 URL，不再承载内容\n"
           "(function(){var m=location.hash.match(/^#\\/article\\/(\\d+)/);if(!m)return;"
           "var map=" + route_map + ";var u=map[parseInt(m[1],10)];if(u)location.replace(u);})();\n")

# ---------- 首页 ----------
home_ld = jsonld({
    '@context': 'https://schema.org', '@type': 'WebSite', 'name': SITE_NAME, 'url': BASE + '/',
    'description': '代理记账.cn提供最新代理记账资讯、财税政策解读、企业报税指南，专注为中小企业提供代理记账、工商注册、纳税申报、税务筹划等一站式企业财税服务。',
    'publisher': {'@type': 'Organization', 'name': SITE_NAME, 'url': BASE + '/'}
})
featured_html = '\n'.join(card(a, featured=True) for a in articles[:FEATURED_COUNT])
grid_html = '\n'.join(card(a) for a in ARCHIVE[:PER_PAGE])
home_body = f'''{HEADER}
<main id="home" class="article-home">
{HERO}
{topic_nav()}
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

# ---------- 专题页 ----------
for t in TOPICS:
    t_articles = t['articles']
    items_html = '\n'.join(
        f'''<div class="topic-item">
<a href="{a['url']}">{esc(a['title'])}</a>
<p>{esc(a['excerpt'])}</p>
<div class="meta">{esc(a['tag'])} · {esc(a['date'])} · {a['views']} 阅读</div>
</div>''' for a in t_articles
    )
    siblings = [x for x in TOPICS if x['slug'] != t['slug']]
    siblings_html = '\n'.join(
        f'<a class="topic-chip" href="{x["url"]}">{esc(x["name"])} <span class="topic-count">{len(x["articles"])}</span></a>'
        for x in siblings
    )
    t_title = f'{t["name"]} - 专题文章汇总 | {SITE_NAME}'
    ld = jsonld({
        '@context': 'https://schema.org', '@type': 'CollectionPage',
        'name': t['name'], 'description': t['description'], 'url': t['canonical'],
        'isPartOf': {'@type': 'WebSite', 'name': SITE_NAME, 'url': BASE + '/'},
        'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(t_articles),
                       'itemListElement': [
                           {'@type': 'ListItem', 'position': i + 1,
                            'name': a['title'], 'url': a['canonical']}
                           for i, a in enumerate(t_articles)
                       ]}
    })
    bc = jsonld({
        '@context': 'https://schema.org', '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': '首页', 'item': BASE + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': t['name'], 'item': t['canonical']}
        ]
    })
    body = f'''{HEADER}
<main class="article-home">
<nav class="breadcrumb" aria-label="面包屑"><a href="/">首页</a> › {esc(t['name'])}</nav>
<section class="topic-hero">
<div class="topic-hero-inner">
<h1>{esc(t['name'])}</h1>
<p>{esc(t['intro'])}</p>
<p style="margin-top:10px;font-size:13px;color:var(--text-muted)">本专题共 {len(t_articles)} 篇文章</p>
</div>
</section>
<div class="topic-list">
{items_html}
<div class="topic-siblings">
<h2>浏览其他专题</h2>
<div class="topic-chips">{siblings_html}</div>
</div>
</div>
</main>
'''
    write_page(f'topics/{t["slug"]}/index.html', head(t_title, t['description'], t['canonical'], ld + '\n' + bc) + body + tail())

# ---------- 分页归档页 ----------
for n in range(2, TOTAL_PAGES + 1):
    chunk = ARCHIVE[(n - 1) * PER_PAGE: n * PER_PAGE]
    grid = '\n'.join(card(a) for a in chunk)
    t = f'代理记账最新资讯 - 第{n}页 | {SITE_NAME}'
    d = f'{SITE_NAME}代理记账资讯归档第{n}页，收录最新财税政策解读、记账实务与税务合规文章。'
    canonical = BASE + page_url(n)
    ld = jsonld({
        '@context': 'https://schema.org', '@type': 'CollectionPage', 'name': t, 'url': canonical,
        'isPartOf': {'@type': 'WebSite', 'name': SITE_NAME, 'url': BASE + '/'}
    })
    body = f'''{HEADER}
<main class="article-home">
{topic_nav()}
<section class="section" id="news" style="padding-top: 24px;">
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
    topic = TOPIC_BY_SLUG[a['topic']]
    tags = [t.strip() for t in re.split(r'[、,，]', a['tag']) if t.strip()]
    tags_html = '\n'.join(f'<a href="{topic["url"]}" class="article-tag-link">{esc(t)}</a>' for t in tags)
    prev_a = articles[idx - 1] if idx > 0 else None
    next_a = articles[idx + 1] if idx < len(articles) - 1 else None
    nav_parts = []
    if prev_a:
        nav_parts.append(f'<a class="prev" href="{prev_a["url"]}">← 上一篇：{esc(prev_a["title"])}</a>')
    if next_a:
        nav_parts.append(f'<a class="next" href="{next_a["url"]}">下一篇：{esc(next_a["title"])} →</a>')
    nav_html = '<div class="article-nav">' + ('<span></span>' if not prev_a else '') + ''.join(nav_parts) + ('<span></span>' if not next_a else '') + '</div>'

    # 内链网络：优先同专题文章，补足到 6 篇
    same_topic = [x for x in topic['articles'] if x['id'] != a['id']][:6]
    if len(same_topic) < 6:
        same_topic += [x for x in articles if x['id'] != a['id'] and x not in same_topic][:6 - len(same_topic)]
    related_html = '\n'.join(
        f'<li><a href="{x["url"]}">{esc(x["title"])}</a> <span class="date">{esc(x["date"])}</span></li>'
        for x in same_topic
    )

    desc = a['excerpt'][:160]
    ld = jsonld({
        '@context': 'https://schema.org', '@type': 'Article',
        'headline': a['title'], 'description': desc, 'image': [],
        'datePublished': a['date'], 'dateModified': a['date'],
        'author': {'@type': 'Organization', 'name': '代理记账.cn编辑部', 'url': BASE + '/'},
        'publisher': {'@type': 'Organization', 'name': SITE_NAME, 'url': BASE + '/'},
        'mainEntityOfPage': {'@type': 'WebPage', '@id': a['canonical']},
        'articleSection': topic['name'], 'inLanguage': 'zh-CN'
    })
    breadcrumb_ld = jsonld({
        '@context': 'https://schema.org', '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': '首页', 'item': BASE + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': topic['name'], 'item': topic['canonical']},
            {'@type': 'ListItem', 'position': 3, 'name': a['title'], 'item': a['canonical']}
        ]
    })
    body = f'''{HEADER}
<nav class="breadcrumb" aria-label="面包屑"><a href="/">首页</a> › <a href="{topic['url']}">{esc(topic['name'])}</a> › 正文</nav>
<article class="article-page active">
<div class="container">
<div class="article-container">
<a class="article-back" href="{topic['url']}">← 返回「{esc(topic['name'])}」专题</a>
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
<div class="article-topic-box">本文属于「<a href="{topic['url']}">{esc(topic['name'])}</a>」专题，该专题共 {len(topic['articles'])} 篇相关文章，可<a href="{topic['url']}">查看全部 →</a></div>
{nav_html}
<div class="article-footer">
<div class="article-tags">{tags_html}</div>
<span style="font-size: 13px; color: var(--text-muted);">来源：{SITE_NAME}</span>
</div>
<section class="article-related" style="margin-top:32px;padding-top:24px;border-top:1px solid var(--border);">
<h2 style="font-size:20px;margin-bottom:16px;">「{esc(topic['name'])}」专题相关文章</h2>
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
for t in TOPICS:
    urls.append((t['canonical'], GENERATED, '0.7', 'weekly'))
for a in articles:
    urls.append((a['canonical'], a['date'], '0.8', 'weekly'))
xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for loc, lastmod, pri, freq in urls:
    xml.append('  <url>')
    xml.append(f'    <loc>{esc(loc)}</loc>')
    xml.append(f'    <lastmod>{lastmod}</lastmod>')
    xml.append(f'    <changefreq>{freq}</changefreq>')
    xml.append(f'    <priority>{pri}</priority>')
    xml.append('  </url>')
xml.append('</urlset>')
write_page('sitemap.xml', '\n'.join(xml) + '\n')

print(f'OK: {len(articles)} articles, {len(TOPICS)} topics, {TOTAL_PAGES-1} archive pages, homepage, assets, robots.txt, sitemap.xml')
print(f'sitemap URLs: {len(urls)}')
print(f'CSS external: {CSS_HREF} ({len(STYLE)+len(extra_css)} bytes, shared cache)')
