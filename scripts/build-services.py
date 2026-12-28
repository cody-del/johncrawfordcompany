"""Build the service pages from reviewed public copy and existing assets."""
from pathlib import Path
from html import escape
from urllib.parse import quote
import json
import re
import importlib.util

from sms_consent import sms_consent

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
PAGES = json.loads((ROOT / 'content/service-pages.json').read_text())
IMAGES = json.loads((ROOT / 'content/product-images.json').read_text())
IMAGES.update(json.loads((ROOT / 'content/upholstery-project-images.json').read_text()))
IMAGES['powerview-blue'] = {
    'src': '/assets/powerview-wall-remote.jpg', 'width': 1440, 'height': 1080,
    'caption': 'Hunter Douglas PowerView® Automation wall-mounted control',
    'alt': 'A round white wall control beside blue fabric shades and a dark window frame.'
}
spec = importlib.util.spec_from_file_location('company_pages', ROOT / 'scripts/build-company-pages.py')
company = importlib.util.module_from_spec(spec)
spec.loader.exec_module(company)
BASE = company.BASE


def e(value):
    return escape(str(value), quote=True)


def paragraphs(items):
    return ''.join(f'<p>{e(item)}</p>' for item in items)


def email_url(page):
    return 'mailto:john@johncrawford.com?subject=' + quote(page['email_subject'])


def link(item, page):
    href = email_url(page) if item.get('email') else item['href']
    return f'<a class="text-link" href="{e(href)}">{e(item["text"])}</a>'


def links(items, page):
    return '<div class="service-links">' + ''.join(link(item, page) for item in items) + '</div>' if items else ''


def photo(key, hero=False):
    if key is None:
        return '<div class="service-photo-placeholder">Photo placeholder</div>'
    im = IMAGES[key]
    attrs = 'fetchpriority="high"' if hero else 'loading="lazy"'
    responsive = f'srcset="{e(im["srcset"])}" sizes="{e(im["sizes"])}" ' if im.get('srcset') else ''
    classes = 'service-photo' + (' service-photo--portrait' if im.get('portrait') else '')
    caption = f'<figcaption>{e(im["caption"])}</figcaption>' if im.get('caption') else ''
    return (f'<figure class="{classes}"><img src="{e(im["src"])}" alt="{e(im["alt"])}" '
            f'width="{im["width"]}" height="{im["height"]}" {responsive}{attrs} decoding="async">'
            f'{caption}</figure>')


def head(page):
    html = company.head(page, 'WebPage')
    html = html.replace(f'company-page--{page["name"].lower()}', f'service-page service-page--{page["id"]}')
    html = html.replace('</head>', '<link rel="stylesheet" href="/services.css?v=service-editorial-1">\n</head>')
    if page['id'] == 'repair':
        html = html.replace('/services.css?v=service-editorial-1', '/services.css?v=service-editorial-1-repair-fields-20261105')
    if page['id'] == 'upholstery':
        html = html.replace('/services.css?v=service-editorial-1', '/services.css?v=service-editorial-1-upholstery-projects-2')
    def service_schema(match):
        graph = json.loads(match.group(1))
        service_id = BASE + page['slug'] + '#service'
        graph[0]['mainEntity'] = {'@id': service_id}
        graph.append({'@context': 'https://schema.org', '@type': 'Service', '@id': service_id,
                      'name': page['name'], 'serviceType': page['name'], 'url': BASE + page['slug'],
                      'description': page['description'], 'provider': graph[0]['publisher'],
                      'areaServed': [{'@type': 'City', 'name': 'Los Angeles'},
                                     {'@type': 'Place', 'name': 'Woodland Hills'}]})
        return '<script type="application/ld+json">' + json.dumps(graph, ensure_ascii=False).replace('<', '\\u003c') + '</script>'
    html = re.sub(r'<script type="application/ld\+json">([\s\S]*?)</script>', service_schema, html)
    if page['hero_image']:
        im = IMAGES[page['hero_image']]
        html = html.replace(BASE + '/assets/john-crawford-logo.png', BASE + im['src'])
        html = html.replace('content="John Crawford Company — Window Treatments"', f'content="{e(im["alt"])}"')
    if page['id'] == 'installation':
        html = html.replace('</head>', '<script>(() => { const routeMeasuring = () => { if (window.location.hash === "#measuring") window.location.replace("/services/consultation-measuring/#measuring"); }; window.addEventListener("hashchange", routeMeasuring); routeMeasuring(); })();</script>\n</head>')
    return html


def overview(section, page):
    anchor = f' id="{e(section["id"])}"' if section.get('id') else ''
    topics = ''.join(f'<article><h3>{e(item["title"])}</h3><p>{e(item["text"])}</p></article>' for item in section.get('topics', []))
    return (f'<section class="section service-overview linen"{anchor} aria-labelledby="overview-heading">'
            f'<div class="container"><div class="service-overview-grid"><h2 id="overview-heading">{e(section["heading"])}</h2>'
            f'<div class="service-prose">{paragraphs(section["paragraphs"])}{links(section.get("links"), page)}</div></div>'
            + (f'<div class="service-topic-grid">{topics}</div>' if topics else '') + '</div></section>')


