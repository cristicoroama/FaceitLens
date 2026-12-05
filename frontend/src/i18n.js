/* Translated titles, descriptions and landing copy.
 *
 * Why these three languages: 74% of the closest competitor's organic traffic
 * comes from Russia, Ukraine and Poland, and the Russian term "фейсит анализ"
 * alone carries ~27k searches a month with nobody ranking well for it. This is
 * the least contested traffic available to this site.
 *
 * Why not the whole UI: Google decides a page's language from its visible
 * content, so a Russian <title> over an English page gets classified English
 * and never ranks for Russian queries. What it does NOT need is every button
 * translated — these communities read English interfaces fine, they just
 * search in their own language. So each locale gets real translated headings
 * and intro copy, and the interface stays English.
 *
 * Register: deliberately the words players actually type. "смурф" not
 * "альтернативный аккаунт", "винрейт" not "процент побед". Searching happens
 * in slang; translating it into textbook prose would miss the query.
 *
 * Codes are ISO 639-1, which is what hreflang requires — Ukrainian is "uk",
 * not "ua" (that's the country code, and Google ignores hreflang tags that
 * use it).
 */

import { SHELL_UI } from "./i18n-shell.js";

export const DEFAULT_LOCALE = "en";
export const LOCALES = ["ru", "pl", "uk"];
export const ALL_LOCALES = [DEFAULT_LOCALE, ...LOCALES];

export const LOCALE_NAMES = {
  en: "English",
  ru: "Русский",
  pl: "Polski",
  uk: "Українська",
};

/* Prefix for a locale's URLs. English stays at the root so existing links,
   rankings and shares keep working. */
export function localePath(locale, path = "/") {
  const clean = path.startsWith("/") ? path : `/${path}`;
  if (locale === DEFAULT_LOCALE) return clean;
  return clean === "/" ? `/${locale}` : `/${locale}${clean}`;
}

/** Strip a locale prefix off a path. "/ru/faq" -> { locale: "ru", path: "/faq" } */
export function splitLocale(pathname) {
  const m = String(pathname).match(/^\/(ru|pl|uk)(\/.*)?$/);
  if (!m) return { locale: DEFAULT_LOCALE, path: pathname || "/" };
  return { locale: m[1], path: m[2] || "/" };
}

/* ---------------- Landing copy ---------------- */

export const HERO = {
  en: {
    titleLead: "Scan any",
    titleEm: "CS2 player",
    sub: "ELO, stats and match history for any FACEIT player — plus a trust score that tells you who you're really up against.",
    placeholder: "FACEIT nickname, Steam ID or profile link",
    search: "Search",
    live: "players in CS2 right now",
  },
  ru: {
    titleLead: "Анализ любого",
    titleEm: "игрока CS2",
    sub: "Эло, статистика и история матчей любого игрока FACEIT — плюс оценка аккаунта, которая показывает, кто перед вами на самом деле: смурф, новый аккаунт или честный игрок.",
    placeholder: "Ник FACEIT, Steam ID или ссылка на профиль",
    search: "Найти",
    live: "игроков в CS2 прямо сейчас",
  },
  pl: {
    titleLead: "Sprawdź dowolnego",
    titleEm: "gracza CS2",
    sub: "ELO, statystyki i historia meczów każdego gracza FACEIT — plus ocena konta, która pokazuje, z kim naprawdę grasz: smurf, świeże konto czy uczciwy gracz.",
    placeholder: "Nick FACEIT, Steam ID lub link do profilu",
    search: "Szukaj",
    live: "graczy w CS2 w tej chwili",
  },
  uk: {
    titleLead: "Аналіз будь-якого",
    titleEm: "гравця CS2",
    sub: "Ело, статистика та історія матчів будь-якого гравця FACEIT — плюс оцінка акаунта, яка показує, хто перед вами насправді: смурф, новий акаунт чи чесний гравець.",
    placeholder: "Нік FACEIT, Steam ID або посилання на профіль",
    search: "Пошук",
    live: "гравців у CS2 просто зараз",
  },
};

/* ---------------- Interface strings ----------------
 *
 * The navigation, tabs and footer: the chrome that surrounds every page, so
 * translating it is what makes the site read as translated at all. Page bodies
 * (the FAQ text, the legal pages, the copy inside each tool) are still English
 * — that is a much larger job and it is listed in DEPLOY.md.
 *
 * English is the fallback for every key, so a missing translation shows the
 * English word rather than a blank or a key name.
 */
