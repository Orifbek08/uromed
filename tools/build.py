# -*- coding: utf-8 -*-
"""Сайт саҳифаларини ясайди: index.html (рус), ky/index.html, uz/index.html, sitemap.xml, robots.txt.

Ишлатиш:  python3 tools/build.py
Керак:    pip install jinja2
"""
import json
import os
import time
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, select_autoescape

import content as c

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
OG_LOCALE = {"ru": "ru_RU", "ky": "ky_KG", "uz": "uz_UZ"}


def fmt_price(n):
    return f"{n:,}".replace(",", " ")


def jsonld(lang, t, page_url):
    data = {
        "@context": "https://schema.org",
        "@type": "MedicalClinic",
        "name": "УроМед",
        "legalName": "ОсОО «Медицинский центр УРОМЕД»",
        "url": page_url,
        "inLanguage": c.LANG_HTML[lang],
        "description": t["meta_desc"],
        "image": c.SITE_URL + "/assets/img/og-image.jpg",
        "logo": c.SITE_URL + "/assets/img/logo-720.png",
        "telephone": "+" + c.WHATSAPP,
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "ул. Маяковского, 9",
            "addressLocality": "Кызыл-Кыя",
            "addressRegion": "Баткенская область",
            "addressCountry": "KG",
        },
        "openingHoursSpecification": [{
            "@type": "OpeningHoursSpecification",
            "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
            "opens": "09:30",
            "closes": "18:00",
        }],
        "medicalSpecialty": ["Urologic", "Surgical", "Otolaryngologic", "Neurologic", "Pediatric", "PrimaryCare"],
        "sameAs": [c.INSTAGRAM],
        "hasMap": c.MAP_LINK,
        "employee": [
            {"@type": "Physician", "name": d["name"], "jobTitle": t["roles"][d["id"]]}
            for d in c.DOCTORS if not d.get("hidden")
        ],
    }
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def main():
    env = Environment(loader=FileSystemLoader(HERE), autoescape=select_autoescape(["html"]))
    tpl = env.get_template("template.html")
    version = time.strftime("%Y%m%d%H%M")
    doctors = [d for d in c.DOCTORS if not d.get("hidden")]
    head = next(d for d in doctors if d.get("head"))

    for lang in c.LANG_ORDER:
        t = c.T[lang]
        path = c.LANG_PATH[lang]
        depth = path.strip("/").count("/") + (1 if path.strip("/") else 0)
        root = "../" * depth if depth else ""
        page_url = c.SITE_URL + path
        langs = []
        for l in c.LANG_ORDER:
            lp = c.LANG_PATH[l]
            rel = (root + lp.lstrip("/")) if lp != "/" else (root or "./")
            langs.append({
                "code": l, "label": c.LANG_LABEL[l], "name": c.LANG_NAME[l], "html": c.LANG_HTML[l],
                "hreflang": c.LANG_HREFLANG[l], "url": c.SITE_URL + lp, "path": rel,
            })
        prices = [
            {"key": g, "rows": [{"key": k, "text": t["price_fmt"].format(p=fmt_price(v))} for k, v in items]}
            for g, items in c.PRICE_GROUPS
        ]
        price_map = {k: v for _, items in c.PRICE_GROUPS for k, v in items}
        laser_prices = [t["price_fmt"].format(p=fmt_price(price_map[k])) for _, k in c.LASER_ITEMS]
        html = tpl.render(
            t=t, c=c, lang=lang, langs=langs, html_lang=c.LANG_HTML[lang], og_locale=OG_LOCALE[lang],
            root=root, home=(root or "./") if lang == "ru" else "./", page_url=page_url, site_url=c.SITE_URL,
            doctors=doctors, head=head, team=[d for d in doctors if not d.get("head")], prices=prices,
            laser_prices=laser_prices, version=version,
            wa_link="https://wa.me/" + c.WHATSAPP + "?text=" + quote(t["wa_hello"]),
            jsonld=jsonld(lang, t, page_url),
        )
        out_dir = os.path.join(ROOT, path.strip("/"))
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(html)
        print("written", os.path.relpath(os.path.join(out_dir, "index.html"), ROOT))

    today = time.strftime("%Y-%m-%d")
    urls = []
    for lang in c.LANG_ORDER:
        alts = "".join(
            f'\n    <xhtml:link rel="alternate" hreflang="{c.LANG_HREFLANG[l]}" href="{c.SITE_URL}{c.LANG_PATH[l]}"/>'
            for l in c.LANG_ORDER)
        urls.append(f"  <url>\n    <loc>{c.SITE_URL}{c.LANG_PATH[lang]}</loc>\n    <lastmod>{today}</lastmod>{alts}\n  </url>")
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
               + "\n".join(urls) + "\n</urlset>\n")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap)
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {c.SITE_URL}/sitemap.xml\n")
    print("written sitemap.xml, robots.txt")


if __name__ == "__main__":
    main()
