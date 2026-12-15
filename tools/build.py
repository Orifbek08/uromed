# -*- coding: utf-8 -*-
"""Сайтнинг барча саҳифаларини ясайди (3 тилда):

  /                      бош саҳифа         (ky/, uz/)
  /vrachi/               шифокорлар рўйхати
  /vrachi/<slug>/        ҳар бир шифокор
  /uslugi/               хизматлар рўйхати
  /uslugi/<slug>/        ҳар бир хизмат
  /404.html, sitemap.xml, robots.txt

Ишлатиш:  python3 tools/build.py
Керак:    pip install jinja2
Матнлар:  content.py (умумий), seo_doctors.py, seo_services.py
"""
import json
import os
import posixpath
import time
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

import content as c
import seo_doctors as sd
import seo_services as ss

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = c.SITE_URL.rstrip("/")
LANGS = c.LANG_ORDER
OG_LOCALE = {"ru": "ru_RU", "ky": "ky_KG", "uz": "uz_UZ"}
PRICE = {k: v for _, items in c.PRICE_GROUPS for k, v in items}
TODAY = time.strftime("%Y-%m-%d")
VERSION = time.strftime("%Y%m%d%H%M")

DOCTORS = [d for d in c.DOCTORS if not d.get("hidden")]
DOC_BY_ID = {d["id"]: d for d in DOCTORS}
SVC_BY_SLUG = {s["slug"]: s for s in ss.SERVICES}
CLINIC_ID = SITE + "/#clinic"
WEBSITE_ID = SITE + "/#website"


def fmt_price(n):
    return f"{n:,}".replace(",", " ")


def price_text(lang, key):
    return c.T[lang]["price_fmt"].format(p=fmt_price(PRICE[key]))


def rel(from_dir, to_dir):
    """Бир каталогдан бошқасига нисбий йўл: rel('/vrachi/x/', '/') -> '../../'."""
    r = posixpath.relpath(to_dir.rstrip("/") or "/", from_dir.rstrip("/") or "/")
    return "./" if r == "." else r + "/"


# ---- Саҳифалар рўйхати ----------------------------------------------------

def page_path(key, lang):
    base = c.LANG_PATH[lang]
    if key == "home":
        return base
    if key == "doctors":
        return base + "vrachi/"
    if key == "services":
        return base + "uslugi/"
    kind, ident = key.split(":", 1)
    if kind == "doc":
        return base + "vrachi/" + sd.DOCTOR_META[ident]["slug"] + "/"
    if kind == "svc":
        return base + "uslugi/" + ident + "/"
    raise KeyError(key)


def all_keys():
    keys = ["home", "services"] + ["svc:" + s["slug"] for s in ss.SERVICES] + ["doctors"]
    keys += ["doc:" + d["id"] for d in DOCTORS]
    return keys


# ---- Structured data (JSON-LD) --------------------------------------------