export const UI = {
  en: {
    "nav.leaderboards": "Leaderboards", "nav.tools": "Tools", "nav.live": "Live",
    "nav.pros": "Pros", "nav.more": "More", "nav.new": "New",
    "nav.europe": "Europe", "nav.northAmerica": "North America",
    "nav.southAmerica": "South America", "nav.southeastAsia": "Southeast Asia",
    "nav.oceania": "Oceania", "nav.worldMap": "World Map",
    "nav.matchRoom": "Match Room", "nav.compare": "Compare", "nav.squad": "Squad",
    "nav.hubs": "Hubs", "nav.teams": "Teams", "nav.competitions": "Competitions",
    "nav.watchlist": "Watchlist", "nav.faceitStatus": "FACEIT Status",
    "nav.steamStatus": "Steam / CS2 Status", "nav.recentBans": "Recent Bans",
    "nav.proSettings": "Pro Settings", "nav.proGuesser": "ProGuesser",
    "nav.minigames": "Minigames", "nav.apiDocs": "API Docs",
    "nav.whatsNew": "What's New", "nav.faq": "FAQ", "nav.feedback": "Feedback", "nav.overlay": "Stream Overlay",
    "hint.europe": "The biggest ladder on FACEIT",
    "hint.worldMap": "Which countries the top players come from",
    "hint.matchRoom": "Scout all 10 players in a lobby",
    "nav.pickem": "Major Pick'em", "hint.pickem": "Predict the Major with your friends",
    "nav.discordbot": "Discord bot", "hint.discordbot": "ELO, stats and level roles in your server",
    "nav.smurf": "Smurf checker", "hint.smurf": "Check a lobby or account for smurfs",
    "nav.elocheck": "ELO checker", "hint.elocheck": "Any player's ELO and level",
    "nav.levels": "FACEIT levels", "hint.levels": "ELO ranges and next-level calculator",
    "hint.compare": "Up to 5 players, head to head",
    "hint.squad": "Look up your whole team at once",
    "hint.hubs": "Find a community and see who plays there",
    "hint.teams": "Rosters and records — NAVI, FaZe, anyone",
    "hint.competitions": "Championships, tournaments and brackets",
    "hint.watchlist": "Track players you care about",
    "hint.faceitStatus": "Is FACEIT down right now?",
    "hint.steamStatus": "Steam and CS2 servers, live",
    "hint.recentBans": "Who just got banned",
    "hint.proSettings": "Crosshairs, sens and gear for 180+ pros",
    "hint.proGuesser": "Daily guess-the-pro game",
    "hint.minigames": "CS2 quizzes and trivia",
    "hint.apiDocs": "Free REST API", "hint.whatsNew": "Changelog",
    "hint.faq": "How the numbers actually work",
    "hint.feedback": "Report a bug, request a feature",
    "hint.overlay": "Live ELO card for OBS — free",
    "chrome.menu": "Menu", "chrome.close": "Close", "chrome.community": "Community",
    "nav.support": "Support", "hint.support": "Tickets and API access",
    "chrome.joinDiscord": "Join our Discord", "chrome.openMenu": "Open menu",
    "chrome.closeMenu": "Close menu", "chrome.searchPlayer": "Search player…",
    "chrome.news": "News", "chrome.status": "Status", "chrome.language": "Language",
    "tab.overview": "Overview", "tab.matches": "Matches", "tab.maps": "Maps", "tab.inventory": "Inventory",
    "tab.hubs": "Hubs", "tab.highlights": "Highlights", "tab.season": "Season", "tab.analysis": "Analysis",
    "tab.activity": "Activity", "tab.compare": "Compare", "tab.bans": "Bans",
    "tab.trust": "Trust", "tab.leetify": "Leetify", "tab.csrep": "CSRep",
    "tab.clips": "Clips", "tab.hltv": "HLTV Stats", "tab.teammates": "Teammates",
    "tab.steam": "Steam", "tab.met": "Have We Met?", "tab.nicknames": "Nicknames",
    "foot.faq": "FAQ", "foot.privacy": "Privacy", "foot.terms": "Terms",
    "foot.api": "API", "foot.feedback": "Feedback",
  },

  ru: {
    "nav.leaderboards": "Рейтинги", "nav.tools": "Инструменты", "nav.live": "Онлайн",
    "nav.pros": "Про", "nav.more": "Ещё", "nav.new": "Новое",
    "nav.europe": "Европа", "nav.northAmerica": "Северная Америка",
    "nav.southAmerica": "Южная Америка", "nav.southeastAsia": "Юго-Восточная Азия",
    "nav.oceania": "Океания", "nav.worldMap": "Карта мира",
    "nav.matchRoom": "Матчрум", "nav.compare": "Сравнение", "nav.squad": "Состав",
    "nav.hubs": "Хабы", "nav.teams": "Команды", "nav.competitions": "Турниры",
    "nav.watchlist": "Наблюдение", "nav.faceitStatus": "Статус FACEIT",
    "nav.steamStatus": "Статус Steam / CS2", "nav.recentBans": "Последние баны",
    "nav.proSettings": "Настройки про", "nav.proGuesser": "ProGuesser",
    "nav.minigames": "Мини-игры", "nav.apiDocs": "Документация API",
    "nav.whatsNew": "Что нового", "nav.faq": "FAQ", "nav.feedback": "Обратная связь", "nav.overlay": "Оверлей для стрима",
    "hint.europe": "Самый большой рейтинг на FACEIT",
    "hint.worldMap": "Из каких стран лучшие игроки",
    "hint.matchRoom": "Проверьте всех 10 игроков в лобби",
    "hint.compare": "До 5 игроков, один на один",
    "hint.squad": "Вся команда сразу",
    "hint.hubs": "Найдите сообщество и посмотрите, кто там играет",
    "hint.teams": "Составы и результаты — NAVI, FaZe, любая",
    "hint.competitions": "Чемпионаты, турниры и сетки",
    "hint.watchlist": "Следите за нужными игроками",
    "hint.faceitStatus": "Не лежит ли FACEIT прямо сейчас?",
    "hint.steamStatus": "Серверы Steam и CS2, в реальном времени",
    "hint.recentBans": "Кого только что забанили",
    "hint.proSettings": "Прицелы, сенса и девайсы 180+ про",
    "hint.proGuesser": "Ежедневная игра «угадай про»",
    "hint.minigames": "Квизы и викторины по CS2",
    "hint.apiDocs": "Бесплатное REST API", "hint.whatsNew": "Список изменений",
    "hint.faq": "Как на самом деле считаются цифры",
    "hint.feedback": "Сообщить об ошибке, предложить функцию",
    "hint.overlay": "Живая карточка ELO для OBS — бесплатно",
    "chrome.menu": "Меню", "chrome.close": "Закрыть", "chrome.community": "Сообщество",
    "nav.support": "Поддержка", "hint.support": "Тикеты и доступ к API",
    "chrome.joinDiscord": "Наш Discord", "chrome.openMenu": "Открыть меню",
    "chrome.closeMenu": "Закрыть меню", "chrome.searchPlayer": "Поиск игрока…",
    "chrome.news": "Новости", "chrome.status": "Статус", "chrome.language": "Язык",
    "tab.overview": "Обзор", "tab.matches": "Матчи", "tab.maps": "Карты", "tab.inventory": "Инвентарь",
    "tab.hubs": "Хабы", "tab.highlights": "Рекорды", "tab.season": "Сезон", "tab.analysis": "Анализ",
    "tab.activity": "Активность", "tab.compare": "Сравнить", "tab.bans": "Баны",
    "tab.trust": "Доверие", "tab.leetify": "Leetify", "tab.csrep": "CSRep",
    "tab.clips": "Клипы", "tab.hltv": "Статистика HLTV", "tab.teammates": "Тиммейты",
    "tab.steam": "Steam", "tab.met": "Мы играли вместе?", "tab.nicknames": "Ники",
    "foot.faq": "FAQ", "foot.privacy": "Конфиденциальность", "foot.terms": "Условия",
    "foot.api": "API", "foot.feedback": "Обратная связь",
  },

  pl: {
    "nav.leaderboards": "Rankingi", "nav.tools": "Narzędzia", "nav.live": "Na żywo",
    "nav.pros": "Pro", "nav.more": "Więcej", "nav.new": "Nowość",
    "nav.europe": "Europa", "nav.northAmerica": "Ameryka Północna",
    "nav.southAmerica": "Ameryka Południowa", "nav.southeastAsia": "Azja Południowo-Wschodnia",
    "nav.oceania": "Oceania", "nav.worldMap": "Mapa świata",
    "nav.matchRoom": "Match Room", "nav.compare": "Porównaj", "nav.squad": "Skład",
    "nav.hubs": "Huby", "nav.teams": "Drużyny", "nav.competitions": "Turnieje",
    "nav.watchlist": "Obserwowani", "nav.faceitStatus": "Status FACEIT",
    "nav.steamStatus": "Status Steam / CS2", "nav.recentBans": "Ostatnie bany",
    "nav.proSettings": "Ustawienia pro", "nav.proGuesser": "ProGuesser",
    "nav.minigames": "Minigry", "nav.apiDocs": "Dokumentacja API",
    "nav.whatsNew": "Co nowego", "nav.faq": "FAQ", "nav.feedback": "Opinie", "nav.overlay": "Nakładka na stream",
    "hint.europe": "Największy ranking na FACEIT",
    "hint.worldMap": "Z jakich krajów są najlepsi gracze",
    "hint.matchRoom": "Prześwietl wszystkich 10 graczy w lobby",
    "hint.compare": "Do 5 graczy, jeden na jednego",
    "hint.squad": "Cała drużyna naraz",
    "hint.hubs": "Znajdź społeczność i zobacz, kto tam gra",
    "hint.teams": "Składy i wyniki — NAVI, FaZe, dowolna",
    "hint.competitions": "Mistrzostwa, turnieje i drabinki",
    "hint.watchlist": "Śledź graczy, na których ci zależy",
    "hint.faceitStatus": "Czy FACEIT nie działa w tej chwili?",
    "hint.steamStatus": "Serwery Steam i CS2, na żywo",
    "hint.recentBans": "Kogo właśnie zbanowano",
    "hint.proSettings": "Celowniki, czułość i sprzęt 180+ zawodowców",
    "hint.proGuesser": "Codzienna gra „zgadnij pro”",
    "hint.minigames": "Quizy i ciekawostki o CS2",
    "hint.apiDocs": "Darmowe API REST", "hint.whatsNew": "Lista zmian",
    "hint.faq": "Jak naprawdę liczone są te liczby",
    "hint.feedback": "Zgłoś błąd, zaproponuj funkcję",
    "hint.overlay": "Karta ELO na żywo dla OBS — za darmo",
    "chrome.menu": "Menu", "chrome.close": "Zamknij", "chrome.community": "Społeczność",
    "nav.support": "Wsparcie", "hint.support": "Zgłoszenia i dostęp do API",
    "chrome.joinDiscord": "Nasz Discord", "chrome.openMenu": "Otwórz menu",
    "chrome.closeMenu": "Zamknij menu", "chrome.searchPlayer": "Szukaj gracza…",
    "chrome.news": "Newsy", "chrome.status": "Status", "chrome.language": "Język",
    "tab.overview": "Przegląd", "tab.matches": "Mecze", "tab.maps": "Mapy", "tab.inventory": "Ekwipunek",
    "tab.hubs": "Huby", "tab.highlights": "Rekordy", "tab.season": "Sezon", "tab.analysis": "Analiza",
    "tab.activity": "Aktywność", "tab.compare": "Porównaj", "tab.bans": "Bany",
    "tab.trust": "Zaufanie", "tab.leetify": "Leetify", "tab.csrep": "CSRep",
    "tab.clips": "Klipy", "tab.hltv": "Statystyki HLTV", "tab.teammates": "Koledzy",
    "tab.steam": "Steam", "tab.met": "Graliśmy razem?", "tab.nicknames": "Nicki",
    "foot.faq": "FAQ", "foot.privacy": "Prywatność", "foot.terms": "Regulamin",
    "foot.api": "API", "foot.feedback": "Opinie",
  },

  uk: {
    "nav.leaderboards": "Рейтинги", "nav.tools": "Інструменти", "nav.live": "Онлайн",
    "nav.pros": "Про", "nav.more": "Ще", "nav.new": "Нове",
    "nav.europe": "Європа", "nav.northAmerica": "Північна Америка",
    "nav.southAmerica": "Південна Америка", "nav.southeastAsia": "Південно-Східна Азія",
    "nav.oceania": "Океанія", "nav.worldMap": "Карта світу",
    "nav.matchRoom": "Матчрум", "nav.compare": "Порівняння", "nav.squad": "Склад",
    "nav.hubs": "Хаби", "nav.teams": "Команди", "nav.competitions": "Турніри",
    "nav.watchlist": "Спостереження", "nav.faceitStatus": "Статус FACEIT",
    "nav.steamStatus": "Статус Steam / CS2", "nav.recentBans": "Останні бани",
    "nav.proSettings": "Налаштування про", "nav.proGuesser": "ProGuesser",
    "nav.minigames": "Міні-ігри", "nav.apiDocs": "Документація API",
    "nav.whatsNew": "Що нового", "nav.faq": "FAQ", "nav.feedback": "Зворотний зв'язок", "nav.overlay": "Оверлей для стріму",
    "hint.europe": "Найбільший рейтинг на FACEIT",
    "hint.worldMap": "З яких країн найкращі гравці",
    "hint.matchRoom": "Перевірте всіх 10 гравців у лобі",
    "hint.compare": "До 5 гравців, один на один",
    "hint.squad": "Уся команда одразу",
    "hint.hubs": "Знайдіть спільноту й подивіться, хто там грає",
    "hint.teams": "Склади та результати — NAVI, FaZe, будь-яка",
    "hint.competitions": "Чемпіонати, турніри та сітки",
    "hint.watchlist": "Стежте за потрібними гравцями",
    "hint.faceitStatus": "Чи не лежить FACEIT просто зараз?",
    "hint.steamStatus": "Сервери Steam і CS2, у реальному часі",
    "hint.recentBans": "Кого щойно забанили",
    "hint.proSettings": "Приціли, сенса та девайси 180+ про",
    "hint.proGuesser": "Щоденна гра «вгадай про»",
    "hint.minigames": "Квізи та вікторини з CS2",
    "hint.apiDocs": "Безкоштовне REST API", "hint.whatsNew": "Список змін",
    "hint.faq": "Як насправді рахуються цифри",
    "hint.feedback": "Повідомити про помилку, запропонувати функцію",
    "hint.overlay": "Жива картка ELO для OBS — безкоштовно",
    "chrome.menu": "Меню", "chrome.close": "Закрити", "chrome.community": "Спільнота",
    "nav.support": "Підтримка", "hint.support": "Тікети та доступ до API",
    "chrome.joinDiscord": "Наш Discord", "chrome.openMenu": "Відкрити меню",
    "chrome.closeMenu": "Закрити меню", "chrome.searchPlayer": "Пошук гравця…",
    "chrome.news": "Новини", "chrome.status": "Статус", "chrome.language": "Мова",
    "tab.overview": "Огляд", "tab.matches": "Матчі", "tab.maps": "Карти", "tab.inventory": "Інвентар",
    "tab.hubs": "Хаби", "tab.highlights": "Рекорди", "tab.season": "Сезон", "tab.analysis": "Анализ",
    "tab.activity": "Активність", "tab.compare": "Порівняти", "tab.bans": "Бани",
    "tab.trust": "Довіра", "tab.leetify": "Leetify", "tab.csrep": "CSRep",
    "tab.clips": "Кліпи", "tab.hltv": "Статистика HLTV", "tab.teammates": "Тіммейти",
    "tab.steam": "Steam", "tab.met": "Ми грали разом?", "tab.nicknames": "Ніки",
    "foot.faq": "FAQ", "foot.privacy": "Конфіденційність", "foot.terms": "Умови",
    "foot.api": "API", "foot.feedback": "Зворотний зв'язок",
  },
};

