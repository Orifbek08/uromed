# uromed — «УроМед» клиникаси сайти (uromed-kg.com)

Қизил-Қия (Кызыл-Кыя), Маяковский кўчаси, 9 манзилидаги «УроМед» клиникасининг сайти. Асосий йўналиши урология ва лазер операциялари, шунингдек хирургия, ЛОР, УЗИ, неврология, терапия ва педиатрия.

Саҳифалар статик HTML, сайт Netlify'да (`uromed12`, GitHub'дан автоматик). Ёзилиш формаси Netlify Function орқали (`netlify/functions/lead.mts`) заявкани Bitrix24 га юборади.

## Саҳифалар (3 тилда: рус `/`, қирғиз `/ky/`, ўзбек `/uz/`)

| Саҳифа | Манзил |
| --- | --- |
| Бош саҳифа | `/` |
| Шифокорлар рўйхати | `/vrachi/` |
| Ҳар бир шифокор (9 та) | `/vrachi/orozaliev-kasymbek/`, `/vrachi/mamatov-nurbek/` … |
| Хизматлар рўйхати | `/uslugi/` |
| Ҳар бир хизмат (6 та) | `/uslugi/lazernoe-droblenie-kamnej/`, `/uslugi/adenoma-prostaty/`, `/uslugi/urolog/`, `/uslugi/khirurgiya/`, `/uslugi/lor/`, `/uslugi/uzi-i-gastroskopiya/` |

Жами 54 саҳифа + `404.html`.

## Тузилма

```
index.html, ky/, uz/, vrachi/, uslugi/, 404.html — тайёр саҳифалар (build.py ясайди, қўлда тузатманг)
sitemap.xml, robots.txt        — SEO (build.py ясайди)
netlify.toml                   — Netlify: фақат сайт файлларини dist/ га чиқаради, функциялар, сарлавҳалар
netlify/functions/lead.mts     — форма → Bitrix24 (/api/lead)
assets/styles.css, main.js     — дизайн, меню, форма, сертификатлар
assets/img/                    — логотип, шифокорлар, сертификатлар, og-image, favicon
tools/content.py               — умумий матнлар (3 тил), нархлар, шифокорлар рўйхати
tools/seo_doctors.py           — шифокор саҳифалари матнлари (title, description, матн, саволлар)
tools/seo_services.py          — хизмат саҳифалари матнлари
tools/templates/               — саҳифа шаблонлари
tools/build.py                 — барча саҳифаларни ясайди
```

## Матнни ўзгартириш

1. Керакли файлдаги матнни ўзгартиринг (`content.py`, `seo_doctors.py` ёки `seo_services.py`).
2. `pip install jinja2` (бир марта), сўнг `python3 tools/build.py`.
3. Ўзгарган файлларни commit қилинг ва хостингга юкланг.

## Ёзилиш формаси → Bitrix24

- Форма `POST /api/lead` га юборилади (`netlify/functions/lead.mts`). Функция Bitrix24 REST орқали:
  1. телефон бўйича мавжуд контактни қидиради (`crm.duplicate.findbycomm`), топилмаса янгисини яратади;
  2. **сделка** яратади: воронка `category/0` (асосий), манба `WEBFORM` («CRM-форма»), масъул — админ (ID 1);
  3. изоҳга исм, телефон, йўналиш, шифокор, саҳифа, тил ёзилади; UTM белгилари ўз майдонларига тушади.
- Webhook git'да йўқ: Netlify → Project configuration → Environment variables → `BITRIX_WEBHOOK`.
  Қўшимча (ихтиёрий): `BITRIX_ENTITY` (`deal` / `lead`), `BITRIX_CATEGORY_ID`, `BITRIX_STAGE_ID`, `BITRIX_SOURCE_ID`, `BITRIX_ASSIGNED_BY_ID`. Ўзгартирилгач — Deploys → Trigger deploy.
