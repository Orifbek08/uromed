<?php
/**
 * УроМед — сайт формасидан келган заявкани Bitrix24 CRM га юборади.
 *
 * Webhook манзили ва созламалар config.php да (git'га қўшилмайди).
 * Аввал сайт папкасидан бир поғона юқоридаги uromed-config.php қидирилади
 * (масалан, public_html ёнида) — у ерда сақлаш энг хавфсиз.
 *
 * Натижа: CRM да «Сделка» (ёки config'да 'entity' => 'lead' бўлса — «Лид»),
 * воронка category_id (0 — асосий), манба SOURCE_ID (WEBFORM — «CRM-форма»),
 * масъул assigned_by_id (1 — админ). Мижоз телефон бўйича топилса, янги контакт
 * яратилмайди — мавжуд контактга боғланади.
 */
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('X-Robots-Tag: noindex, nofollow');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

if (!function_exists('str_starts_with')) {
    function str_starts_with(string $h, string $n): bool { return strncmp($h, $n, strlen($n)) === 0; }
}
if (!function_exists('mb_substr')) {
    function mb_substr(string $s, int $start, ?int $len = null): string { return $len === null ? substr($s, $start) : substr($s, $start, $len); }
    function mb_strlen(string $s): int { return (int)preg_match_all('/./us', $s); }
}

function respond(int $code, array $data): void
{
    http_response_code($code);
    echo json_encode($data, JSON_UNESCAPED_UNICODE);
    exit;
}

// ---- Созламалар ------------------------------------------------------------

$config = null;
foreach ([dirname(__DIR__, 2) . '/uromed-config.php', __DIR__ . '/config.php'] as $file) {
    if (@is_file($file)) {
        $config = require $file;
        break;
    }
}
if (!is_array($config) || empty($config['webhook'])) {
    respond(500, ['ok' => false, 'error' => 'not_configured']);
}
$config += [
    'entity' => 'deal',
    'category_id' => 0,
    'stage_id' => null,
    'source_id' => 'WEBFORM',
    'assigned_by_id' => 1,
    'allowed_hosts' => [],
    'rate_limit' => [5, 600],
    'site_name' => 'uromed-kg.com',
];

// ---- Сўровни текшириш -----------------------------------------------------

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'POST') {
    header('Allow: POST');
    respond(405, ['ok' => false, 'error' => 'method']);
}

// Фақат ўз сайтимиздан келган сўровлар (бошқа сайтлардан спам юбормаслик учун)
$ownHost = strtolower(preg_replace('/:\d+$/', '', (string)($_SERVER['HTTP_HOST'] ?? '')));
$allowed = array_map('strtolower', (array)$config['allowed_hosts']);
$allowed[] = $ownHost;
$source = (string)($_SERVER['HTTP_ORIGIN'] ?? ($_SERVER['HTTP_REFERER'] ?? ''));
$sourceHost = strtolower((string)parse_url($source, PHP_URL_HOST));
if ($sourceHost === '' || !in_array($sourceHost, $allowed, true)) {
    respond(403, ['ok' => false, 'error' => 'origin']);
}

$isJson = stripos((string)($_SERVER['CONTENT_TYPE'] ?? ''), 'application/json') !== false;
$raw = file_get_contents('php://input', false, null, 0, 20000);
$in = $isJson ? json_decode((string)$raw, true) : $_POST;
if (!is_array($in)) {
    respond(400, ['ok' => false, 'error' => 'bad_request']);
}

function clean($value, int $max): string
{
    $s = is_scalar($value) ? (string)$value : '';
    $s = strip_tags($s);
    $s = preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/u', '', $s) ?? '';
    $s = trim(preg_replace('/[ \t]+/u', ' ', $s) ?? '');
    return mb_substr($s, 0, $max);
}

$name = clean($in['name'] ?? '', 80);
$phoneRaw = clean($in['phone'] ?? '', 24);
$dir = clean($in['dir'] ?? '', 80);
$comment = clean($in['comment'] ?? '', 1000);
$doctor = clean($in['doctor'] ?? '', 120);
$service = clean($in['service'] ?? '', 120);
$lang = clean($in['lang'] ?? '', 10);
$page = clean($in['page'] ?? '', 500);
$referrer = clean($in['referrer'] ?? '', 500);
$honeypot = clean($in['website'] ?? '', 200);
$elapsed = (int)($in['elapsed'] ?? 99999);
$utmIn = is_array($in['utm'] ?? null) ? $in['utm'] : [];

// Бот белгилари: яширин майдон тўлдирилган ёки форма 2 сониядан тез юборилган.
// Ботга «муваффақият» қайтарамиз, лекин CRM га ҳеч нарса юборилмайди.
if ($honeypot !== '' || ($isJson && $elapsed < 2000)) {
    respond(200, ['ok' => true]);
}