/** Look up an interface string, falling back to English then to the key. */
export function makeT(locale) {
  const dict = UI[locale] || UI[DEFAULT_LOCALE];
  const fallback = UI[DEFAULT_LOCALE];
  const shell = SHELL_UI[locale] || SHELL_UI[DEFAULT_LOCALE];
  const shellFallback = SHELL_UI[DEFAULT_LOCALE];
  return (key, vars) => {
    const raw = dict[key] ?? shell[key] ?? fallback[key] ?? shellFallback[key] ?? key;
    if (!vars) return raw;
    return raw.replace(/\{(\w+)\}/g, (m, k) => (vars[k] != null ? String(vars[k]) : m));
  };
}

export const DATE_LOCALE = { en: "en-GB", ru: "ru-RU", pl: "pl-PL", uk: "uk-UA" };

/* ---------------- Homepage <head> ---------------- */

export const HOME_META = {
  ru: [
    "Фейсит анализ — статистика CS2, Эло и проверка на смурфа",
    "Бесплатный анализ FACEIT для CS2. Смотрите Эло, винрейт, K/D и статистику по картам любого игрока или вставьте ссылку на матчрум, чтобы проверить всех 10 игроков и найти смурфов.",
  ],
  pl: [
    "Analiza FACEIT — statystyki CS2, ELO i wykrywanie smurfów",
    "Darmowa analiza FACEIT dla CS2. Sprawdź ELO, winrate, K/D i statystyki map dowolnego gracza albo wklej link do match roomu, żeby prześwietlić wszystkich 10 graczy i wykryć smurfy.",
  ],
  uk: [
    "Аналіз FACEIT — статистика CS2, Ело та перевірка на смурфа",
    "Безкоштовний аналіз FACEIT для CS2. Дивіться Ело, вінрейт, K/D і статистику по картах будь-якого гравця або вставте посилання на матчрум, щоб перевірити всіх 10 гравців і знайти смурфів.",
  ],
};

