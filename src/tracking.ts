import fs from 'fs';
import path from 'path';
import { config } from './config';

// ============================================================================
// 裂变数据中心：轻量持久化"机器人所在服务器"的快照。
// 目的：记录每个服务器何时加入、规模多大、最近一次在线，用于
//   - /stats、/invite 的社交证明（"已在 N 个服务器、覆盖 M 名玩家"）
//   - /growth 看板（服务器排行榜，刺激大社区主动采用）
//   - 进新服自动发欢迎帖的归属统计
// 不依赖数据库：落到 data/guilds.json（已挂在 Docker 卷 /app/data）。
// ============================================================================

export interface GuildRecord {
  id: string;
  name: string;
  memberCount: number;
  joinedAt: number; // 机器人首次记录到该服务器的时间戳
  lastSeen: number; // 最近一次刷新的时间戳
}

const FILE = path.join(config.dirs.root, 'data', 'guilds.json');

let cache: GuildRecord[] = [];

function load(): GuildRecord[] {
  try {
    if (fs.existsSync(FILE)) {
      const raw = fs.readFileSync(FILE, 'utf-8').trim();
      if (raw) return JSON.parse(raw) as GuildRecord[];
    }
  } catch {
    /* 损坏则从头开始 */
  }
  return [];
}

function persist(): void {
  try {
    const dir = path.dirname(FILE);
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(FILE, JSON.stringify(cache, null, 2));
  } catch (e) {
    console.error('[tracking] failed to persist guilds:', e);
  }
}

/** 进程启动时调用一次，把磁盘上的快照载入内存。 */
export function initTracking(): void {
  cache = load();
  console.log(`[tracking] loaded ${cache.length} guild records from disk`);
}

/** 写入/更新一个服务器记录，返回最新快照。 */
export function recordGuild(g: { id: string; name: string; memberCount: number }): GuildRecord {
  const now = Date.now();
  const existing = cache.find((x) => x.id === g.id);
  if (existing) {
    existing.name = g.name;
    existing.memberCount = g.memberCount;
    existing.lastSeen = now;
    persist();
    return existing;
  }
  const rec: GuildRecord = { ...g, joinedAt: now, lastSeen: now };
  cache.push(rec);
  persist();
  return rec;
}

/** 机器人离开服务器时移除记录。 */
export function removeGuild(id: string): void {
  const before = cache.length;
  cache = cache.filter((x) => x.id !== id);
  if (cache.length !== before) persist();
}

/** 按成员数降序返回全部服务器快照。 */
export function getGuilds(): GuildRecord[] {
  return [...cache].sort((a, b) => b.memberCount - a.memberCount);
}

/** 汇总指标 + Top N 服务器（用于 /stats 与看板）。 */
export function getGuildStats(topN = 10): {
  guildCount: number;
  totalMembers: number;
  topGuilds: GuildRecord[];
} {
  const sorted = getGuilds();
  const totalMembers = sorted.reduce((s, g) => s + g.memberCount, 0);
  return { guildCount: sorted.length, totalMembers, topGuilds: sorted.slice(0, topN) };
}