$digits = preg_replace('/\D+/', '', $phoneRaw) ?? '';
if (mb_strlen($name) < 2 || strlen($digits) < 9 || strlen($digits) > 15) {
    respond(422, ['ok' => false, 'error' => 'validation']);
}

/** Қирғизистон рақамлари: 0XXX XXX XXX -> +996XXXXXXXXX; тўлиқ халқаро рақамга + қўшилади. */
function normalize_phone(string $raw, string $digits): string
{
    if (strlen($digits) === 10 && $digits[0] === '0') {
        return '+996' . substr($digits, 1);
    }
    if (strlen($digits) === 12 && (str_starts_with($digits, '996') || str_starts_with($digits, '998') || str_starts_with($digits, '992'))) {
        return '+' . $digits;
    }
    if (strlen($digits) === 11 && str_starts_with($digits, '7')) {
        return '+' . $digits;
    }
    return str_starts_with(trim($raw), '+') ? '+' . $digits : $raw; // ноаниқ форматни ўзгартирмаймиз
}
$phone = normalize_phone($phoneRaw, $digits);

// ---- Бир IP дан кўп заявкани чеклаш ------------------------------------------

[$limit, $window] = $config['rate_limit'];
$ip = (string)($_SERVER['REMOTE_ADDR'] ?? '0');
$rlFile = rtrim(sys_get_temp_dir(), '/') . '/uromed_rl_' . sha1($ip . '|' . $config['webhook']) . '.json';
$now = time();
$hits = [];
if (@is_file($rlFile)) {
    $hits = array_filter((array)json_decode((string)@file_get_contents($rlFile), true), fn($ts) => is_int($ts) && $ts > $now - $window);
}
if (count($hits) >= $limit) {
    respond(429, ['ok' => false, 'error' => 'too_many']);
}
$hits[] = $now;
@file_put_contents($rlFile, json_encode(array_values($hits)), LOCK_EX);

// ---- Bitrix24 REST ----------------------------------------------------------

function b24(string $webhook, string $method, array $params): array
{
    $url = rtrim($webhook, '/') . '/' . $method . '.json';
    $body = http_build_query($params);
    if (function_exists('curl_init')) {
        $ch = curl_init($url);
        curl_setopt_array($ch, [
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => $body,
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_CONNECTTIMEOUT => 7,
            CURLOPT_TIMEOUT => 15,
            CURLOPT_HTTPHEADER => ['Accept: application/json', 'Content-Type: application/x-www-form-urlencoded'],
        ]);
        $res = curl_exec($ch);
        $err = curl_error($ch);
        $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
    } else {
        $ctx = stream_context_create(['http' => [
            'method' => 'POST', 'timeout' => 15, 'ignore_errors' => true,
            'header' => "Content-Type: application/x-www-form-urlencoded\r\nAccept: application/json\r\n",
            'content' => $body,
        ]]);
        $res = @file_get_contents($url, false, $ctx);
        $err = $res === false ? 'http request failed' : '';
        $code = 0;
        if (isset($http_response_header[0]) && preg_match('/\s(\d{3})\s/', $http_response_header[0], $m)) {
            $code = (int)$m[1];
        }
    }
    if ($res === false || $res === '') {
        throw new RuntimeException("$method: $err");
    }
    $json = json_decode((string)$res, true);
    if (!is_array($json)) {
        throw new RuntimeException("$method: HTTP $code, not JSON");
    }
    if (isset($json['error'])) {
        throw new RuntimeException("$method: " . $json['error'] . ' ' . ($json['error_description'] ?? ''));
    }
    return $json;
}

$langNames = ['ru' => 'русский', 'ky' => 'кыргызский', 'uz-Cyrl' => 'узбекский', 'uz' => 'узбекский'];
$lines = [
    'Имя: ' . $name,
    'Телефон: ' . $phone . ($phone !== $phoneRaw ? ' (введено: ' . $phoneRaw . ')' : ''),
    'Направление: ' . ($dir ?: '—'),
];
if ($doctor !== '') $lines[] = 'Врач: ' . $doctor;
if ($service !== '') $lines[] = 'Страница услуги: ' . $service;
if ($comment !== '') $lines[] = 'Комментарий: ' . $comment;
$lines[] = 'Язык сайта: ' . ($langNames[$lang] ?? ($lang ?: '—'));
if ($page !== '') $lines[] = 'Страница: ' . $page;
if ($referrer !== '') $lines[] = 'Откуда пришёл: ' . $referrer;
$comments = implode("\n", $lines);