def clinic_node(full=False, lang="ru"):
    node = {
        "@type": "MedicalClinic",
        "@id": CLINIC_ID,
        "name": "УроМед",
        "alternateName": ["UroMed", "Клиника «УроМед»", "Медицинский центр УРОМЕД"],
        "url": SITE + "/",
        "telephone": "+" + c.WHATSAPP,
        "image": SITE + "/assets/img/og-image.jpg",
        "logo": SITE + "/assets/img/logo-720.png",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "ул. Маяковского, 9",
            "addressLocality": "Кызыл-Кыя",
            "addressRegion": "Баткенская область",
            "addressCountry": "KG",
        },
    }
    if full:
        t = c.T[lang]
        node.update({
            "legalName": "ОсОО «Медицинский центр УРОМЕД»",
            "description": t["meta_desc"],
            "openingHoursSpecification": [{
                "@type": "OpeningHoursSpecification",
                "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
                "opens": "09:30", "closes": "18:00",
            }],
            "medicalSpecialty": ["Urologic", "Surgical", "Otolaryngologic", "Neurologic", "Pediatric",
                                 "PrimaryCare", "Radiography", "Gastroenterologic"],
            "isAcceptingNewPatients": True,
            "currenciesAccepted": "KGS",
            "priceRange": f"{fmt_price(min(PRICE.values()))}–{fmt_price(max(PRICE.values()))} KGS",
            "areaServed": [{"@type": "City", "name": "Кызыл-Кыя"},
                           {"@type": "AdministrativeArea", "name": "Баткенская область"}],
            "sameAs": [c.INSTAGRAM],
            "hasMap": c.MAP_LINK,
            "geo": {"@type": "GeoCoordinates", "latitude": c.GEO[0], "longitude": c.GEO[1]},
            "employee": [{"@id": SITE + page_path("doc:" + d["id"], "ru") + "#person"} for d in DOCTORS],
            "availableService": [
                {"@type": "MedicalProcedure", "name": s[lang]["name"], "url": SITE + page_path("svc:" + s["slug"], lang)}
                for s in ss.SERVICES
            ],
        })
    return node


def website_node():
    return {"@type": "WebSite", "@id": WEBSITE_ID, "url": SITE + "/", "name": "УроМед",
            "inLanguage": [c.LANG_HTML[l] for l in LANGS], "publisher": {"@id": CLINIC_ID}}


def breadcrumbs_node(crumbs_abs):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": name, "item": url}
        for i, (url, name) in enumerate(crumbs_abs)
    ]}


def faq_node(faq):
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq
    ]}


def dump(graph):
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")


# ---- Рендер -----------------------------------------------------------------

def make_env():
    env = Environment(loader=FileSystemLoader(os.path.join(HERE, "templates")),
                      autoescape=select_autoescape(["html"]))
    return env


def base_context(key, lang, path, root_abs=False):
    t = c.T[lang]
    root = "/" if root_abs else rel(path, "/")
    if root == "./":
        root = ""
    lhome = c.LANG_PATH[lang] if root_abs else rel(path, c.LANG_PATH[lang])

    def link(target_key):
        target = page_path(target_key, lang)
        return target if root_abs else rel(path, target)

    langs = []
    for l in LANGS:
        lp = page_path(key, l) if key else c.LANG_PATH[l]
        langs.append({"code": l, "label": c.LANG_LABEL[l], "name": c.LANG_NAME[l], "html": c.LANG_HTML[l],
                      "hreflang": c.LANG_HREFLANG[l], "url": SITE + lp, "path": lp if root_abs else rel(path, lp)})

    nav_target = {"services": link("services"), "doctors": link("doctors")}
    nav = []
    for anchor, label in t["nav"]:
        if key == "home":
            nav.append(("#" + anchor, label))
        elif anchor in nav_target:
            nav.append((nav_target[anchor], label))
        elif anchor == "contacts" and not root_abs:
            nav.append(("#contacts", label))
        else:
            nav.append((lhome + "#" + anchor, label))

    footer_services = [(link("svc:" + s["slug"]), s[lang]["name"]) for s in ss.SERVICES]
    footer_patients = [(link("doctors"), t["crumb_doctors"]), (link("services"), t["crumb_services"]),
                       (lhome + "#prices", t["prices_title"]), (lhome + "#hospital", t["hospital_title"]),
                       (lhome + "#about", t["head_title"])]

    return {
        "t": t, "c": c, "lang": lang, "langs": langs, "html_lang": c.LANG_HTML[lang], "og_locale": OG_LOCALE[lang],
        "root": root, "lhome": lhome, "nav": nav, "version": VERSION,
        "page_url": SITE + path, "x_default": SITE + (page_path(key, "ru") if key else "/"), "canonical": bool(key),
        "footer_services": footer_services, "footer_patients": footer_patients,
        "wa_link": "https://wa.me/" + c.WHATSAPP + "?text=" + quote(t["wa_hello"]),
        "doc_url": lambda i: link("doc:" + i),
        "svc_url": lambda s: link("svc:" + s),
        "doc_name": lambda i: DOC_BY_ID[i]["name"],
        "doctors": DOCTORS, "head": next(d for d in DOCTORS if d.get("head")),
        "consult_price": price_text(lang, "consult"),
        "meta": {"title": t["meta_title"], "desc": t["meta_desc"], "og_title": t["og_title"],
                 "og_image": SITE + "/assets/img/og-image.jpg", "og_w": 1200, "og_h": 630},
    }