- Спамдан ҳимоя: яширин майдон, 2 сониядан тез юборилган форма, бошқа сайтдан келган сўров, бир IP дан 10 дақиқада 5 тадан ортиқ заявка.
- Bitrix24 жавоб бермаса: сайтда «WhatsApp орқали юбориш» тугмаси тайёр хабар билан чиқади, заявка эса Netlify → Logs → Functions → `lead` да `LEAD NOT SENT` қатори билан қолади.

## Домен (uromed-kg.com, ahost.uz)

1. Netlify → `uromed12` → Domain management → Add a domain → `uromed-kg.com` (www ҳам қўшилади).
2. ahost → Мои домены → uromed-kg.com → DNS-хостинг:
   - `A`, хост `@`, қиймат `75.2.60.5`
   - `CNAME`, хост `www`, қиймат `uromed12.netlify.app`
3. DNS тарқалгач (бир неча дақиқадан 24 соатгача) Netlify SSL сертификатни ўзи беради, www → асосий доменга ўзи йўналтиради.
4. Google Search Console: `https://uromed-kg.com/` HTML-файл билан тасдиқланган — `google68cc10e6c752c698.html` (илдизда). Бу файлни ўчирманг, акс ҳолда тасдиқ бекор бўлади. Sitemap: `https://uromed-kg.com/sitemap.xml`.

## SEO

- Ҳар бир саҳифада алоҳида Title ва Description, canonical, hreflang (ru, ky, uz, x-default), Open Graph.
- JSON-LD: `MedicalClinic` (бош саҳифа), `ProfilePage` + `Person` (шифокорлар), `MedicalWebPage` (хизматлар), `BreadcrumbList`, `FAQPage`.
- `sitemap.xml` да 54 манзил ва уларнинг тил муқобиллари.
- Ички ҳаволалар: хизмат ↔ шифокор ↔ бош саҳифа, футерда барча хизматлар.

## Дизайн

Тинч тиббий услуб: оқ фон, чуқур яшил-феруза `#14684f`, тўқ варианти `#0e4d3b`, юмшоқ фон `#f3f7f5`. Логотипнинг яшил (`#3e8a18`) ва қизил (`#d61420`) ранглари фақат кичик урғуларда. Сарлавҳалар Lora, матн Inter (иккаласида қирғиз ва ўзбек ҳарфлари бор).

Шифокорлар суратлари `assets/img/doctors/<фамилия>.jpg|webp` (640×800, 4:5).

## Дипломлар ва сертификатлар

Расмлар: `assets/img/certs/<id>.jpg` (катта) ва `<id>-thumb.webp/.jpg` (кичик). Рўйхат — `tools/content.py` даги `CERTS`. Бош саҳифада ва Орозалиев саҳифасида кўрсатилади.
Атайлаб қўйилмаган: 2019 йилги олий тоифа сертификати (муддати 21.02.2024 да тугаган), урологияга алоқаси йўқ конференциялар, диплом иловалари, меҳнат дафтарчаси.

## Ҳали тўлдириш керак

- [ ] **Нархлар** долларга ўгирилган прайсдан сомга қайта ҳисобланган (USD × 87,45). Асл прайс билан тасдиқлатиш керак.
- [ ] **Стоматолог** (Мурзапарова Айтигул) яширилган — лицензияда стоматология йўқ.
- [ ] **Кардиолог** маълумоти юборилмаган.
- [ ] **Шифокорлар тажрибаси ва маълумоти** фақат Орозалиевники бор. Бошқаларники келса, `seo_doctors.py` га қўшинг.
- [ ] **Клиника фотолари** йўқ: бино, ичкари, жиҳозлар.
- [x] **Харита**: Google Maps'даги «Мед.центр Уромед» аниқ нуқтаси қўйилди (`content.py` → `GEO`, `MAP_LINK`, `MAP_EMBED_TPL`; харита тили саҳифа тилига мос).
- [ ] **Бемор видеолари**: розилик олингунча фақат Instagram'га ҳавола.
- [ ] **Тиббиёт фанлари номзоди дипломи** ва амалдаги олий тоифа сертификати.