/* ---------------- Per-page <head> ---------------- */

export const PAGE_META_I18N = {
  ru: {
    leaderboard: ["Таблица лидеров FACEIT CS2 — топ игроков по Эло",
      "Живой рейтинг FACEIT CS2: игроки с самым высоким Эло, их уровень, винрейт и текущая форма."],
    worldmap: ["Карта мира CS2 — в каких странах лучшие игроки FACEIT",
      "Интерактивная карта пула Challenger в FACEIT CS2: сколько топовых игроков у каждой страны, их средний Эло и кто их возглавляет."],
    watchlist: ["Список наблюдения — следите за игроками FACEIT",
      "Держите под наблюдением любого игрока FACEIT CS2. Отслеживайте изменения Эло, последние матчи и форму всего списка."],
    "lobby-check": ["Проверка лобби FACEIT — все игроки CS2 за один раз",
      "Вставьте вывод команды status из консоли CS2 или ссылки на Steam и сразу увидите уровень FACEIT, Эло, оценку доверия и баны каждого игрока."],
    "community": ["Сообщество FACEIT — лучший рост Эло и распределение уровней",
      "Игроки FACEIT с самым большим ростом Эло за неделю, распределение уровней среди отслеживаемых игроков CS2, недавние смены ников и новые профили."],
    "higherlower": ["Больше или меньше — игра по настройкам профи CS2",
      "Угадайте, у следующего профи CS2 eDPI больше или меньше. Соберите серию и побейте свой рекорд."],
    matchroom: ["Анализ матчрума FACEIT — проверьте своё лобби",
      "Вставьте ссылку на матчрум FACEIT и мгновенно проверьте всех 10 игроков: Эло, уровень, оценку аккаунта на смурфа и текущую форму."],
    compare: ["Сравнение игроков FACEIT — статистика CS2 один на один",
      "Поставьте до 5 игроков FACEIT CS2 рядом: Эло, K/D, HS%, винрейт и статистика по картам."],
    squad: ["Статистика состава — проверьте свою команду CS2",
      "Проверьте всю команду CS2 сразу. Введите ники и получите Эло и статистику каждого игрока на одной странице."],
    pickem: ["Пикем на мейджор CS2 — играйте с друзьями",
      "Бесплатный пикем на мейджор CS2 с приватными лигами. Выберите команды 3-0, 0-3 и проходящие дальше на каждой стадии и соревнуйтесь с друзьями."],
    competitions: ["Чемпионаты и турниры CS2 на FACEIT",
      "Открытые чемпионаты и турниры CS2: сетки, финальные таблицы и организаторы."],
    teams: ["Команды FACEIT — составы, результаты и статистика по картам",
      "Найдите любую команду FACEIT CS2: состав, винрейт, лучшие карты и статистика каждого игрока."],
    hubs: ["Хабы FACEIT — найдите сообщество CS2",
      "Ищите хабы FACEIT по названию, смотрите, кто там играет, и открывайте статистику любого участника. Найдите активное сообщество CS2 для игры."],
    proguesser: ["ProGuesser — угадай про игрока CS2",
      "Сможете угадать про игрока CS2 по его статистике? Ежедневная игра на угадывание для фанатов Counter-Strike."],
    prosettings: ["Настройки про игроков CS2 — прицел, сенса и конфиг",
      "Коды прицелов, сенса, DPI, разрешение и настройки видео профессиональных игроков CS2."],
    games: ["Мини-игры CS2 — квизы и викторины",
      "Проверьте свои знания Counter-Strike: квизы по экономике, викторины по коллаутам и другие мини-игры CS2."],
    bans: ["Последние баны FACEIT — читеры и смурфы CS2",
      "Живая лента последних банов в FACEIT CS2. Смотрите, кого забанили, когда и за что."],
    faceitstatus: ["Статус FACEIT — работает ли FACEIT прямо сейчас?",
      "Живой статус серверов FACEIT. Проверьте сбои и аварии, прежде чем встать в очередь."],
    steamstatus: ["Статус Steam и CS2 — не лежит ли CS2 прямо сейчас?",
      "Живой статус серверов Steam и Counter-Strike 2, онлайн игроков и текущие сбои."],
    docs: ["Документация API Faceit-Lens",
      "Бесплатное REST API для статистики игроков FACEIT CS2, истории Эло и оценки аккаунтов. Эндпоинты, примеры и лимиты."],
    news: ["Новости статуса CS2 и FACEIT",
      "Последние сбои, аварии и обновления сервисов FACEIT и Counter-Strike 2."],
    whatsnew: ["Что нового — список изменений Faceit-Lens",
      "Последние функции, исправления и улучшения Faceit-Lens."],
    feedback: ["Обратная связь — Faceit-Lens",
      "Сообщите об ошибке, предложите функцию или расскажите, что улучшить в Faceit-Lens."],
    "smurf-checker": ["Проверка на смурфа FACEIT — найдите смурфов в лобби CS2",
      "Бесплатная проверка на смурфа FACEIT для CS2. Вставьте ссылку на матчрум и проверьте всех 10 игроков: возраст аккаунта, часы в CS2, баны, статистика и уровень доверия."],
    "faceit-elo-checker": ["Проверка Эло FACEIT — Эло и уровень любого игрока",
      "Бесплатно узнайте Эло FACEIT, уровень, винрейт, K/D и последние матчи любого игрока CS2. Введите ник или ссылку на профиль FACEIT."],
    "faceit-levels": ["Уровни FACEIT и диапазоны Эло в CS2 (2026)",
      "Все уровни FACEIT и их диапазоны Эло, от 1 уровня (100–500) до 10 уровня (2001+), как начисляется Эло и калькулятор до следующего уровня."],
    discordbot: ["Бот FACEIT для Discord — Эло, статистика и роли уровня",
      "Бесплатный бот FACEIT для Discord: /elo и /stats для любого игрока CS2, таблица Эло друзей, результаты матчей в канале и подтверждённые роли уровня FACEIT."],
    overlay: ["Бесплатный оверлей FACEIT для OBS — Faceit-Lens",
      "Живая карточка с ELO, счётом сессии и текущим матчем для вашего стрима. Бесплатно, без установки, работает в любом Browser Source в OBS."],
    settings: ["Настройки — Faceit-Lens", null],
    faq: ["FAQ — как работает Faceit-Lens",
      "Как считается оценка аккаунта и рейтинги навыка, насколько свежая статистика, какие данные хранятся и почему история Эло — это оценка."],
    support: ["Поддержка и доступ к API — Faceit-Lens",
      "Сообщить об ошибке, попросить исправить данные или запросить ключ API. Через тикеты, аккаунт не нужен."],
    privacy: ["Политика конфиденциальности",
      "Что Faceit-Lens хранит, чего не хранит и как удалить свои данные. Без трекинговых куки и рекламных сетей."],
    terms: ["Условия использования",
      "Условия использования Faceit-Lens: честное использование, лимиты API и почему оценки аккаунтов — это предположения, а не обвинения."],
  },

  pl: {
    leaderboard: ["Ranking FACEIT CS2 — najlepsi gracze według ELO",
      "Ranking FACEIT CS2 na żywo: gracze z najwyższym ELO, ich poziom, winrate i aktualna forma."],
    worldmap: ["Mapa świata CS2 — które kraje mają najlepszych graczy FACEIT",
      "Interaktywna mapa puli Challenger w FACEIT CS2: ilu najlepszych graczy ma każdy kraj, ich średnie ELO i kto im przewodzi."],
    watchlist: ["Lista obserwowanych — śledź graczy FACEIT",
      "Miej na oku dowolnego gracza FACEIT CS2. Śledź zmiany ELO, ostatnie mecze i formę całej listy."],
    "lobby-check": ["Sprawdzanie lobby FACEIT — wszyscy gracze CS2 naraz",
      "Wklej wynik komendy status z konsoli CS2 lub linki do Steam i od razu zobacz poziom FACEIT, Elo, wynik zaufania i bany każdego gracza."],
    "community": ["Społeczność FACEIT — najwięksi wspinacze i rozkład poziomów",
      "Gracze FACEIT z największym wzrostem Elo w tym tygodniu, rozkład poziomów wśród śledzonych graczy CS2, ostatnie zmiany nicków i nowe profile."],
    "higherlower": ["Więcej czy mniej — gra o ustawieniach profesjonalistów CS2",
      "Zgadnij, czy następny profesjonalista CS2 gra z wyższym czy niższym eDPI. Zbuduj serię i pobij swój rekord."],
    matchroom: ["Analiza match roomu FACEIT — prześwietl swoje lobby",
      "Wklej link do match roomu FACEIT i natychmiast sprawdź wszystkich 10 graczy: ELO, poziom, ocenę konta pod kątem smurfów i aktualną formę."],
    compare: ["Porównaj graczy FACEIT — statystyki CS2 jeden na jednego",
      "Zestaw do 5 graczy FACEIT CS2 obok siebie: ELO, K/D, HS%, winrate i statystyki map."],
    squad: ["Statystyki składu — sprawdź swoją drużynę CS2",
      "Sprawdź całą drużynę CS2 naraz. Wpisz nicki i zobacz ELO oraz statystyki każdego gracza na jednej stronie."],
    pickem: ["Pick'em na Majora CS2 — graj ze znajomymi",
      "Darmowy Pick'em na Majora CS2 z prywatnymi ligami. Wytypuj drużyny 3-0, 0-3 i awansujące w każdym etapie i rywalizuj ze znajomymi."],
    competitions: ["Mistrzostwa i turnieje CS2 na FACEIT",
      "Otwarte mistrzostwa i turnieje CS2: drabinki, końcowe wyniki i organizatorzy."],
    teams: ["Drużyny FACEIT — składy, wyniki i statystyki map",
      "Znajdź dowolną drużynę FACEIT CS2: skład, winrate, najlepsze mapy i statystyki każdego gracza."],
    hubs: ["Huby FACEIT — znajdź społeczność CS2",
      "Szukaj hubów FACEIT po nazwie, zobacz kto tam gra i otwórz statystyki dowolnego członka. Znajdź aktywną społeczność CS2 do gry."],
    proguesser: ["ProGuesser — zgadnij gracza pro CS2",
      "Rozpoznasz zawodowca CS2 po jego statystykach? Codzienna gra w zgadywanie dla fanów Counter-Strike'a."],
    prosettings: ["Ustawienia pro CS2 — celownik, czułość i config",
      "Kody celowników, czułość, DPI, rozdzielczość i ustawienia grafiki zawodowych graczy CS2."],
    games: ["Minigry CS2 — quizy i ciekawostki",
      "Sprawdź swoją wiedzę o Counter-Strike: quizy ekonomiczne, ciekawostki o calloutach i inne minigry CS2."],
    bans: ["Ostatnie bany FACEIT — cheaterzy i smurfy CS2",
      "Lista ostatnich banów w FACEIT CS2 na żywo. Zobacz kogo zbanowano, kiedy i za co."],
    faceitstatus: ["Status FACEIT — czy FACEIT działa w tej chwili?",
      "Status serwerów FACEIT na żywo. Sprawdź awarie i incydenty, zanim wejdziesz do kolejki."],
    steamstatus: ["Status Steam i CS2 — czy CS2 nie działa?",
      "Status serwerów Steam i Counter-Strike 2 na żywo, liczba graczy i aktualne awarie."],
    docs: ["Dokumentacja API Faceit-Lens",
      "Darmowe API REST do statystyk graczy FACEIT CS2, historii ELO i ocen kont. Endpointy, przykłady i limity."],
    news: ["Newsy o statusie CS2 i FACEIT",
      "Najnowsze awarie, incydenty i aktualizacje usług FACEIT oraz Counter-Strike 2."],
    whatsnew: ["Co nowego — lista zmian Faceit-Lens",
      "Najnowsze funkcje, poprawki i ulepszenia Faceit-Lens."],
    feedback: ["Opinie — Faceit-Lens",
      "Zgłoś błąd, zaproponuj funkcję albo powiedz, co poprawić w Faceit-Lens."],
    "smurf-checker": ["Wykrywanie smurfów FACEIT — sprawdź lobby CS2",
      "Darmowe wykrywanie smurfów FACEIT w CS2. Wklej link do match roomu i sprawdź wszystkich 10 graczy: wiek konta, godziny w CS2, bany, statystyki i wynik zaufania."],
    "faceit-elo-checker": ["Sprawdzanie ELO FACEIT — ELO i poziom każdego gracza",
      "Sprawdź za darmo ELO FACEIT, poziom, winrate, K/D i ostatnie mecze dowolnego gracza CS2. Wpisz nick albo wklej link do profilu FACEIT."],
    "faceit-levels": ["Poziomy FACEIT i przedziały ELO w CS2 (2026)",
      "Wszystkie poziomy FACEIT i ich przedziały ELO, od poziomu 1 (100–500) do poziomu 10 (2001+), jak zdobywa się ELO i kalkulator następnego poziomu."],
    discordbot: ["Bot FACEIT na Discorda — ELO, statystyki i role poziomów",
      "Darmowy bot FACEIT na Discorda: /elo i /stats dla każdego gracza CS2, tabela ELO znajomych, wyniki meczów na kanale i zweryfikowane role poziomów FACEIT."],
    overlay: ["Darmowa nakładka FACEIT na stream do OBS — Faceit-Lens",
      "Karta z ELO na żywo, bilansem sesji i trwającym meczem na Twój stream. Za darmo, bez instalacji, działa w każdym Browser Source w OBS."],
    settings: ["Ustawienia — Faceit-Lens", null],
    faq: ["FAQ — jak działa Faceit-Lens",
      "Jak liczona jest ocena konta i oceny umiejętności, jak świeże są statystyki, jakie dane są przechowywane i dlaczego historia ELO to szacunek."],
    support: ["Wsparcie i dostęp do API — Faceit-Lens",
      "Zgłoś błąd, poproś o poprawienie danych albo o klucz API. Przez zgłoszenia, bez zakładania konta."],
    privacy: ["Polityka prywatności",
      "Co Faceit-Lens przechowuje, czego nie, i jak usunąć swoje dane. Bez ciasteczek śledzących i sieci reklamowych."],
    terms: ["Regulamin",
      "Zasady korzystania z Faceit-Lens: uczciwe użycie, limity API i dlaczego oceny kont to szacunki, a nie oskarżenia."],
  },

  uk: {
    leaderboard: ["Таблиця лідерів FACEIT CS2 — топ гравців за Ело",
      "Живий рейтинг FACEIT CS2: гравці з найвищим Ело, їхній рівень, вінрейт і поточна форма."],
    worldmap: ["Карта світу CS2 — у яких країнах найкращі гравці FACEIT",
      "Інтерактивна карта пулу Challenger у FACEIT CS2: скільки топових гравців має кожна країна, їхнє середнє Ело і хто їх очолює."],
    watchlist: ["Список спостереження — стежте за гравцями FACEIT",
      "Тримайте під наглядом будь-якого гравця FACEIT CS2. Відстежуйте зміни Ело, останні матчі та форму всього списку."],
    "lobby-check": ["Перевірка лобі FACEIT — усі гравці CS2 за один раз",
      "Вставте вивід команди status з консолі CS2 або посилання на Steam і одразу побачите рівень FACEIT, Ело, оцінку довіри та бани кожного гравця."],
    "community": ["Спільнота FACEIT — найбільший ріст Ело та розподіл рівнів",
      "Гравці FACEIT з найбільшим ростом Ело за тиждень, розподіл рівнів серед відстежуваних гравців CS2, нещодавні зміни ніків і нові профілі."],
    "higherlower": ["Більше чи менше — гра за налаштуваннями профі CS2",
      "Вгадайте, у наступного профі CS2 eDPI більший чи менший. Зберіть серію та побийте свій рекорд."],
    matchroom: ["Аналіз матчруму FACEIT — перевірте своє лобі",
      "Вставте посилання на матчрум FACEIT і миттєво перевірте всіх 10 гравців: Ело, рівень, оцінку акаунта на смурфа та поточну форму."],
    compare: ["Порівняння гравців FACEIT — статистика CS2 один на один",
      "Поставте до 5 гравців FACEIT CS2 поруч: Ело, K/D, HS%, вінрейт і статистика по картах."],
    squad: ["Статистика складу — перевірте свою команду CS2",
      "Перевірте всю команду CS2 одразу. Введіть ніки й отримайте Ело та статистику кожного гравця на одній сторінці."],
    pickem: ["Пікем на мейджор CS2 — грайте з друзями",
      "Безкоштовний пікем на мейджор CS2 з приватними лігами. Оберіть команди 3-0, 0-3 та ті, що проходять далі, на кожній стадії та змагайтеся з друзями."],
    competitions: ["Чемпіонати та турніри CS2 на FACEIT",
      "Відкриті чемпіонати й турніри CS2: сітки, фінальні таблиці та організатори."],
    teams: ["Команди FACEIT — склади, результати та статистика по картах",
      "Знайдіть будь-яку команду FACEIT CS2: склад, вінрейт, найкращі карти та статистику кожного гравця."],
    hubs: ["Хаби FACEIT — знайдіть спільноту CS2",
      "Шукайте хаби FACEIT за назвою, дивіться, хто там грає, і відкривайте статистику будь-якого учасника. Знайдіть активну спільноту CS2 для гри."],
    proguesser: ["ProGuesser — вгадай про гравця CS2",
      "Впізнаєте професіонала CS2 за його статистикою? Щоденна гра на вгадування для фанатів Counter-Strike."],
    prosettings: ["Налаштування про гравців CS2 — приціл, сенса та конфіг",
      "Коди прицілів, сенса, DPI, роздільна здатність і налаштування відео професійних гравців CS2."],
    games: ["Міні-ігри CS2 — квізи та вікторини",
      "Перевірте свої знання Counter-Strike: квізи з економіки, вікторини про коллаути та інші міні-ігри CS2."],
    bans: ["Останні бани FACEIT — чітери та смурфи CS2",
      "Жива стрічка останніх банів у FACEIT CS2. Дивіться, кого забанили, коли і за що."],
    faceitstatus: ["Статус FACEIT — чи працює FACEIT просто зараз?",
      "Живий статус серверів FACEIT. Перевірте збої та аварії, перш ніж ставати в чергу."],
    steamstatus: ["Статус Steam і CS2 — чи не лежить CS2 зараз?",
      "Живий статус серверів Steam і Counter-Strike 2, онлайн гравців і поточні збої."],
    docs: ["Документація API Faceit-Lens",
      "Безкоштовне REST API для статистики гравців FACEIT CS2, історії Ело та оцінок акаунтів. Ендпоінти, приклади та ліміти."],
    news: ["Новини статусу CS2 і FACEIT",
      "Останні збої, аварії та оновлення сервісів FACEIT і Counter-Strike 2."],
    whatsnew: ["Що нового — список змін Faceit-Lens",
      "Останні функції, виправлення та покращення Faceit-Lens."],
    feedback: ["Зворотний зв'язок — Faceit-Lens",
      "Повідомте про помилку, запропонуйте функцію або розкажіть, що покращити у Faceit-Lens."],
    "smurf-checker": ["Перевірка на смурфа FACEIT — знайдіть смурфів у лобі CS2",
      "Безкоштовна перевірка на смурфа FACEIT для CS2. Вставте посилання на матчрум і перевірте всіх 10 гравців: вік акаунта, години в CS2, бани, статистику та рівень довіри."],
    "faceit-elo-checker": ["Перевірка Ело FACEIT — Ело та рівень будь-якого гравця",
      "Безкоштовно дізнайтеся Ело FACEIT, рівень, вінрейт, K/D та останні матчі будь-якого гравця CS2. Введіть нік або посилання на профіль FACEIT."],
    "faceit-levels": ["Рівні FACEIT та діапазони Ело в CS2 (2026)",
      "Усі рівні FACEIT та їхні діапазони Ело, від 1 рівня (100–500) до 10 рівня (2001+), як нараховується Ело та калькулятор до наступного рівня."],
    discordbot: ["Бот FACEIT для Discord — Ело, статистика та ролі рівня",
      "Безкоштовний бот FACEIT для Discord: /elo та /stats для будь-якого гравця CS2, таблиця Ело друзів, результати матчів у каналі та підтверджені ролі рівня FACEIT."],
    overlay: ["Безкоштовний оверлей FACEIT для OBS — Faceit-Lens",
      "Жива картка з ELO, рахунком сесії та поточним матчем для вашого стріму. Безкоштовно, без встановлення, працює в будь-якому Browser Source в OBS."],
    settings: ["Налаштування — Faceit-Lens", null],
    faq: ["FAQ — як працює Faceit-Lens",
      "Як рахується оцінка акаунта та рейтинги навички, наскільки свіжа статистика, які дані зберігаються і чому історія Ело — це оцінка."],
    support: ["Підтримка та доступ до API — Faceit-Lens",
      "Повідомити про помилку, попросити виправити дані або запросити ключ API. Через тікети, акаунт не потрібен."],
    privacy: ["Політика конфіденційності",
      "Що Faceit-Lens зберігає, чого не зберігає і як видалити свої дані. Без трекінгових куки та рекламних мереж."],
    terms: ["Умови використання",
      "Умови використання Faceit-Lens: чесне використання, ліміти API і чому оцінки акаунтів — це припущення, а не звинувачення."],
  },
};