def crumbs_for(lang, path, items):
    """items: [(key|None, name)] — охиргиси жорий саҳифа."""
    rel_c, abs_c = [], []
    for k, name in items:
        if k is None:
            rel_c.append((None, name))
            abs_c.append((SITE + path, name))
        else:
            rel_c.append((rel(path, page_path(k, lang)), name))
            abs_c.append((SITE + page_path(k, lang), name))
    return rel_c, abs_c


def render_home(env, lang):
    path = page_path("home", lang)
    ctx = base_context("home", lang, path)
    t = c.T[lang]
    price_map = PRICE
    ctx.update({
        "prices": [{"key": g, "rows": [{"key": k, "text": price_text(lang, k)} for k, _ in items]} for g, items in c.PRICE_GROUPS],
        "laser_prices": [price_text(lang, k) for _, k in c.LASER_ITEMS],
        "home_links": ss.HOME_SERVICE_LINKS, "laser_links": ss.LASER_LINKS,
        "team": [d for d in DOCTORS if not d.get("head")],
        "jsonld": dump([clinic_node(True, lang), website_node(),
                        {"@type": "WebPage", "@id": SITE + path + "#page", "url": SITE + path, "name": t["meta_title"],
                         "inLanguage": c.LANG_HTML[lang], "isPartOf": {"@id": WEBSITE_ID}, "about": {"@id": CLINIC_ID},
                         "dateModified": TODAY}]),
    })
    return path, env.get_template("home.html").render(**ctx)


def render_doctor(env, lang, d):
    key = "doc:" + d["id"]
    path = page_path(key, lang)
    t = c.T[lang]
    meta = sd.DOCTOR_META[d["id"]]
    dt = sd.DOCTOR_TEXT[d["id"]][lang]
    ctx = base_context(key, lang, path)
    who = meta["dat"] if lang == "ru" else meta["short"]
    faq = [(q.format(who=who), a.format(phone=c.PHONE_INTL, consult=fmt_price(PRICE["consult"])))
           for q, a in sd.DOCTOR_FAQ[lang]]
    crumbs, crumbs_abs = crumbs_for(lang, path, [("home", t["crumb_home"]), ("doctors", t["crumb_doctors"]), (None, d["name"])])
    doc_services = [{"url": ctx["svc_url"](s), "name": SVC_BY_SLUG[s][lang]["name"],
                     "price": price_text(lang, SVC_BY_SLUG[s]["from"])} for s in meta["services"]]
    # бошқа шифокорлар: аввал шу йўналишдагилар, кейин қолганлари (4 тагача)
    same = [o for o in DOCTORS if o["id"] != d["id"] and set(sd.DOCTOR_META[o["id"]]["services"]) & set(meta["services"])]
    rest = [o for o in DOCTORS if o["id"] != d["id"] and o not in same]
    other = (same + rest)[:4]
    img = SITE + "/assets/img/doctors/" + d["id"] + ".jpg"
    person_id = SITE + page_path(key, "ru") + "#person"
    person = {"@type": "Person", "@id": person_id, "name": d["name"], "jobTitle": t["roles"][d["id"]],
              "image": img, "url": SITE + path, "worksFor": {"@id": CLINIC_ID},
              "knowsAbout": dt["conditions"], "knowsLanguage": ["ru", "ky", "uz"]}
    if d.get("head"):
        person["alumniOf"] = {"@type": "CollegeOrUniversity", "name": "Ошский государственный университет"}
        person["hasCredential"] = [{"@type": "EducationalOccupationalCredential", "name": cap["ru"],
                                    "credentialCategory": "certificate"} for _, cap in c.CERTS]
    graph = [
        {"@type": "ProfilePage", "@id": SITE + path + "#page", "url": SITE + path, "name": dt["title"],
         "inLanguage": c.LANG_HTML[lang], "isPartOf": {"@id": WEBSITE_ID}, "mainEntity": {"@id": person_id},
         "dateModified": TODAY},
        person, clinic_node(), breadcrumbs_node(crumbs_abs), faq_node(faq),
    ]
    wa_text = t["wa_hello"] + "\n" + t["f_doctor"] + ": " + d["name"]
    ctx.update({
        "d": d, "dt": dt, "dt_items": dt.get("items", []), "show_consult": "urolog" not in meta["services"], "faq": faq, "crumbs": crumbs, "doc_services": doc_services, "other_doctors": other,
        "form_doctor": d["name"], "form_dir": meta["dir"], "form_title": t["doc_book"],
        "wa_link": "https://wa.me/" + c.WHATSAPP + "?text=" + quote(wa_text),
        "jsonld": dump(graph),
        "meta": {"title": dt["title"], "desc": dt["desc"], "og_title": d["name"], "og_type": "profile",
                 "og_image": img, "og_w": 640, "og_h": 800},
    })
    return path, env.get_template("doctor.html").render(**ctx)