def repair_form():
    return '''<form class="hub-consultation-form service-repair-form" id="repair-inquiry" data-lead-form="repair" aria-labelledby="feature-heading" aria-describedby="repair-form-notice" novalidate>
      <div class="hub-form-fields">
        <div class="repair-form-row">
          <div class="hub-form-field"><label for="repair-purchased-when">When did you buy the product?</label><input id="repair-purchased-when" name="purchased-when" type="date" autocomplete="off" aria-describedby="repair-date-help"></div>
          <div class="hub-form-field"><label for="repair-purchased-from">Where did you buy it?</label><input id="repair-purchased-from" name="purchased-from" type="text" autocomplete="off" maxlength="160" placeholder="Store or company"></div>
        </div>
        <p id="repair-date-help" class="repair-date-help">Purchase date is optional. Leave it blank if you’re not sure.</p>
        <div class="hub-form-field"><label for="repair-problem">What’s broken?</label><textarea id="repair-problem" name="problem" rows="3" maxlength="3000" required></textarea></div>
        <div class="hub-form-field"><label for="repair-name">Full name</label><input id="repair-name" name="name" type="text" autocomplete="name" maxlength="120" required></div>
        <div class="repair-form-row">
          <div class="hub-form-field"><label for="repair-phone">Phone number</label><input id="repair-phone" name="phone" type="tel" autocomplete="tel" maxlength="30" required></div>
          <div class="hub-form-field"><label for="repair-email">Email</label><input id="repair-email" name="email" type="email" autocomplete="email" maxlength="254" required></div>
        </div>
        <div class="hub-form-field"><label for="repair-zip">ZIP code</label><input id="repair-zip" name="postal-code" type="text" inputmode="numeric" autocomplete="postal-code" pattern="[0-9]{5}" maxlength="5" required></div>
        <div class="hub-form-field repair-upload-field"><p class="repair-upload-label">Photos (optional)</p><div class="repair-upload-control"><label class="repair-upload-button" for="repair-photos"><span>Upload photos</span><input id="repair-photos" name="photos" type="file" accept="image/jpeg,image/png,image/webp" multiple aria-describedby="repair-photo-help repair-photo-selection" disabled></label><span id="repair-photo-selection" class="repair-photo-selection" aria-live="polite">No photos selected</span></div><p id="repair-photo-help">Up to 5 photos. JPG, PNG or WebP.</p><p><a href="mailto:john@johncrawford.com?subject=Repair%20photos">You can also email your photos</a>.</p></div>
        <p class="hub-form-required">Your name, phone, email, ZIP code and a description of the problem are required.</p>
        ''' + sms_consent('repair') + '''
        <div class="lead-form-trap" aria-hidden="true"><label>Leave this field empty <input name="website" type="text" tabindex="-1" autocomplete="off"></label></div>
        <button class="btn btn-primary" type="submit" disabled>Request repair help</button>
      </div>
      <p class="lead-form-status" role="status" tabindex="-1"></p>
      <p class="hub-form-notice" id="repair-form-notice">We use your details and photos to review your repair inquiry. <a href="/privacy/">Privacy Policy</a>.</p>
    </form>'''


def feature(section, page):
    anchor = f' id="{e(section["id"])}"' if section.get('id') else ''
    checklist = '<ul class="service-checklist">' + ''.join(f'<li>{e(item)}</li>' for item in section.get('checklist', [])) + '</ul>' if section.get('checklist') else ''
    text = (f'<div class="service-feature-copy service-prose"><h2 id="feature-heading">{e(section["heading"])}</h2>'
            + paragraphs(section['paragraphs']) + links(section.get('links'), page))
    if section.get('note'):
        checklist += f'<p>{e(section["note"])}</p>'
    if section.get('link'):
        checklist += links([section['link']], page)
    if page['id'] == 'repair':
        if section.get('note'):
            text += f'<p>{e(section["note"])}</p>'
        if section.get('link'):
            text += links([section['link']], page)
        inner = text + '</div>' + repair_form()
        css_class = 'service-feature-grid service-feature-grid--repair'
    elif section.get('image'):
        if section.get('link'):
            text += links([section['link']], page)
        inner = photo(section['image']) + text + '</div>'
        css_class = 'service-feature-grid'
    else:
        inner = text + '</div><div class="service-photo-guide">' + checklist + '</div>'
        css_class = 'service-feature-grid service-feature-grid--guide'
    return (f'<section class="section service-feature"{anchor} aria-labelledby="feature-heading">'
            f'<div class="container {css_class}">{inner}</div></section>')