$title = 'Заявка с сайта: ' . ($doctor !== '' ? $doctor : ($dir ?: 'запись на приём'));
$utm = [];
foreach (['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'] as $k) {
    $v = clean($utmIn[$k] ?? '', 100);
    if ($v !== '') $utm[strtoupper($k)] = $v;
}
$sourceDescription = $config['site_name'] . ($page !== '' ? ' — ' . (string)parse_url($page, PHP_URL_PATH) : '');

$webhook = (string)$config['webhook'];
$assigned = (int)$config['assigned_by_id'];
$phoneField = [['VALUE' => $phone, 'VALUE_TYPE' => 'MOBILE']];

try {
    if ($config['entity'] === 'lead') {
        $fields = [
            'TITLE' => $title, 'NAME' => $name, 'PHONE' => $phoneField, 'STATUS_ID' => 'NEW',
            'SOURCE_ID' => $config['source_id'], 'SOURCE_DESCRIPTION' => $sourceDescription,
            'ASSIGNED_BY_ID' => $assigned, 'OPENED' => 'Y', 'COMMENTS' => $comments,
        ] + $utm;
        $res = b24($webhook, 'crm.lead.add', ['fields' => $fields, 'params' => ['REGISTER_SONET_EVENT' => 'Y']]);
        $id = (int)($res['result'] ?? 0);
    } else {
        // 1) Шу телефон билан контакт борми?
        $contactId = 0;
        try {
            $dup = b24($webhook, 'crm.duplicate.findbycomm', ['entity_type' => 'CONTACT', 'type' => 'PHONE', 'values' => [$phone]]);
            $found = $dup['result']['CONTACT'] ?? [];
            if (is_array($found) && $found) {
                $contactId = (int)$found[0];
            }
        } catch (Throwable $e) {
            // қидириш ишламаса ҳам заявка йўқолмасин — янги контакт яратамиз
        }
        // 2) Йўқ бўлса — янги контакт
        if ($contactId === 0) {
            $res = b24($webhook, 'crm.contact.add', ['fields' => [
                'NAME' => $name, 'PHONE' => $phoneField, 'SOURCE_ID' => $config['source_id'],
                'SOURCE_DESCRIPTION' => $sourceDescription, 'ASSIGNED_BY_ID' => $assigned, 'OPENED' => 'Y',
            ], 'params' => ['REGISTER_SONET_EVENT' => 'N']]);
            $contactId = (int)($res['result'] ?? 0);
        }
        // 3) Сделка
        $fields = [
            'TITLE' => $title, 'CATEGORY_ID' => (int)$config['category_id'], 'SOURCE_ID' => $config['source_id'],
            'SOURCE_DESCRIPTION' => $sourceDescription, 'ASSIGNED_BY_ID' => $assigned, 'OPENED' => 'Y',
            'COMMENTS' => $comments,
        ] + $utm;
        if ($contactId > 0) $fields['CONTACT_ID'] = $contactId;
        if (!empty($config['stage_id'])) $fields['STAGE_ID'] = $config['stage_id'];
        $res = b24($webhook, 'crm.deal.add', ['fields' => $fields, 'params' => ['REGISTER_SONET_EVENT' => 'Y']]);
        $id = (int)($res['result'] ?? 0);
    }
    if ($id <= 0) {
        throw new RuntimeException('empty id');
    }
} catch (Throwable $e) {
    // Заявка йўқолмаслиги учун файлга ёзиб қўямиз. Файл .php — браузерда очилса,
    // биринчи қатордаги код ишлаб, ҳеч нарса кўрсатмайди (Apache ҳам, Nginx ҳам).
    $dirPath = __DIR__ . '/data';
    if (!is_dir($dirPath)) @mkdir($dirPath, 0750, true);
    $logFile = $dirPath . '/failed-leads.php';
    if (!@is_file($logFile)) {
        @file_put_contents($logFile, "<?php http_response_code(404); exit; ?>\n");
    }
    @file_put_contents($logFile, json_encode([
        'time' => date('c'), 'error' => $e->getMessage(), 'name' => $name, 'phone' => $phone,
        'dir' => $dir, 'doctor' => $doctor, 'comment' => $comment, 'page' => $page,
    ], JSON_UNESCAPED_UNICODE) . "\n", FILE_APPEND | LOCK_EX);
    respond(502, ['ok' => false, 'error' => 'crm']);
}

// JavaScript'сиз юборилган формага — ўша саҳифага қайтариш (фақат ўз сайтимиз ичида)
if (!$isJson) {
    $refPath = (string)parse_url((string)($_SERVER['HTTP_REFERER'] ?? ''), PHP_URL_PATH);
    $back = ($refPath !== '' && $refPath[0] === '/' && !str_starts_with($refPath, '//')) ? $refPath : '/';
    header('Location: ' . $back . '?sent=1#book', true, 303);
    exit;
}
respond(200, ['ok' => true]);
