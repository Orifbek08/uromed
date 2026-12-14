<?php
/**
 * Намуна. Нусха олинг: config.php (ёки сайт папкасидан юқорида uromed-config.php)
 * ва webhook манзилини ёзинг. config.php git'га қўшилмайди.
 */
return [
    // Bitrix24 → Разработчикам → Другое → Входящий вебхук (ҳуқуқ: CRM)
    'webhook' => 'https://YOUR-PORTAL.bitrix24.kz/rest/1/XXXXXXXXXXXXXXXX/',
    'entity' => 'deal',          // 'deal' — сделка, 'lead' — лид
    'category_id' => 0,          // воронка: 0 — асосий (crm/deal/category/0/)
    'stage_id' => null,          // null — воронканинг биринчи босқичи
    'source_id' => 'WEBFORM',    // «CRM-форма»
    'assigned_by_id' => 1,       // масъул: админ (ID 1)
    'allowed_hosts' => ['uromed-kg.com', 'www.uromed-kg.com'],
    'rate_limit' => [5, 600],    // бир IP дан 10 дақиқада 5 тадан кўп эмас
    'site_name' => 'uromed-kg.com',
];
