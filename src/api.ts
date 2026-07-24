import { config } from './config';
import { WeaponBuild } from './types';

export type LoadoutLang = 'en' | 'tw' | 'ru';
export type ServerRegion = 'Infinity' | 'Garena';

export type LoadoutQuery = {
  lang?: LoadoutLang;
  serverRegion?: ServerRegion;
  gameMode?: string; // 'all' / 省略 = 不过滤
  weaponType?: string; // 'all' / 省略 = 不过滤
  weapon?: string; // 'all' / 省略 = 不过滤
  page?: number;
  pageSize?: number; // 1~50
};

interface ApiItem {
  weapon_name: string;
  weapon_type: string;
  game_mode: string;
  loadout_code: string;
  tags: string;
  description: string;
  image_url: string;
  author: string;
}

interface ApiResponse {
  code: number;
  message: string;
  data: { list: ApiItem[]; total: number; page: number; pageSize: number } | null;
}

export class WeaponLoadoutError extends Error {
  constructor(
    public code: number,
    message: string,
  ) {
    super(`[${code}] ${message}`);
    this.name = 'WeaponLoadoutError';
  }
}

const VALID_LANGS: LoadoutLang[] = ['en', 'tw', 'ru'];

async function requestOnce(query: LoadoutQuery): Promise<{ list: WeaponBuild[]; total: number }> {
  const params = new URLSearchParams();
  const lang = VALID_LANGS.includes(query.lang as LoadoutLang) ? query.lang! : 'en';
  params.set('lang', lang);
  params.set('server_region', query.serverRegion || 'Infinity');
  params.set('page', String(query.page && query.page > 0 ? Math.floor(query.page) : 1));
  params.set('pageSize', String(Math.max(1, Math.min(50, query.pageSize ?? 50))));

  if (query.gameMode && query.gameMode !== 'all') params.set('game_mode', query.gameMode);
  if (query.weaponType && query.weaponType !== 'all') params.set('weapon_type', query.weaponType);
  if (query.weapon && query.weapon !== 'all') params.set('weapon', query.weapon);

  const url = `${config.externalApiBase}/api/weapon-loadouts?${params.toString()}`;

  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), config.requestTimeoutMs);
  let res: Response;
  try {
    res = await fetch(url, {
      headers: { Authorization: `Bearer ${config.apiToken}` },
      signal: ctrl.signal,
    });
  } catch (e) {
    clearTimeout(timer);
    if ((e as Error).name === 'AbortError') {
      throw new WeaponLoadoutError(408, `Request timeout after ${config.requestTimeoutMs}ms`);
    }
    throw new WeaponLoadoutError(0, `Network error: ${(e as Error).message}`);
  }
  clearTimeout(timer);

  if (res.status === 401) throw new WeaponLoadoutError(401, 'Unauthorized (check API_TOKEN)');
  if (res.status !== 200) throw new WeaponLoadoutError(res.status, `HTTP ${res.status}`);

  const json = (await res.json()) as ApiResponse;
  if (json.code !== 0 || !json.data) {
    throw new WeaponLoadoutError(json.code ?? -1, json.message || 'Unknown error');
  }

  const list: WeaponBuild[] = json.data.list.map((it, i) => ({
    id: i + 1, // 接口不返回 id，用列表下标作合成主键
    weapon_name: it.weapon_name,
    weapon_type: it.weapon_type || '',
    game_mode: it.game_mode,
    loadout_code: it.loadout_code,
    tags: it.tags || '',
    description: it.description || '',
    image_url: it.image_url || '',
    author: it.author || 'deltaforcetools.gg',
    is_active: true, // 接口仅返回启用记录
    sort_order: 0,
  }));

  return { list, total: json.data.total };
}

/** 调用 deltaforcetools.gg 官方 weapon-loadouts 接口，失败自动重试最多 maxRetries 次。 */
export async function fetchLoadouts(query: LoadoutQuery = {}): Promise<{ list: WeaponBuild[]; total: number }> {
  let lastErr: unknown;
  for (let attempt = 0; attempt <= config.maxRetries; attempt++) {
    try {
      return await requestOnce(query);
    } catch (e) {
      lastErr = e;
      // 401 是凭据问题，重试无意义，直接抛出
      if (e instanceof WeaponLoadoutError && e.code === 401) throw e;
      if (attempt < config.maxRetries) {
        await new Promise((r) => setTimeout(r, 300 * (attempt + 1)));
      }
    }
  }
  throw lastErr;
}

// ===================== Daily Codes (scraped from homepage — no public API) =====================

export interface DailyCode {
  map: string;
  code: string;
  date: string;
}

const DAILY_MAP_NAMES = ['Dam', 'Layali Grove', 'Brakkesh', 'Space City', 'Tide Prison', 'AZ3', 'Zero Dam'];

// 1 分钟内不重复抓取首页
let dailyCache: { codes: DailyCode[]; fetchedAt: number } | null = null;
const DAILY_TTL = 60_000;

/** 从 deltaforcetools.gg 首页抓取每日兑换码。无独立 API，从渲染后的 HTML 解析。 */
export async function fetchDailyCodes(): Promise<DailyCode[]> {
  // 短期缓存，避免频繁请求
  if (dailyCache && Date.now() - dailyCache.fetchedAt < DAILY_TTL) {
    return dailyCache.codes;
  }

  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), config.requestTimeoutMs);
  let html: string;
  try {
    const res = await fetch(config.externalApiBase, {
      headers: { 'User-Agent': 'Mozilla/5.0' },
      signal: ctrl.signal,
    });
    if (!res.ok) throw new WeaponLoadoutError(res.status, `HTTP ${res.status}`);
    html = await res.text();
  } catch (e) {
    clearTimeout(timer);
    if (e instanceof WeaponLoadoutError) throw e;
    if ((e as Error).name === 'AbortError') throw new WeaponLoadoutError(408, 'Daily codes fetch timeout');
    throw new WeaponLoadoutError(0, `Network error: ${(e as Error).message}`);
  }
  clearTimeout(timer);

  // 解析 "Daily Codes" 区块：map 名 → 4 位码 → 日期
  const dailyIdx = html.indexOf('Daily Codes');
  if (dailyIdx < 0) return [];
  const section = html.slice(dailyIdx, dailyIdx + 8000);
  const cleaned = section.replace(/<[^>]+>/g, '|').replace(/\|+/g, '|').replace(/^\|/, '');
  const parts = cleaned.split('|').map((s) => s.trim()).filter(Boolean);

  const codes: DailyCode[] = [];
  for (let i = 0; i < parts.length; i++) {
    if (DAILY_MAP_NAMES.includes(parts[i])) {
      const code = parts[i + 1];
      const date = parts[i + 2];
      if (/^\d{4}$/.test(code)) {
        codes.push({ map: parts[i], code, date: date || '' });
      }
    }
    // 到达下一个区块（Auction）就停
    if (parts[i] === 'Auction House Recommends' || (codes.length >= 7 && parts[i] === '')) break;
  }

  dailyCache = { codes, fetchedAt: Date.now() };
  return codes;
}
