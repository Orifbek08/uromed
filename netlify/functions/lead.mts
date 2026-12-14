// УроМед — сайт формасидан келган заявкани Bitrix24 CRM га юборади (Netlify Function).
//
// Манзил: POST /api/lead (JSON ёки оддий форма).
// Созламалар Netlify → Project configuration → Environment variables да:
//   BITRIX_WEBHOOK        (махфий) https://<portal>.bitrix24.kz/rest/1/<код>/
//   BITRIX_ENTITY         deal (сделка, асосий) ёки lead (лид)
//   BITRIX_CATEGORY_ID    0 — асосий воронка (crm/deal/category/0/)
//   BITRIX_STAGE_ID       бўш — воронканинг биринчи босқичи
//   BITRIX_SOURCE_ID      WEBFORM — «CRM-форма»
//   BITRIX_ASSIGNED_BY_ID 1 — масъул: админ
// Фақат BITRIX_WEBHOOK мажбурий, қолганлари берилмаса юқоридаги қийматлар олинади.
//
// Натижа: телефон бўйича контакт топилса — унга боғланади, топилмаса янги контакт;
// кейин сделка (ёки лид). Bitrix жавоб бермаса — 502 қайтади, сайтда WhatsApp тугмаси чиқади,
// заявка эса функция логига ёзилади (Netlify → Logs → Functions → lead).
import type { Config, Context } from "@netlify/functions"

const SITE_NAME = "uromed-kg.com"
const ALLOWED_HOSTS = ["uromed-kg.com", "www.uromed-kg.com", "uromed12.netlify.app"]
const RATE_LIMIT = 5 // бир IP дан 10 дақиқада
const RATE_WINDOW_MS = 10 * 60 * 1000
const LANG_NAMES: Record<string, string> = { ru: "русский", ky: "кыргызский", "uz-Cyrl": "узбекский", uz: "узбекский" }

// Функция «иссиқ» турганда ишлайдиган оддий чеклов (тўлиқ кафолат эмас, лекин спамни камайтиради)
const hits = new Map<string, number[]>()

const json = (status: number, data: Record<string, unknown>) =>
  Response.json(data, { status, headers: { "Cache-Control": "no-store", "X-Robots-Tag": "noindex" } })

function clean(value: unknown, max: number): string {
  if (typeof value !== "string" && typeof value !== "number") return ""
  return String(value)
    .replace(/<[^>]*>/g, "")
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, "")
    .replace(/[ \t]+/g, " ")
    .trim()
    .slice(0, max)
}

/** Қирғизистон рақамлари: 0XXX XXX XXX → +996XXXXXXXXX; тўлиқ халқаро рақамга + қўшилади. */
function normalizePhone(raw: string, digits: string): string {
  if (digits.length === 10 && digits.startsWith("0")) return "+996" + digits.slice(1)
  if (digits.length === 12 && /^(996|998|992)/.test(digits)) return "+" + digits
  if (digits.length === 11 && digits.startsWith("7")) return "+" + digits
  return raw.trim().startsWith("+") ? "+" + digits : raw // ноаниқ форматни ўзгартирмаймиз
}

/** PHP http_build_query кўринишида: fields[PHONE][0][VALUE]=... */
function toQuery(params: Record<string, unknown>): string {
  const out = new URLSearchParams()
  const walk = (prefix: string, v: unknown) => {
    if (v === null || v === undefined) return
    if (Array.isArray(v)) v.forEach((item, i) => walk(`${prefix}[${i}]`, item))
    else if (typeof v === "object") for (const [k, val] of Object.entries(v as object)) walk(prefix ? `${prefix}[${k}]` : k, val)
    else out.append(prefix, String(v))
  }
  walk("", params)
  return out.toString()
}