def render_service(env, lang, s):
    key = "svc:" + s["slug"]
    path = page_path(key, lang)
    t = c.T[lang]
    st = s[lang]
    ctx = base_context(key, lang, path)
    crumbs, crumbs_abs = crumbs_for(lang, path, [("home", t["crumb_home"]), ("services", t["crumb_services"]), (None, st["name"])])
    graph = [
        {"@type": "MedicalWebPage", "@id": SITE + path + "#page", "url": SITE + path, "name": st["title"],
         "description": st["desc"], "inLanguage": c.LANG_HTML[lang], "isPartOf": {"@id": WEBSITE_ID},
         "about": {"@type": "MedicalCondition", "name": st["condition"]}, "audience": "https://schema.org/Patient",
         "publisher": {"@id": CLINIC_ID}, "dateModified": TODAY},
        clinic_node(), breadcrumbs_node(crumbs_abs), faq_node(st["faq"]),
    ]
    wa_text = t["wa_hello"] + "\n" + t["f_dir"] + ": " + st["name"]
    ctx.update({
        "s": s, "st": st, "faq": st["faq"], "crumbs": crumbs,
        "svc_prices": [{"name": t["price_items"][k], "text": price_text(lang, k)} for k in s["prices"]],
        "svc_doctors": [DOC_BY_ID[i] for i in s["doctors"]],
        "other_services": [{"url": ctx["svc_url"](o["slug"]), "name": o[lang]["name"], "icon": o["icon"]}
                           for o in ss.SERVICES if o["slug"] != s["slug"]],
        "form_service": st["name"], "form_dir": s["dir"],
        "wa_link": "https://wa.me/" + c.WHATSAPP + "?text=" + quote(wa_text),
        "jsonld": dump(graph),
        "meta": {"title": st["title"], "desc": st["desc"], "og_title": st["h1"], "og_type": "article",
                 "og_image": SITE + "/assets/img/og-image.jpg", "og_w": 1200, "og_h": 630},
    })
    return path, env.get_template("service.html").render(**ctx)