/* A short paragraph that gets prerendered into the page body. It exists so the
   visible content is in the same language as the <title> — without it Google
   reads an English page and files the translation under English, which is the
   whole reason the translation would have been worthless. */
export const PAGE_INTRO = {
  ru: (title, desc) => ({ heading: title, body: desc }),
  pl: (title, desc) => ({ heading: title, body: desc }),
  uk: (title, desc) => ({ heading: title, body: desc }),
};

/* Player pages are generated per request by api/render.js, so their copy is a
   template rather than a fixed string. `stats` is already-formatted text like
   "62% винрейт, 1.34 K/D" or empty when the backend didn't answer in time. */
export const PLAYER_META = {
  en: (name, stats) => [
    `${name} — FACEIT CS2 Stats, ELO & Trust Score`,
    stats
      ? `FACEIT CS2 stats for ${name}: ${stats}, map performance and an account trust score.`
      : `FACEIT CS2 stats for ${name}: ELO, win rate, K/D, map performance, match history and an account trust score to spot smurfing.`,
  ],
  ru: (name, stats) => [
    `${name} — статистика FACEIT CS2, Эло и оценка аккаунта`,
    stats
      ? `Статистика FACEIT CS2 игрока ${name}: ${stats}, статистика по картам и оценка аккаунта.`
      : `Статистика FACEIT CS2 игрока ${name}: Эло, винрейт, K/D, статистика по картам, история матчей и оценка аккаунта на смурфа.`,
  ],
  pl: (name, stats) => [
    `${name} — statystyki FACEIT CS2, ELO i ocena konta`,
    stats
      ? `Statystyki FACEIT CS2 gracza ${name}: ${stats}, statystyki map i ocena konta.`
      : `Statystyki FACEIT CS2 gracza ${name}: ELO, winrate, K/D, statystyki map, historia meczów i ocena konta pod kątem smurfów.`,
  ],
  uk: (name, stats) => [
    `${name} — статистика FACEIT CS2, Ело та оцінка акаунта`,
    stats
      ? `Статистика FACEIT CS2 гравця ${name}: ${stats}, статистика по картах та оцінка акаунта.`
      : `Статистика FACEIT CS2 гравця ${name}: Ело, вінрейт, K/D, статистика по картах, історія матчів і оцінка акаунта на смурфа.`,
  ],
};