def customer_review(q):
    initials = ''.join(part[0] for part in q['author'].split()[:2]).upper()
    return (f'<figure class="service-customer-quote" aria-label="{e(q["source"])} by {e(q["author"])}">'
            f'<div class="service-review-header"><span class="service-review-mark" aria-hidden="true">“</span>'
            f'<div class="service-review-attribution"><span class="service-review-source"><img src="/assets/google-g.png" alt="" width="22" height="22" loading="lazy" decoding="async">{e(q["source"])}</span>'
            f'<span class="service-review-stars" role="img" aria-label="{q["rating"]} out of 5 stars"><span aria-hidden="true">{"★" * q["rating"]}</span></span></div></div>'
            f'<blockquote><p>{e(q["text"])}</p></blockquote>'
            f'<figcaption><span class="service-review-avatar" aria-hidden="true">{e(initials)}</span><strong>{e(q["author"])}</strong></figcaption></figure>')


def proof(page):
    if page.get('story'):
        s = page['story']
        if page.get('quote'):
            return (f'<section class="section service-story service-story--review linen" id="customer-review" aria-labelledby="story-heading">'
                    f'<div class="container service-overview-grid"><div class="service-prose"><h2 id="story-heading">{e(s["heading"])}</h2>{paragraphs(s["paragraphs"])}</div>'
                    f'{customer_review(page["quote"])}</div></section>')
        return (f'<section class="section service-story linen" aria-labelledby="story-heading"><div class="container service-overview-grid">'
                f'<h2 id="story-heading">{e(s["heading"])}</h2><div class="service-prose">{paragraphs(s["paragraphs"])}</div></div></section>')
    if page.get('quote'):
        return (f'<section class="service-proof linen" id="customer-review" aria-label="Customer review"><div class="container">'
                f'{customer_review(page["quote"])}</div></section>')
    return ''


def before_after(page):
    comparison = page.get('before_after')
    if not comparison:
        return ''
    items = ''.join(f'<article><h3>{label}</h3>{photo(comparison[key])}</article>'
                    for label, key in [('Before', 'before_image'), ('After', 'after_image')])
    return (f'<section class="section service-comparison linen" aria-labelledby="upholstery-comparison-heading">'
            f'<div class="container service-comparison-layout"><div class="service-comparison-copy service-prose">'
            f'<h2 id="upholstery-comparison-heading">{e(comparison["heading"])}</h2>{paragraphs(comparison.get("paragraphs", []))}</div>'
            f'<div class="service-comparison-grid">{items}</div></div></section>')


def project_details(page):
    details = page.get('details')
    if not details:
        return ''
    items = ''.join(f'<article><h3>{e(item["heading"])}</h3>{paragraphs(item["paragraphs"])}</article>' for item in details['items'])
    return (f'<section class="section service-details" aria-labelledby="details-heading"><div class="container service-details-panel">'
            f'<h2 id="details-heading">{e(details["heading"])}</h2><div class="service-details-grid">{items}</div></div></section>')


def body(page):
    cta_href = page.get('cta_href') or ('#repair-inquiry' if page['id'] == 'repair' else email_url(page))
    hero = (f'<section class="section service-hero" aria-labelledby="page-heading"><div class="container service-hero-grid">'
            f'<div class="service-hero-copy">{company.breadcrumbs(page)}<h1 id="page-heading">{e(page["heading"])}</h1>'
            f'<p>{e(page["intro"])}</p><div class="service-hero-actions"><a class="btn btn-primary" href="{e(cta_href)}">{e(page["cta"])}</a>'
            f'<a class="text-link" href="tel:+18188845464">(818) 884-5464</a></div></div>{photo(page["hero_image"], True)}</div></section>')
    faq_items = ''.join(f'<details><summary>{e(item["question"])}</summary><p>{e(item["answer"])}</p></details>' for item in page['faqs'])
    faq_background = '' if page.get('quote') or page.get('story') else ' linen'
    faq = (f'<section class="section service-questions{faq_background}" aria-labelledby="questions-heading"><div class="container questions-grid">'
           f'<div class="questions-intro"><h2 id="questions-heading">{e(page["questions_heading"])}</h2><a class="text-link" href="tel:+18188845464">Ask John: (818) 884-5464</a></div>'
           f'<div class="faq-list">{faq_items}</div></div></section>')
    contact_background = ' linen' if not faq_background else ''
    contact_details = company.contact_details().replace('Window%20treatment%20consultation', quote(page['email_subject']))
    contact = (f'<section class="section service-contact{contact_background}" id="contact" aria-labelledby="contact-heading"><div class="container service-contact-grid">'
               f'<div class="service-prose"><h2 id="contact-heading">{e(page["contact_heading"])}</h2><p>{company.linked_copy(page["contact_text"], page.get("contact_links", []))}</p>'
               f'{links(page["related"], page)}</div>{contact_details}</div></section>')
    return '<main id="main">' + hero + overview(page['overview'], page) + feature(page['feature'], page) + before_after(page) + project_details(page) + proof(page) + faq + contact + '</main>'


if __name__ == '__main__':
    for page in PAGES:
        header, footer, mobile = company.partials(page)
        html = head(page) + header + body(page) + footer + mobile + '</body></html>\n'
        target = DIST / page['slug'].strip('/') / 'index.html'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html)
        print(page['slug'])
