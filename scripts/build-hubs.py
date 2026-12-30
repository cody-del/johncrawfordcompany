"""Generate static, crawlable product hubs from the approved public copy."""
from pathlib import Path
from html import escape
import json
import re

from sms_consent import sms_consent

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
PAGES = json.loads((ROOT / 'content/product-hubs.json').read_text())
IMAGES = json.loads((ROOT / 'content/product-images.json').read_text())
HOURS = json.loads((ROOT / 'content/business-hours.json').read_text())
BASE = 'https://www.johncrawfordcompany.com'
HOME = (DIST / 'index.html').read_text()
DIRECTIONS = 'https://www.google.com/maps/search/?api=1&query=John+Crawford+Company+22311+Ventura+Blvd+Woodland+Hills'
CONTENT_LINK_DESTINATIONS = ({page['slug'] for page in PAGES}
    | {page['slug'] for page in json.loads((ROOT / 'content/service-pages.json').read_text())}
    | {post['slug'] for post in json.loads((ROOT / 'content/blog-posts.json').read_text())}
    | {page['slug'] for page in json.loads((ROOT / 'content/location-pages.json').read_text())}
    | {'mailto:john@johncrawford.com'})


def e(value):
    return escape(str(value), quote=True)


def tag_id(value):
    return re.sub(r'[^a-z0-9]+', '-', value.lower()).strip('-')


def linked_text(text, links=()):
    spans = []
    for link in links:
        if link['href'].split('#', 1)[0] not in CONTENT_LINK_DESTINATIONS:
            raise ValueError(f'Unknown content link: {link["href"]}')
        match = re.search(r'(?<!\w)' + re.escape(link['text']) + r'(?!\w)', text)
        if not match:
            raise ValueError(f'Link text not found: {link["text"]}')
        spans.append((match.start(), match.end(), link))
    result, offset = [], 0
    for start, end, link in sorted(spans, key=lambda span: span[0]):
        if start < offset:
            raise ValueError('Overlapping product links')
        result += [e(text[offset:start]), f'<a href="{e(link["href"])}">{e(text[start:end])}</a>']
        offset = end
    return ''.join(result) + e(text[offset:])


def paragraphs(section):
    return '\n'.join('<p>' + linked_text(t, [link for link in section.get('links', [])
                                            if link.get('paragraph', 0) == i]) + '</p>'
                     for i, t in enumerate(section.get('paragraphs', [])))


def image(key, hero=False, caption=True):
    im = IMAGES[key]
    attrs = 'fetchpriority="high"' if hero else 'loading="lazy" decoding="async"'
    return (f'<figure class="hub-photo"><img src="{e(im["src"])}" alt="{e(im["alt"])}" '
            f'width="{im["width"]}" height="{im["height"]}" {attrs}>'
            + (f'<figcaption>{e(im["caption"])}</figcaption>' if caption else '') + '</figure>')


def decorative_accent(filename, css_class, width, height):
    return (f'<img class="{css_class}" src="/assets/accents/{filename}" alt="" '
            f'aria-hidden="true" width="{width}" height="{height}" loading="lazy" decoding="async">')


def partials(path):
    header = re.search(r'<header class="site-header">[\s\S]*?</header>', HOME).group()
    footer = re.search(r'<footer class="site-footer"[\s\S]*?</footer>', HOME).group()
    mobile = re.search(r'<div class="mobile-contact"[\s\S]*?</div>', HOME).group()
    out = []
    for text in (header, footer, mobile):
        text = text.replace('src="assets/', 'src="/assets/')
        text = text.replace('href="#top"', 'href="/"')
        for anchor in ['consultation', 'installation', 'repairs', 'upholstery', 'commercial', 'about']:
            text = text.replace(f'href="#{anchor}"', f'href="/#{anchor}"')
        text = text.replace('back to top', 'home')
        text = text.replace(f'href="{path}"', f'href="{path}" aria-current="page"')
        out.append(text)
    return out