/* Labels for the numbers in a player description, so "62% win rate" reads as
   "62% винрейт" rather than staying English inside a Russian sentence. */
export const STAT_LABELS = {
  en: { wr: (v) => `${v}% win rate`, kd: (v) => `${v} K/D`, hs: (v) => `${v}% HS`, m: (v) => `${v} matches` },
  ru: { wr: (v) => `${v}% винрейт`, kd: (v) => `${v} K/D`, hs: (v) => `${v}% HS`, m: (v) => `${v} матчей` },
  pl: { wr: (v) => `${v}% winrate`, kd: (v) => `${v} K/D`, hs: (v) => `${v}% HS`, m: (v) => `${v} meczów` },
  uk: { wr: (v) => `${v}% вінрейт`, kd: (v) => `${v} K/D`, hs: (v) => `${v}% HS`, m: (v) => `${v} матчів` },
};

/* Field names for the server-rendered stat block on /player/:nick.
 *
 * STAT_LABELS above formats numbers into a sentence for the meta description.
 * These are the standalone column headings for the same numbers rendered as
 * data in the body — a crawler that only reads text needs "ELO: 4449", not a
 * prose sentence it has to parse.
 *
 * Every key here corresponds to something the React page already shows, which
 * is what keeps the pre-hydration HTML and the hydrated page equivalent. */
