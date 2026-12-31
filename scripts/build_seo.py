#!/usr/bin/env python3
"""สร้าง JSON-LD และหน้าอังกฤษถาวร (/en/...) จากหน้าสองภาษา

วิธีใช้:  python3 scripts/build_seo.py          หลังแก้ index.html, services.html, products.html หรือ faq.html
         python3 scripts/build_seo.py --check   ตรวจว่าไฟล์ที่สร้างไว้ยังตรงกับต้นฉบับ (ไม่เขียนไฟล์)

อย่าแก้ไฟล์ใน en/ โดยตรง — แก้ที่หน้าสองภาษา แล้วรันสคริปต์นี้
FAQPage ดึงคำถาม–คำตอบจาก <details data-faq> ในหน้า จึงตรงกับข้อความที่เห็นทุกคำ
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://madilynsecret.com"
START, END = "<!-- SEO:START -->", "<!-- SEO:END -->"

PAGES = {
    "index.html": {
        "th": "/", "en": "/en/",
        "title": "Thailand import, export, customs and sourcing | Madilyn's Secret",
        "desc": "Madilyn's Secret (Thailand) Co., Ltd. helps businesses with import and export, customs paperwork, HS codes, Thai FDA permits and product sourcing.",
    },
    "services.html": {
        "th": "/services", "en": "/en/services",
        "title": "Import, export, customs and Thai FDA services | Madilyn's Secret",
        "desc": "Customs clearance, HS code checks, import permits and Thai FDA filings, freight, product sourcing and trade education.",
    },
    "faq.html": {
        "th": "/faq", "en": "/en/faq",
        "title": "FAQ: importing to and exporting from Thailand | Madilyn's Secret",
        "desc": "Direct answers on customs clearance, HS codes, Thai FDA permits, product sourcing, Nan coffee and the Import & Export Academy.",
    },
    "products.html": {
        "th": "/products", "en": "/en/products",
        "title": "Nan coffee, dried fruit and honeycomb from Thailand | Madilyn's Secret",
        "desc": "Green and roasted coffee from Nan province, dried fruit and honeycomb, sourced in Thailand to business buyers' specifications. Email for a quote.",
    },
}

ORG = {
    "@type": "Organization",
    "@id": f"{SITE}/#organization",
    "name": "Madilyn's Secret (Thailand) Co., Ltd.",
    "legalName": "Madilyn's Secret (Thailand) Co., Ltd.",
    "alternateName": ["บริษัท เมดิลินส์ ซีเครท (ไทยแลนด์) จำกัด", "Madilyn's Secret"],
    "url": f"{SITE}/",
    "logo": f"{SITE}/apple-touch-icon-180.png",
    "image": f"{SITE}/og-image.png",
    "foundingDate": "2017",
    "identifier": {"@type": "PropertyValue", "name": "Thai company registration number",
                   "value": "0105560189561"},
    "telephone": "+66-85-559-0903",
    "email": "import-export@madilynsecret.com",
    "address": {"@type": "PostalAddress", "streetAddress": "574 Moo 6, Tha Wang Pha",
                "addressLocality": "Tha Wang Pha", "addressRegion": "Nan",
                "postalCode": "55140", "addressCountry": "TH"},
    "contactPoint": {"@type": "ContactPoint", "contactType": "customer service",
                     "telephone": "+66-85-559-0903", "email": "import-export@madilynsecret.com",
                     "availableLanguage": ["th", "en"]},
    "sameAs": ["https://www.facebook.com/madilynsecretimportexport",
               "https://www.instagram.com/madilynsecret/"],
    "knowsAbout": ["Import and export in Thailand", "Thai customs clearance", "HS code classification",
                   "Thai FDA import licensing", "B2B product sourcing", "Nan coffee",
                   "Incoterms 2020", "Trade education"],
}


def pick(text, lang):
    """เก็บเฉพาะภาษาที่ต้องการ: ลบ span ของอีกภาษา และแกะ span ของภาษานี้ออก"""
    out, stack = [], []
    for tok in re.split(r"(<span\b[^>]*>|</span>)", text):
        if tok.startswith("<span"):
            m = re.search(r'class="t-(th|en)"', tok)
            kind = "plain" if not m else ("keep" if m.group(1) == lang else "drop")
            if kind == "plain" and "drop" not in stack:
                out.append(tok)
            stack.append(kind)
        elif tok == "</span>":
            kind = stack.pop()
            if kind == "plain" and "drop" not in stack:
                out.append(tok)
        elif "drop" not in stack:
            out.append(tok)
    assert not stack, "span ไม่ครบคู่"
    return "".join(out)


def plain(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", fragment)).split())


def faq_items(body, lang):
    items = []
    for block in re.findall(r"<details data-faq[^>]*>(.*?)</details>", body, re.S):
        block = pick(block, lang)
        q = re.search(r"<summary>(.*?)</summary>", block, re.S).group(1)
        a = re.search(r"</summary>(.*)", block, re.S).group(1)
        items.append({"@type": "Question", "name": plain(q),
                      "acceptedAnswer": {"@type": "Answer", "text": plain(a)}})
    return items


def service_items(body, lang):
    items = []
    for sid, block in re.findall(r'<article data-service id="([^"]+)">(.*?)</article>', body, re.S):
        block = pick(block, lang)
        items.append({"@type": "Service",
                      "name": plain(re.search(r"<h3>(.*?)</h3>", block, re.S).group(1)),
                      "description": plain(re.search(r"<p>(.*?)</p>", block, re.S).group(1)),
                      "url": f"{SITE}{PAGES['services.html'][lang]}#{sid}",
                      "provider": {"@id": ORG["@id"]}})
    return items


def product_list(body, lang, url):
    """รายการสินค้าเป็น ItemList (ไม่ใช้ Product เพราะยังไม่มีราคาหรือรีวิวให้ระบุ)"""
    items = [{"@type": "ListItem", "position": n, "url": f"{url}#{pid}",
              "name": plain(re.search(r"<h2>(.*?)</h2>", pick(block, lang), re.S).group(1))}
             for n, (pid, block) in enumerate(re.findall(
                 r'<article data-product="([^"]+)"[^>]*>(.*?)</article>', body, re.S), 1)]
    return [{"@type": "ItemList", "@id": f"{url}#products", "itemListElement": items}] if items else []


def seo_block(name, body, lang):
    cfg = PAGES[name]
    url = SITE + cfg[lang]
    graph = [ORG]
    if name == "index.html":
        graph.append({"@type": "WebSite", "@id": f"{SITE}/#website", "url": f"{SITE}/",
                      "name": "Madilyn's Secret", "inLanguage": ["th", "en"],
                      "publisher": {"@id": ORG["@id"]}})
    graph += service_items(body, lang) + product_list(body, lang, url)
    faqs = faq_items(body, lang)
    if faqs:
        graph.append({"@type": "FAQPage", "@id": f"{url}#faqpage", "url": url,
                      "inLanguage": lang, "mainEntity": faqs})
    data = json.dumps({"@context": "https://schema.org", "@graph": graph},
                      ensure_ascii=False, indent=1).replace("</", "<\\/")
    return (f'{START}\n<link rel="alternate" hreflang="th" href="{SITE}{cfg["th"]}">\n'
            f'<link rel="alternate" hreflang="en" href="{SITE}{cfg["en"]}">\n'
            f'<link rel="alternate" hreflang="x-default" href="{SITE}{cfg["en"]}">\n'
            f'<script type="application/ld+json">\n{data}\n</script>\n{END}')


def with_block(page, block):
    a, b = page.index(START), page.index(END) + len(END)
    return page[:a] + block + page[b:]


def en_link(m):
    attr, target = m.group(1), m.group(2)
    if re.match(r"(https?:|mailto:|tel:|data:|#|/)", target):
        return m.group(0)
    path, _, frag = target.partition("#")
    frag = f"#{frag}" if frag else ""
    if path in PAGES:
        new = PAGES[path]["en"]
    elif path.endswith(".html"):
        new = "/" + re.sub(r"(index)?\.html$", "", path) + "?lang=en"
    else:
        new = "/" + path
    return f'{attr}="{new}{frag}"'


def english(name, page):
    cfg = PAGES[name]
    page = with_block(page, seo_block(name, page, "en"))
    page = pick(page, "en")
    page = page.replace('<html lang="th">', '<html lang="en" data-fixed-lang="en">', 1)
    t, d = html.escape(cfg["title"], quote=False), html.escape(cfg["desc"], quote=False)
    page = re.sub(r"<title>.*?</title>", lambda _: f"<title>{t}</title>", page, count=1)
    for key, val in (('name="description"', d), ('property="og:title"', t),
                     ('property="og:description"', d)):
        page, n = re.subn(rf'<meta {key} content="[^"]*">',
                          lambda _: f'<meta {key} content="{val}">', page)
        assert n == 1, (name, key, n)
    page = re.sub(r'<link rel="canonical" href="[^"]*">',
                  f'<link rel="canonical" href="{SITE}{cfg["en"]}">', page)
    page = re.sub(r'\b(href|src)="([^"]*)"', en_link, page)
    return page.replace("<!DOCTYPE html>",
                        f"<!DOCTYPE html>\n<!-- สร้างอัตโนมัติจาก {name} — อย่าแก้ไฟล์นี้ ให้รัน scripts/build_seo.py -->", 1)


def main():
    stale, check = [], "--check" in sys.argv
    for name in PAGES:
        src = (ROOT / name).read_text(encoding="utf-8")
        th = with_block(src, seo_block(name, src, "th"))
        for path, text in ((ROOT / name, th), (ROOT / "en" / name, english(name, th))):
            if path.exists() and path.read_text(encoding="utf-8") == text:
                continue
            stale.append(str(path.relative_to(ROOT)))
            if not check:
                path.parent.mkdir(exist_ok=True)
                path.write_text(text, encoding="utf-8")
    print(("ไม่ตรงกับต้นฉบับ: " if check else "เขียนไฟล์: ") + (", ".join(stale) or "ไม่มี"))
    if check and stale:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