def head(page, hero_key=None, accessibility=False):
    title = page['title_tag']
    desc = page['meta_description']
    path = page['slug']
    hub_css_version = 'sms-consent-1' if hero_key else 'hubs-sms-consent-1'
    body_class = 'interior-page accent-review-page' if page['name'] == 'Shades' else 'interior-page'
    og = IMAGES[hero_key]['src'] if hero_key else '/assets/showroom-illustration.svg'
    schema = [{
        '@context': 'https://schema.org', '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': BASE + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': page['name'], 'item': BASE + path}
        ]
    }, {
        '@context': 'https://schema.org', '@type': 'WebPage' if accessibility else 'CollectionPage',
        '@id': BASE + path + '#page', 'url': BASE + path, 'name': title,
        'description': desc, 'inLanguage': 'en-US',
        'about': {'@type': 'Thing', 'name': page['name']},
        'publisher': {'@type': 'HomeGoodsStore', '@id': 'https://www.johncrawfordcompany.com/#business',
                      'name': 'John Crawford Company', 'telephone': '+1-818-884-5464',
                      'email': 'john@johncrawford.com',
                      'address': {'@type': 'PostalAddress', 'streetAddress': '22311 Ventura Blvd #101',
                                  'addressLocality': 'Woodland Hills', 'addressRegion': 'CA',
                                  'postalCode': '91364', 'addressCountry': 'US'},
                      'openingHoursSpecification': [{'@type':'OpeningHoursSpecification',
                          'dayOfWeek': HOURS['days'],
                          'opens': HOURS['opens'], 'closes': HOURS['closes']}]}
    }]
    # FAQ markup repeats the questions the page shows (see faq()), nothing more.
    faqs = [q for section in page.get('sections', []) for q in section.get('faqs', [])]
    if faqs:
        schema.append({
            '@context': 'https://schema.org', '@type': 'FAQPage',
            'mainEntity': [{'@type': 'Question', 'name': q['question'],
                            'acceptedAnswer': {'@type': 'Answer', 'text': q['answer']}} for q in faqs]
        })
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <script type="text/javascript" charset="UTF-8" src="https://cdn.cookie-script.com/s/bb49fbb8483ced09e550fab9f04307c1.js"></script>
  <script async src="https://ob.esnbranding.com/i/812741747104d2a36e3927a603f46db5.js" class="ct_clicktrue"></script>
  <!-- Meta Pixel: CookieScript runs it only after the visitor allows Targeting cookies. --><script type="text/plain" data-cookiescript="accepted" data-cookiecategory="targeting">!function(f,b,e,v,n,t,s){{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)}};if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');fbq('dataProcessingOptions',['LDU'],0,0);fbq('init','4317054311941000');fbq('track','PageView');</script><!-- Google Analytics 4 (G-H1RC8T47T3): CookieScript runs it only after the visitor allows Performance cookies, and only on www.johncrawfordcompany.com so previews send nothing. --><script type="text/plain" data-cookiescript="accepted" data-cookiecategory="performance">if(location.hostname==='www.johncrawfordcompany.com'){{window.dataLayer=window.dataLayer||[];window.gtag=function(){{dataLayer.push(arguments);}};gtag('js',new Date());gtag('config','G-H1RC8T47T3');var ga=document.createElement('script');ga.async=true;ga.src='https://www.googletagmanager.com/gtag/js?id=G-H1RC8T47T3';document.head.appendChild(ga);}}</script>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(title)}</title>
  <meta name="description" content="{e(desc)}">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <meta name="theme-color" content="#FFFFFF">
  <link rel="canonical" href="{BASE}{path}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(desc)}">
  <meta property="og:url" content="{BASE}{path}">
  <meta property="og:image" content="{BASE}{og}">
  <meta property="og:image:alt" content="{e(IMAGES[hero_key]['alt']) if hero_key else 'Illustration of the John Crawford Company showroom'}">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" href="/favicon.ico?v=20261111" type="image/x-icon" sizes="16x16 32x32 48x48">
  <link rel="icon" href="/favicon-32x32.png?v=20261111" type="image/png" sizes="32x32">
  <link rel="icon" href="/favicon-48x48.png?v=20261111" type="image/png" sizes="48x48">
  <link rel="icon" href="/favicon-192x192.png?v=20261111" type="image/png" sizes="192x192">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png?v=20261111" sizes="180x180">
  <link rel="preload" href="/assets/brand-latin-1.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="/assets/brand-latin-0.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="/assets/fonts.css?v=fonts-2">
  <link rel="stylesheet" href="/styles.css?v=footer-blog-20261111">
  <link rel="stylesheet" href="/hubs.css?v={hub_css_version}">
  <script src="/app.js?v=header-contact-20261105" defer></script>
  <script type="application/ld+json">{json.dumps(schema, ensure_ascii=False).replace('<', chr(92)+'u003c')}</script>