async function b24(webhook: string, method: string, params: Record<string, unknown>) {
  const res = await fetch(webhook.replace(/\/+$/, "") + "/" + method + ".json", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
    body: toQuery(params),
    signal: AbortSignal.timeout(15000),
  })
  const data = await res.json().catch(() => null)
  if (!data || typeof data !== "object") throw new Error(`${method}: HTTP ${res.status}, not JSON`)
  if ("error" in data) throw new Error(`${method}: ${data.error} ${data.error_description ?? ""}`)
  return data as { result?: any }
}

export default async (req: Request, context: Context) => {
  if (req.method !== "POST") return json(405, { ok: false, error: "method" })

  const webhook = Netlify.env.get("BITRIX_WEBHOOK") ?? ""
  if (!webhook) {
    console.error("BITRIX_WEBHOOK is not set")
    return json(500, { ok: false, error: "not_configured" })
  }
  const entity = (Netlify.env.get("BITRIX_ENTITY") || "deal").toLowerCase()
  const categoryId = Number(Netlify.env.get("BITRIX_CATEGORY_ID") || 0)
  const stageId = Netlify.env.get("BITRIX_STAGE_ID") || ""
  const sourceId = Netlify.env.get("BITRIX_SOURCE_ID") || "WEBFORM"
  const assigned = Number(Netlify.env.get("BITRIX_ASSIGNED_BY_ID") || 1)

  // Фақат ўз сайтимиздан (ва Netlify preview манзилларидан) келган сўровлар
  const ownHost = new URL(req.url).host.toLowerCase()
  const source = req.headers.get("origin") || req.headers.get("referer") || ""
  let sourceHost = ""
  try { sourceHost = new URL(source).host.toLowerCase() } catch { /* бўш */ }
  const okHost = sourceHost !== "" && (sourceHost === ownHost || ALLOWED_HOSTS.includes(sourceHost) || sourceHost.endsWith("--uromed12.netlify.app"))
  if (!okHost) return json(403, { ok: false, error: "origin" })

  const isJson = (req.headers.get("content-type") || "").includes("application/json")
  let input: Record<string, any> = {}
  try {
    if (isJson) {
      const text = await req.text()
      if (text.length > 20000) return json(413, { ok: false, error: "too_large" })
      input = JSON.parse(text)
    } else {
      input = Object.fromEntries((await req.formData()).entries())
    }
  } catch {
    return json(400, { ok: false, error: "bad_request" })
  }
  if (!input || typeof input !== "object") return json(400, { ok: false, error: "bad_request" })

  const name = clean(input.name, 80)
  const phoneRaw = clean(input.phone, 24)
  const dir = clean(input.dir, 80)
  const comment = clean(input.comment, 1000)
  const doctor = clean(input.doctor, 120)
  const service = clean(input.service, 120)
  const lang = clean(input.lang, 10)
  const page = clean(input.page, 500)
  const referrer = clean(input.referrer, 500)
  const honeypot = clean(input.website, 200)
  const elapsed = Number(input.elapsed ?? 99999)
  const utmIn = input.utm && typeof input.utm === "object" ? input.utm : {}

  // Бот белгилари: яширин майдон тўлган ёки форма 2 сониядан тез юборилган — CRM га юборилмайди
  if (honeypot !== "" || (isJson && elapsed < 2000)) return json(200, { ok: true })

  const digits = phoneRaw.replace(/\D+/g, "")
  if (name.length < 2 || digits.length < 9 || digits.length > 15) return json(422, { ok: false, error: "validation" })
  const phone = normalizePhone(phoneRaw, digits)

  const ip = context.ip || "0"
  const now = Date.now()
  const recent = (hits.get(ip) || []).filter((t) => t > now - RATE_WINDOW_MS)
  if (recent.length >= RATE_LIMIT) return json(429, { ok: false, error: "too_many" })
  recent.push(now)
  hits.set(ip, recent)

  const lines = [
    `Имя: ${name}`,
    `Телефон: ${phone}${phone !== phoneRaw ? ` (введено: ${phoneRaw})` : ""}`,
    `Направление: ${dir || "—"}`,
  ]
  if (doctor) lines.push(`Врач: ${doctor}`)
  if (service) lines.push(`Страница услуги: ${service}`)
  if (comment) lines.push(`Комментарий: ${comment}`)
  lines.push(`Язык сайта: ${LANG_NAMES[lang] ?? (lang || "—")}`)
  if (page) lines.push(`Страница: ${page}`)
  if (referrer) lines.push(`Откуда пришёл: ${referrer}`)
  const comments = lines.join("\n")

  const title = `Заявка с сайта: ${doctor || dir || "запись на приём"}`
  const utm: Record<string, string> = {}
  for (const k of ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"]) {
    const v = clean(utmIn[k], 100)
    if (v) utm[k.toUpperCase()] = v
  }
  let pagePath = ""
  try { pagePath = page ? new URL(page).pathname : "" } catch { /* бўш */ }
  const sourceDescription = SITE_NAME + (pagePath ? ` — ${pagePath}` : "")
  const phoneField = [{ VALUE: phone, VALUE_TYPE: "MOBILE" }]

  try {
    let id = 0
    if (entity === "lead") {
      const res = await b24(webhook, "crm.lead.add", {
        fields: {
          TITLE: title, NAME: name, PHONE: phoneField, STATUS_ID: "NEW", SOURCE_ID: sourceId,
          SOURCE_DESCRIPTION: sourceDescription, ASSIGNED_BY_ID: assigned, OPENED: "Y", COMMENTS: comments, ...utm,
        },
        params: { REGISTER_SONET_EVENT: "Y" },
      })
      id = Number(res.result || 0)
    } else {
      // 1) Шу телефон билан контакт борми?
      let contactId = 0
      try {
        const dup = await b24(webhook, "crm.duplicate.findbycomm", { entity_type: "CONTACT", type: "PHONE", values: [phone] })
        const found = dup.result?.CONTACT
        if (Array.isArray(found) && found.length) contactId = Number(found[0])
      } catch (e) {
        console.warn("duplicate search failed:", (e as Error).message)
      }
      // 2) Йўқ бўлса — янги контакт
      if (!contactId) {
        const res = await b24(webhook, "crm.contact.add", {
          fields: {
            NAME: name, PHONE: phoneField, SOURCE_ID: sourceId, SOURCE_DESCRIPTION: sourceDescription,
            ASSIGNED_BY_ID: assigned, OPENED: "Y",
          },
          params: { REGISTER_SONET_EVENT: "N" },
        })
        contactId = Number(res.result || 0)
      }
      // 3) Сделка
      const fields: Record<string, unknown> = {
        TITLE: title, CATEGORY_ID: categoryId, SOURCE_ID: sourceId, SOURCE_DESCRIPTION: sourceDescription,
        ASSIGNED_BY_ID: assigned, OPENED: "Y", COMMENTS: comments, ...utm,
      }
      if (contactId) fields.CONTACT_ID = contactId
      if (stageId) fields.STAGE_ID = stageId
      const res = await b24(webhook, "crm.deal.add", { fields, params: { REGISTER_SONET_EVENT: "Y" } })
      id = Number(res.result || 0)
    }
    if (!id) throw new Error("empty id")
  } catch (e) {
    // Заявка йўқолмасин: функция логида қолади
    console.error("LEAD NOT SENT:", (e as Error).message, JSON.stringify({ name, phone, dir, doctor, comment, page }))
    return json(502, { ok: false, error: "crm" })
  }

  // JavaScript'сиз юборилган форма — ўша саҳифага қайтариш (фақат ўз сайтимиз ичида)
  if (!isJson) {
    let back = "/"
    try {
      const ref = new URL(req.headers.get("referer") || "")
      if (ref.host === ownHost || ALLOWED_HOSTS.includes(ref.host)) back = ref.pathname
    } catch { /* бўш */ }
    return new Response(null, { status: 303, headers: { Location: `${back}?sent=1#book` } })
  }
  return json(200, { ok: true })
}

export const config: Config = {
  path: "/api/lead",
  method: "POST",
}