def render_doctors_index(env, lang):
    path = page_path("doctors", lang)
    t = c.T[lang]
    ix = sd.DOCTORS_INDEX[lang]
    ctx = base_context("doctors", lang, path)
    crumbs, crumbs_abs = crumbs_for(lang, path, [("home", t["crumb_home"]), (None, t["crumb_doctors"])])
    graph = [
        {"@type": "CollectionPage", "@id": SITE + path + "#page", "url": SITE + path, "name": ix["title"],
         "inLanguage": c.LANG_HTML[lang], "isPartOf": {"@id": WEBSITE_ID},
         "mainEntity": {"@type": "ItemList", "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "url": SITE + page_path("doc:" + d["id"], lang), "name": d["name"]}
             for i, d in enumerate(DOCTORS)]}},
        clinic_node(), breadcrumbs_node(crumbs_abs),
    ]
    ctx.update({"ix": ix, "crumbs": crumbs, "jsonld": dump(graph),
                "meta": dict(ctx["meta"], title=ix["title"], desc=ix["desc"], og_title=ix["h1"])})
    return path, env.get_template("doctors_index.html").render(**ctx)


def render_services_index(env, lang):
    path = page_path("services", lang)
    t = c.T[lang]
    ix = ss.SERVICES_INDEX[lang]
    ctx = base_context("services", lang, path)
    crumbs, crumbs_abs = crumbs_for(lang, path, [("home", t["crumb_home"]), (None, t["crumb_services"])])
    services_list = [{"url": ctx["svc_url"](s["slug"]), "name": s[lang]["name"], "card": s[lang]["card"],
                      "icon": s["icon"], "price": price_text(lang, s["from"])} for s in ss.SERVICES]
    graph = [
        {"@type": "CollectionPage", "@id": SITE + path + "#page", "url": SITE + path, "name": ix["title"],
         "inLanguage": c.LANG_HTML[lang], "isPartOf": {"@id": WEBSITE_ID},
         "mainEntity": {"@type": "ItemList", "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "url": SITE + page_path("svc:" + s["slug"], lang), "name": s[lang]["name"]}
             for i, s in enumerate(ss.SERVICES)]}},
        clinic_node(), breadcrumbs_node(crumbs_abs),
    ]
    ctx.update({"ix": ix, "crumbs": crumbs, "services_list": services_list, "jsonld": dump(graph),
                "meta": dict(ctx["meta"], title=ix["title"], desc=ix["desc"], og_title=ix["h1"])})
    return path, env.get_template("services_index.html").render(**ctx)


def render_404(env):
    ctx = base_context(None, "ru", "/", root_abs=True)
    t = c.T["ru"]
    ctx.update({"jsonld": None, "book_href": "/#book",
                "meta": dict(ctx["meta"], title=t["nf_title"] + " — УроМед", robots="noindex, follow")})
    return env.get_template("404.html").render(**ctx)


def write(path, html):
    out_dir = os.path.join(ROOT, path.strip("/"))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)


def main():
    env = make_env()
    count = 0
    for lang in LANGS:
        jobs = [lambda: render_home(env, lang), lambda: render_doctors_index(env, lang),
                lambda: render_services_index(env, lang)]
        jobs += [(lambda d=d: render_doctor(env, lang, d)) for d in DOCTORS]
        jobs += [(lambda s=s: render_service(env, lang, s)) for s in ss.SERVICES]
        for job in jobs:
            path, html = job()
            write(path, html)
            count += 1
    with open(os.path.join(ROOT, "404.html"), "w", encoding="utf-8") as f:
        f.write(render_404(env))

    urls = []
    for key in all_keys():
        for lang in LANGS:
            alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{c.LANG_HREFLANG[l]}" href="{SITE}{page_path(key, l)}"/>'
                           for l in LANGS)
            alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{page_path(key, "ru")}"/>'
            urls.append(f"  <url>\n    <loc>{SITE}{page_path(key, lang)}</loc>\n    <lastmod>{TODAY}</lastmod>{alts}\n  </url>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
                + "\n".join(urls) + "\n</urlset>\n")
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {SITE}/sitemap.xml\n")
    print(f"written {count} pages, 404.html, sitemap.xml ({len(urls)} urls), robots.txt")


if __name__ == "__main__":
    main()