</head>
<body class="{body_class}">
<noscript><iframe src="https://ob.esnbranding.com/ns/812741747104d2a36e3927a603f46db5.html?ch=" width="0" height="0" style="display:none"></iframe></noscript>
<a class="skip-link" href="#main">Skip to content</a>'''


def brand_line():
    return '''<div class="hub-brands" aria-label="Window treatment brands">
      <img src="/assets/hunter-douglas.svg" alt="Hunter Douglas" width="181" height="27">
      <span aria-hidden="true"></span><span class="alta-name">Alta</span>
    </div>'''


def hero(page, key):
    section = page['sections'][0]
    photo = IMAGES[key]
    return f'''<section class="hub-hero hub-hero--{tag_id(page['name'])}" aria-labelledby="page-heading">
      <figure class="hub-photo hub-hero-photo"><img src="{e(photo['src'])}" alt="{e(photo['alt'])}" width="{photo['width']}" height="{photo['height']}" fetchpriority="high" decoding="async"><figcaption>{e(photo['caption'])}</figcaption></figure>
      <div class="container hub-hero-grid">
        <div class="hub-hero-copy">
          <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><span aria-current="page">{e(page['name'])}</span></nav>
          <h1 id="page-heading">{e(section['title'])}</h1>
          {paragraphs(section)}
          <div class="hub-hero-actions"><a class="btn btn-primary" href="#contact">{e(section['cta'])}</a><a class="hub-phone" href="tel:+18188845464">(818) 884-5464</a></div>
          {brand_line()}
        </div>
      </div>
    </section>'''


def intro(section, page):
    body = paragraphs(section)
    if page['name'] == 'Shades':
        body += '<p>We also carry Alta shades if you\'d like to compare another option for your project.</p>'
    if page['name'] == 'Blinds':
        body += '<p>We carry Hunter Douglas and Alta blinds and can help you compare the choices for your windows.</p>'
    floral = decorative_accent('floral-corner-complete.png', 'hub-accent-floral', 1254, 1254)
    return f'''<section class="section hub-introduction hub-intro-consultation" aria-labelledby="introduction-heading">
      <div class="container hub-intro-grid">
        <div class="hub-prose hub-intro-copy"><h2 id="introduction-heading">{e(section['title'])}</h2>{body}{floral}</div>
        <form class="hub-consultation-form" data-lead-form="consultation" aria-label="Consultation request" aria-describedby="consultation-required consultation-notice" novalidate>
          <div class="hub-form-fields">
            <div class="hub-form-field"><label for="consultation-name">Full name</label><input id="consultation-name" name="name" type="text" autocomplete="name" maxlength="120" required></div>
            <div class="hub-form-field"><label for="consultation-phone">Phone number</label><input id="consultation-phone" name="phone" type="tel" autocomplete="tel" minlength="7" maxlength="30" required></div>
            <div class="hub-form-field"><label for="consultation-email">Email</label><input id="consultation-email" name="email" type="email" autocomplete="email" maxlength="254" required></div>
            <p class="hub-form-required" id="consultation-required">Name, phone and email are required.</p>
            {sms_consent('consultation')}
            <div class="lead-form-trap" aria-hidden="true"><label>Leave this field empty <input name="website" type="text" tabindex="-1" autocomplete="off"></label></div>
            <button class="btn btn-primary" type="submit" disabled>Request a consultation</button>
          </div>
          <p class="lead-form-status" role="status" tabindex="-1"></p>
          <p class="hub-form-notice" id="consultation-notice">We collect your name, phone number and email to respond to your project inquiry. <a href="/privacy/">Privacy Policy</a>.</p>
        </form>
      </div>
    </section>'''


def catalog(section, keys, mode):
    items = section.get('items', [])
    if not items:
        return ''
    anchors = ''.join(f'<a href="#{item.get("id", tag_id(item["title"]))}">{e(item["title"])}</a>' for item in items)
    body = paragraphs(section)
    cards = []
    for i, (item, key) in enumerate(zip(items, keys)):
        title_id = item.get('id', tag_id(item['title']))
        show_caption = mode == 'Shades'
        collections = item.get('collections', [])
        collection_list = ('<div class="collection-details"><p class="collection-list-label">Collections</p><ul class="collection-options">'
                           + ''.join(f'<li>{e(collection)}</li>' for collection in collections) + '</ul></div>') if collections else ''
        cards.append(f'''<article class="collection" id="{title_id}" aria-labelledby="{title_id}-heading">
          {image(key, caption=show_caption)}
          <h3 id="{title_id}-heading">{e(item['title'])}</h3><p>{linked_text(item['text'], item.get('links', []))}</p>{collection_list}
        </article>''')
    grid_class = 'collection-grid' if mode == 'Shutters' else 'collection-grid collection-grid--aligned'
    if mode == 'Shades':
        grid_class += ' collection-grid--with-details'
    if mode == 'Blinds':
        card_html = (f'<div class="{grid_class}">' + ''.join(cards[:4]) + '</div>'
                     '<h2 class="wide-opening-heading">For wide windows and sliding doors</h2>'
                     f'<div class="{grid_class}">' + ''.join(cards[4:]) + '</div>')
    else:
        card_html = f'<div class="{grid_class}">' + ''.join(cards) + '</div>'
    return f'''<section class="section {'linen ' if mode != 'Shutters' else ''}hub-collections" id="collections" aria-labelledby="collections-heading">
      <div class="container">
        <div class="hub-section-heading"><h2 id="collections-heading">{e(section['title'])}</h2>{body}</div>
        <nav class="collection-jump-links" aria-label="Browse collections">{anchors}</nav>
        {card_html}
      </div>
    </section>'''


def quote(section):
    if 'quote' not in section:
        return ''
    q = section['quote']
    return f'''<figure class="hub-customer-quote">
      <span class="review-stars" role="img" aria-label="Five stars"><span aria-hidden="true">★★★★★</span></span>
      <blockquote><p>{e(q['text'])}</p></blockquote><figcaption>{e(q['author'])}</figcaption>
    </figure>'''


def advice(sections, linen=False, section_id=None):
    blocks = []
    for sec in sections:
        sid = sec.get('id', tag_id(sec['title']))
        blocks.append(f'<article class="hub-advice" aria-labelledby="{sid}"><h2 id="{sid}">{e(sec["title"])}</h2>{paragraphs(sec)}{quote(sec)}</article>')
    anchor = f' id="{e(section_id)}"' if section_id else ''
    return '<div' + anchor + ' class="section hub-advice-section' + (' linen' if linen else '') + '"><div class="container hub-advice-grid">' + ''.join(blocks) + '</div></div>'


def detail_panel(sections, photo_key, title, panel_id, topic_titles=None, prefix='hub-detail', modifiers='', quotes_below=False, photo_caption=None):
    photo = IMAGES[photo_key]
    topics = []
    for topic_title, section in zip(topic_titles or [s['title'] for s in sections], sections):
        sid = section.get('id', tag_id(section['title']))
        inline_quote = '' if quotes_below else quote(section)
        topics.append(f'<article class="{prefix}-topic" aria-labelledby="{sid}"><h3 id="{sid}">{e(topic_title)}</h3>{paragraphs(section)}{inline_quote}</article>')
    below = ''.join(quote(section) for section in sections) if quotes_below else ''
    below = f'\n      <div class="container">{below}</div>' if below else ''
    return f'''<section class="section {prefix}-details{modifiers}" id="{panel_id}" aria-labelledby="{panel_id}-heading">
      <div class="container {prefix}-panel">
        <figure class="{prefix}-photo">
          <img src="{e(photo['src'])}" alt="{e(photo['alt'])}" width="{photo['width']}" height="{photo['height']}" loading="lazy" decoding="async">
          <figcaption>{e(photo_caption or photo['caption'])}</figcaption>
        </figure>
        <div class="{prefix}-copy">
          <h2 id="{panel_id}-heading">{e(title)}</h2>
          {''.join(topics)}
        </div>
      </div>{below}
    </section>'''


def drapery_details(sections):
    return detail_panel(sections, 'carole', 'Drapery hardware and layering', 'drapery-details',
                        ['Choosing the rod or track', 'Pairing drapery with shades'], prefix='hub-drapery')


def faq(section, linen=True):
    questions = ''.join(f'<details><summary>{e(q["question"])}</summary><p>{linked_text(q["answer"], q.get("links", []))}</p></details>' for q in section['faqs'])
    return f'''<section class="section {'linen ' if linen else ''}hub-questions" aria-labelledby="questions-heading">
      <div class="container questions-grid"><div class="questions-intro"><h2 id="questions-heading">{e(section['title'])}</h2>
        <a class="text-link" href="tel:+18188845464">Ask John: (818) 884-5464</a></div>
        <div class="faq-list">{questions}</div>
      </div>
    </section>'''


def contact(section, secondary_note=None):
    palm = decorative_accent('palm-corner.svg', 'hub-accent-palm', 400, 400)
    note = (f'<p class="hub-secondary-note" id="{tag_id(secondary_note["title"])}">'
            + ' '.join(e(text) for text in secondary_note['paragraphs']) + '</p>') if secondary_note else ''
    return f'''<section class="section hub-contact hub-contact-accent" id="contact" aria-labelledby="contact-heading">
      <div class="container hub-contact-accent-grid">
        <div class="hub-contact-message"><h2 id="contact-heading">{e(section['title'])}</h2>{paragraphs(section)}{note}</div>
        <div class="hub-contact-details">
          <address>22311 Ventura Blvd #101, Woodland Hills, CA 91364</address><p class="hub-hours appointment-hours"><span>{e(HOURS['display'])}</span><strong class="appointment-only">Appointment Only</strong></p>
          <div class="hub-contact-actions"><a class="btn btn-primary" href="tel:+18188845464">Call (818) 884-5464</a>
            <a class="btn btn-showroom-contact" href="/contact/#appointment-form">Schedule Appointment</a></div>
          <a class="text-link" href="mailto:john@johncrawford.com?subject=Window%20treatment%20consultation">Email us your project</a>
        </div>
      </div>
      {palm}
    </section>'''


def related(page):
    links = ''.join(f'<a href="{e(p["slug"])}">{e(p["name"])}</a>' for p in PAGES if p['name'] != page['name'])
    return f'<nav class="hub-related" aria-label="More window treatments"><div class="container"><p>More window treatments</p><div>{links}</div></div></nav>'


def powerview(section):
    return f'''<section class="section linen hub-powerview" aria-labelledby="powerview-heading">
      <div class="container hub-powerview-grid"><div class="hub-prose"><h2 id="powerview-heading">{e(section['title'])}</h2>{paragraphs(section)}
        <p class="powerview-disclosure">{e(section['disclosure'])}</p></div>{image('powerview')}</div>
    </section>'''


CONFIG = {
    'Shades': {'hero':'provenance', 'catalog':['designer-roller','duette','silhouette','vignette','provenance','skyline']},
    'Blinds': {'hero':'parkland', 'catalog':['parkland','everwood','custom-metal','aria','custom-vertical','skyline','luminette']},
    'Shutters': {'hero':'palm-beach', 'catalog':['heritance','newstyle','palm-beach']},
    'Drapery': {'hero':'carole', 'catalog':['carole','luminette','provenance']},
    'Motorized Shades': {'hero':'powerview-blue'},
}
IMAGES['powerview-blue'] = {'src':'/assets/powerview-wall-remote.jpg', 'width':1440, 'height':1080,
    'caption':'Hunter Douglas PowerView® Automation wall-mounted control',
    'alt':'A round white wall control beside blue fabric shades and a dark window frame.'}

for page in PAGES:
    name, secs = page['name'], page['sections']
    header, footer, mobile = partials(page['slug'])
    body = [hero(page, CONFIG[name]['hero']), intro(secs[1], page)]
    if name == 'Motorized Shades':
        body += [powerview(secs[2]),
                 advice([secs[4]], section_id='motorization-power'),
                 detail_panel(secs[5:7], 'designer-roller', 'Motorized shade installation and support', 'motorization-support', modifiers=' hub-detail--controls hub-detail--reverse', quotes_below=True, photo_caption='Hunter Douglas Designer Roller Shades · Manufacturer photo'),
                 faq(secs[7], linen=False), contact(secs[8], secondary_note=secs[3])]
    else:
        catalog_section = secs[2] if name != 'Shutters' else {**secs[1], 'title': 'Hunter Douglas shutter collections', 'paragraphs': []}
        body += [catalog(catalog_section, CONFIG[name]['catalog'], name)]
        # Keep the material advice with the form, followed by the shutter collections.
        if name == 'Shutters':
            body += [detail_panel(secs[2:4], 'newstyle', 'Shutter panels, louvers and light', 'shutter-details', modifiers=' hub-detail--shutters'), advice([secs[4], secs[5]]), faq(secs[6]), contact(secs[7])]
        elif name == 'Drapery':
            body += [drapery_details(secs[3:5]), advice([secs[5]], linen=True), faq(secs[6], linen=False), contact(secs[7])]
        else:
            details = (detail_panel(secs[3:5], 'designer-screen', 'Shade fabrics, privacy and fit', 'shade-details', modifiers=' hub-detail--shades')
                       if name == 'Shades' else detail_panel(secs[3:5], 'aria', 'Blind fit and installation', 'blind-details', modifiers=' hub-detail--blinds'))
            body += [details, faq(secs[5]), contact(secs[6])]
    html = head(page, CONFIG[name]['hero']) + header + '<main id="main">' + '\n'.join(body) + related(page) + '</main>' + footer + mobile + '</body></html>\n'
    target = DIST / page['slug'].strip('/') / 'index.html'
    target.parent.mkdir(exist_ok=True)
    target.write_text(html)
    print(page['slug'])

accessibility = {'name':'Accessibility', 'slug':'/accessibility/',
    'title_tag':'Accessibility | John Crawford Company',
    'meta_description':'Our accessibility statement: the WCAG 2.1 Level AA goal for this website and how to get help or report a problem. Call (818) 884-5464 or email john@johncrawford.com.'}
header, footer, mobile = partials(accessibility['slug'])
html = head(accessibility, accessibility=True) + header.replace('href="#contact"','href="/#contact"') + f'''<main id="main" class="accessibility-content section"><div class="container hub-readable">
  <h1>Accessibility</h1>
  <p class="statement-date">Statement updated November 7, 2026.</p>
  <p>We want everyone to be able to find product information and get in touch with John Crawford Company. That includes people who use a screen reader, magnification, voice control, a keyboard instead of a mouse, or other assistive technology. We are working to make this website easier to use for every visitor.</p>
  <h2>Our goal</h2>
  <p>We aim for this website to meet the Web Content Accessibility Guidelines (WCAG) 2.1 at Level AA. These guidelines, published by the World Wide Web Consortium (W3C), explain how to make web content more usable for people with disabilities, including people with low vision, blindness, hearing loss, limited movement and cognitive disabilities. WCAG 2.1 Level AA is a goal we are working toward; we do not claim that every page fully meets it today.</p>
  <h2>What this website does</h2>
  <ul>
    <li>A &ldquo;Skip to content&rdquo; link at the top of each page lets keyboard users go straight to the main content.</li>
    <li>Pages use headings in order and labeled navigation, so they can be browsed by structure.</li>
    <li>Images that carry information have text descriptions; decorative images are hidden from screen readers.</li>
    <li>The menus and the Call now button work with a keyboard, and the Escape key closes them.</li>
    <li>The homepage background video has no sound, has a pause button, and does not play when your device asks for reduced motion.</li>
    <li>Form fields have visible labels, and messages about missing or incorrect answers are announced to screen readers.</li>
  </ul>
  <h2>Content from other companies</h2>
  <p>Some parts of the website come from other companies, such as the Google Maps map, the Cloudflare human check on our forms, the cookie notice and links to Instagram. We choose these services with care, but we do not control how accessible they are. If one of them gets in your way, contact us and we will help you another way.</p>
  <h2>Need help or want to report a problem?</h2>
  <p>If you have difficulty reading a page, browsing window treatments or contacting us through the website, call <a href="tel:+18188845464">(818) 884-5464</a> or email <a href="mailto:john@johncrawford.com">john@johncrawford.com</a>. You can also write to John Crawford Company, 22311 Ventura Blvd #101, Woodland Hills, CA 91364.</p>
  <p>Tell us which page or feature caused the problem, what you were trying to do, and how you would like us to contact you. We can also give product information, take a consultation or repair request, and answer questions by phone or email instead of through the website forms.</p>
  <p>Showroom hours: {e(HOURS['display'])} <strong class="appointment-only">Appointment Only</strong>.</p>
  <h2>Keeping this statement current</h2>
  <p>We review this statement when we make changes to the website and update the date at the top of this page.</p>