export const FACT_LABELS = {
  en: {
    elo: "ELO", level: "Level", winRate: "Win rate", kd: "K/D", hs: "Headshots",
    adr: "ADR", matches: "Matches", kr: "K/R", country: "Country",
    region: "Region", ranking: "Regional rank", bestMaps: "Best maps",
    form: "Recent form", peakElo: "Peak ELO", statsHeading: "Lifetime stats",
    mapsHeading: "Map performance", updated: "Stats from the FACEIT API",
  },
  ru: {
    elo: "Эло", level: "Уровень", winRate: "Винрейт", kd: "K/D", hs: "Хедшоты",
    adr: "ADR", matches: "Матчей", kr: "K/R", country: "Страна",
    region: "Регион", ranking: "Место в регионе", bestMaps: "Лучшие карты",
    form: "Форма", peakElo: "Пик Эло", statsHeading: "Статистика за всё время",
    mapsHeading: "Статистика по картам", updated: "Данные из FACEIT API",
  },
  pl: {
    elo: "ELO", level: "Poziom", winRate: "Winrate", kd: "K/D", hs: "Headshoty",
    adr: "ADR", matches: "Mecze", kr: "K/R", country: "Kraj",
    region: "Region", ranking: "Miejsce w regionie", bestMaps: "Najlepsze mapy",
    form: "Forma", peakElo: "Szczytowe ELO", statsHeading: "Statystyki ogólne",
    mapsHeading: "Statystyki map", updated: "Dane z FACEIT API",
  },
  uk: {
    elo: "Ело", level: "Рівень", winRate: "Вінрейт", kd: "K/D", hs: "Хедшоти",
    adr: "ADR", matches: "Матчів", kr: "K/R", country: "Країна",
    region: "Регіон", ranking: "Місце в регіоні", bestMaps: "Найкращі карти",
    form: "Форма", peakElo: "Пік Ело", statsHeading: "Статистика за весь час",
    mapsHeading: "Статистика по картах", updated: "Дані з FACEIT API",
  },
};

/**
 * Title and description for a page in a locale, falling back to English so a
 * missing translation degrades to a working page rather than an empty one.
 */
export function metaFor(locale, page, englishMeta, englishDefault) {
  if (locale === DEFAULT_LOCALE) return englishMeta || englishDefault;

  if (!page) {
    const home = HOME_META[locale];
    return home || englishDefault;
  }

  const t = PAGE_META_I18N[locale]?.[page];
  if (!t) return englishMeta || englishDefault;

  // A null description means "same as the homepage's" — only /settings uses it,
  // and it is never prerendered anyway.
  return [t[0], t[1] || (HOME_META[locale]?.[1] ?? englishDefault[1])];
}