</div></main>''' + footer.replace('href="#contact"','href="/#contact"') + mobile.replace('href="#contact"','href="/#contact"') + '</body></html>\n'
target=DIST/'accessibility/index.html';target.parent.mkdir(exist_ok=True);target.write_text(html)


def support_page(name, slug, title, description, body):
    page = {'name': name, 'slug': slug, 'title_tag': title, 'meta_description': description}
    header, footer, mobile = partials(slug)
    html = (head(page, accessibility=True) + header.replace('href="#contact"', 'href="/#contact"')
            + '<main id="main" class="section"><div class="container hub-readable">' + body
            + '</div></main>' + footer.replace('href="#contact"', 'href="/#contact"')
            + mobile.replace('href="#contact"', 'href="/#contact"') + '</body></html>\n')
    target = DIST / slug.strip('/') / 'index.html'
    target.parent.mkdir(exist_ok=True)
    target.write_text(html)


support_page('Privacy Policy', '/privacy/', 'Privacy Policy | John Crawford Company',
    'How John Crawford Company handles website consultation requests, contact information, hosting and embedded services.', '''
  <h1>Privacy Policy</h1>
  <p class="statement-date">Effective December 29, 2026.</p>
  <p>This policy describes information collected through the John Crawford Company website and how to contact us about it.</p>
  <h2>Information you provide</h2>
  <p>When you send a form on this website, we receive the contact details and project information you enter, including repair photos you choose to upload, and your SMS consent choices: whether you selected the optional service text box, the optional promotional text box, both or neither, with the date, time and page of that choice. If you email us, we receive the contact information, project details and any photos or attachments you choose to send.</p>
  <h2>How your information is used</h2>
  <p>We use inquiry information to respond, discuss your project and provide the help you request. Our website providers also process information to operate and protect the website.</p>
  <h2>Website providers</h2>
  <p>Form submissions are kept in HighLevel, the customer relationship system we use to manage inquiries. This website is hosted through Netlify. Hosting providers may process technical information, such as IP addresses, browser details and request logs, to deliver and secure the website. Our forms use Cloudflare Turnstile to confirm that a person, not an automated program, is sending them; Cloudflare receives browser and device information for that check.</p>
  <h2>Embedded services and tracking</h2>
  <p>This website includes a Google Maps embed. Loading that map may allow Google to receive device and visit information and use its own cookies or similar technologies. Social profile links take you to separate services when you open them. Those providers' privacy practices apply to their services. See <a href="https://policies.google.com/privacy" target="_blank" rel="noopener noreferrer">Google's Privacy Policy<span class="sr-only"> (opens in a new tab)</span></a>.</p>
  <p>If you allow Targeting cookies in our cookie notice, we use the Meta Pixel (Meta Platforms) to measure our ads and to show our ads on Facebook and Instagram to people who visited this website. It records pages viewed and that a quote or appointment request was sent, never the details you type into a form. For visitors in California, we turn on Meta's Limited Data Use setting, which restricts how Meta may use this data. If you decline or later turn Targeting off in the cookie settings, the Meta Pixel does not run. If you allow Performance cookies, we use Google Analytics 4 (Google LLC) to understand how visitors use this website, such as pages viewed, taps on our phone number and that a request was sent. It never receives the details you type into a form or your SMS choices, and it does not run if you decline Performance cookies. If you allow both Performance and Targeting cookies, we also use the Google tag from Google Ads (Google LLC) to measure our Google ads. When you send a request, it tells Google Ads that a request was sent, with a hashed (one-way encrypted) copy of the email address you entered, so Google can match the request to an ad click. Your name, phone number and message are never sent to Google Ads. To protect our advertising from fraudulent clicks, our pages also use ClickCease, a click-fraud detection service from CHEQ. It receives technical information about each visit, such as IP address, browser and device details, to identify automated or invalid ad clicks. Because it is a security measure, it runs for every visitor. A cookie notice from CookieScript lets you review and change your cookie choices; it saves your choice in a cookie on your device. The website does not change its behavior in response to browser Do Not Track signals. Embedded third-party services may follow their own tracking practices.</p>
  <h2 id="mobile-information-sms">Mobile Information and SMS</h2>
  <p>Mobile information will not be shared with third parties or affiliates for marketing or promotional purposes. Sharing with subcontractors and service providers that support customer service, scheduling, website operations, or message delivery is permitted only as needed to provide those services.</p>
  <p>SMS consent is optional and is not a condition of purchase. If you choose to opt in, message frequency varies and message and data rates may apply. Reply STOP to cancel and HELP for assistance. Transactional and promotional SMS choices are collected separately. See our <a href="/sms-consent/">SMS consent and messaging information</a>.</p>
  <h2>Your inquiry and privacy requests</h2>
  <p>To ask about access, correction or deletion of information you provided directly to us, email <a href="mailto:john@johncrawford.com">john@johncrawford.com</a> or call <a href="tel:+18188845464">(818) 884-5464</a>. We may need to verify your request and retain records required for an ongoing project or by law.</p>
  <p>You can also write to John Crawford Company, 22311 Ventura Blvd #101, Woodland Hills, CA 91364.</p>
  <h2>Policy updates</h2>
  <p>We will post changes on this page and update the effective date when this policy changes.</p>''')


support_page('Terms of Service', '/terms/', 'Terms of Service | John Crawford Company',
    'Terms for using the John Crawford Company website, requesting a consultation or quote, and visiting the Woodland Hills showroom.', '''
  <h1>Terms of Service</h1>
  <p class="statement-date">Effective December 11, 2026.</p>
  <p>These terms apply to your use of the John Crawford Company website. By using the website, you agree to them.</p>
  <h2>Using this website</h2>
  <p>The website gives general information about window treatments, repairs, upholstery and our services. The site includes manufacturer product images and photos supplied by John Crawford Company. Manufacturer images illustrate the named collections; they are not presented as John Crawford Company installations. Please do not misuse the website, send false information, interfere with its operation or submit automated requests through its forms.</p>
  <h2>Consultation and quote requests</h2>
  <p>Sending a form, email or phone request does not place an order or create an obligation to buy. Product choices, measurements, pricing, installation timing and other project details are confirmed with you directly before anything is ordered. Product features, colors and availability are set by the manufacturers and may change.</p>
  <h2 id="sms-terms">SMS Terms</h2>
  <p>By selecting an SMS opt-in checkbox, you consent only to the message category described beside that checkbox. Transactional messages may cover consultations, appointments, estimates, scheduling, project updates, repairs, and customer service. Promotional messages may cover offers, discounts, product announcements, and seasonal promotions. Message frequency varies; message and data rates may apply. Reply STOP to opt out and HELP for assistance. Consent is not a condition of purchase. Carriers are not liable for delayed or undelivered messages.</p>
  <p>Both SMS checkboxes are optional and unchecked. See <a href="/sms-consent/">SMS consent and messaging information</a> for how consent is collected.</p>
  <h2>Showroom visits</h2>
  <p>Showroom visits are by appointment only. Call <a href="tel:+18188845464">(818) 884-5464</a> or use the website's contact form to arrange a time.</p>
  <h2>Third-party links and services</h2>
  <p>The website includes a Google Maps embed and links to other websites, such as Instagram and Facebook. Those services are run by other companies, and their own terms and privacy policies apply.</p>
  <h2>Content and trademarks</h2>
  <p>Text, photos and logos on this website belong to John Crawford Company or are used with permission. Hunter Douglas, Alta, PowerView and other product names are trademarks of their respective owners.</p>
  <h2>Privacy</h2>
  <p>Our <a href="/privacy/">Privacy Policy</a> explains how we handle the information you send through this website.</p>
  <h2>Website information and liability</h2>
  <p>We work to keep the website accurate, but it is provided as is and may contain errors or be unavailable at times. To the extent permitted by law, John Crawford Company is not liable for losses arising from use of the website. Product warranties are provided by the manufacturers and are explained with your project.</p>
  <p>These terms are governed by the laws of the State of California.</p>
  <h2>Changes to these terms</h2>
  <p>We will post changes on this page and update the effective date when these terms change.</p>
  <h2>Contact us</h2>
  <p>John Crawford Company, 22311 Ventura Blvd #101, Woodland Hills, CA 91364. Call <a href="tel:+18188845464">(818) 884-5464</a> or email <a href="mailto:john@johncrawford.com">john@johncrawford.com</a>.</p>''')


support_page('SMS Consent and Messaging Information', '/sms-consent/', 'SMS Consent and Messaging Information | John Crawford Company',
    'How John Crawford Company collects optional SMS consent on its website forms, and how service and promotional text messages are used.', '''
  <h1>SMS Consent and Messaging Information</h1>
  <p class="statement-date">Effective November 30, 2026.</p>
  <p>This page explains how John Crawford Company collects consent to send text messages and how those messages are used.</p>
  <h2>How Website Visitors Opt In</h2>
  <p>Our only SMS opt-in method is the lead forms on our website, www.johncrawfordcompany.com. Our Google Ads landing pages at go.johncrawfordcompany.com do not collect SMS consent. On www.johncrawfordcompany.com, the forms are on the <a href="/contact/">contact page</a>, the <a href="/services/blind-shade-repair/">repair request page</a> and the <a href="/shades/">shades</a>, <a href="/blinds/">blinds</a>, <a href="/shutters/">shutters</a>, <a href="/drapery/">drapery</a> and <a href="/motorized-shades/">motorized shades</a> pages.</p>
  <p>Website visitors enter their contact information and may independently select either, both or neither of two optional SMS checkboxes. The service-message checkbox covers consultations, appointments, estimates, installation scheduling, repairs, project updates and customer-service notifications. The promotional-message checkbox covers special offers, discounts, product announcements and seasonal promotions.</p>
  <p>Neither checkbox is preselected, and consent is not required to request a consultation, request a repair or make a purchase. We do not use paper forms, login-gated forms, purchased lists, shared opt-in lists, keyword opt-in or third-party lead consent as SMS opt-in methods.</p>
  <h2>Consent Is Specific and Voluntary</h2>
  <p>Each SMS category has its own checkbox, and the form states beside them: message frequency varies, message and data rates may apply, and recipients can reply <strong>STOP</strong> to opt out or <strong>HELP</strong> for assistance. Consent is not a condition of purchase. A visitor may submit a form without selecting either SMS checkbox. We record each choice with the date, time and page where it was made.</p>
  <h2>Mobile Information and Sharing</h2>
  <p>John Crawford Company does not sell, rent, lease, or share SMS opt-in data, phone numbers, or consent records with third parties or affiliates for their marketing or promotional purposes. Our customer-relationship platform processes records only on our behalf to support the services selected by the visitor; it does not receive permission to use John Crawford Company opt-in data for its own marketing.</p>
  <h2>Message Types</h2>
  <p>Service messages are limited to consultations, appointments, estimates, installation scheduling, repairs, project updates and customer service. Promotional messages are sent only to people who separately select the promotional SMS checkbox. See our <a href="/privacy/">Privacy Policy</a> and <a href="/terms/#sms-terms">Terms of Service</a> for additional information.</p>
  <h2>Contact Us</h2>
  <address>John Crawford Company<br>22311 Ventura Blvd #101<br>Woodland Hills, CA 91364<br><a href="tel:+18188845464">(818) 884-5464</a><br><a href="mailto:john@johncrawford.com">john@johncrawford.com</a></address>''')
