import fs from 'fs';
import path from 'path';
import Koa from 'koa';
import Router from 'koa-router';
import nunjucks from 'nunjucks';
import { config } from './config';
import { fetchLoadouts } from './api';
import { botStatus } from './status';
import { initTracking, getGuildStats, getGuilds } from './tracking';
import { WeaponBuild } from './types';

const MIME: Record<string, string> = {
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.webp': 'image/webp',
  '.svg': 'image/svg+xml',
  '.avif': 'image/avif',
  '.bmp': 'image/bmp',
};

const njk = nunjucks.configure(config.dirs.templates, {
  autoescape: true,
  noCache: process.env.NODE_ENV !== 'production',
  throwOnUndefined: false,
});

function render(ctx: Koa.Context, template: string, locals: Record<string, unknown>): void {
  ctx.type = 'html';
  ctx.body = njk.render(template, { ...locals, config });
}

function safeJoin(base: string, rel: string): string | null {
  const resolved = path.resolve(base, rel);
  if (resolved === base || resolved.startsWith(base + path.sep)) return resolved;
  return null;
}

async function serveStatic(ctx: Koa.Context, next: () => Promise<void>): Promise<void> {
  let base: string | null = null;
  if (ctx.path.startsWith('/uploads/')) base = config.dirs.uploads;
  else if (ctx.path.startsWith('/static/')) base = config.dirs.static;
  if (!base) return next();

  const rel = ctx.path.replace(/^\/(uploads|static)\//, '');
  const filePath = safeJoin(base, rel);
  if (!filePath || !fs.existsSync(filePath) || !fs.statSync(filePath).isFile()) return next();

  const ext = path.extname(filePath).toLowerCase();
  ctx.set('Content-Type', MIME[ext] || 'application/octet-stream');
  ctx.set('Cache-Control', 'public, max-age=3600');
  ctx.body = fs.createReadStream(filePath);
}

function strQuery(q: unknown): string | undefined {
  return typeof q === 'string' && q !== 'all' && q.trim() !== '' ? q : undefined;
}

export function createServer(): Koa {
  const app = new Koa();
  const router = new Router();

  // 启动时把磁盘上的服务器快照载入内存（供 /growth 看板与 /api/guilds 使用）
  initTracking();

  // ---- Inline static middleware (uploads + static) ----
  app.use(serveStatic);

  // ===================== Health check (for monitoring / Docker HEALTHCHECK) =====================
  router.get('/health', (ctx) => {
    ctx.set('Cache-Control', 'no-store');
    ctx.body = {
      status: 'ok',
      uptime: process.uptime() | 0,
      bot: {
        connected: botStatus.connected,
        username: botStatus.username,
        latency: botStatus.latency,
      },
      time: new Date().toISOString(),
    };
  });

  // ===================== API (proxy to live weapon-loadouts) =====================
  router.get('/api/builds', async (ctx) => {
    const q = ctx.query;
    try {
      const { list, total } = await fetchLoadouts({
        weapon: strQuery(q.weapon),
        gameMode: strQuery(q.mode),
        weaponType: strQuery(q.weapon_type),
        pageSize: 50,
      });
      ctx.body = { list, total };
    } catch (e) {
      ctx.status = 502;
      ctx.body = { error: (e as Error).message };
    }
  });

  // ===================== Fission: guild tracking API + growth dashboard =====================
  router.get('/api/guilds', (ctx) => {
    ctx.set('Cache-Control', 'no-store');
    ctx.body = { stats: getGuildStats(), guilds: getGuilds() };
  });

  router.get('/growth', (ctx) => {
    const raw = getGuildStats();
    const stats = {
      guildCount: raw.guildCount,
      totalMembers: raw.totalMembers.toLocaleString(),
    };
    const guilds = getGuilds().slice(0, 50).map((g) => ({
      name: g.name,
      memberCount: g.memberCount.toLocaleString(),
      joinedDate: new Date(g.joinedAt).toISOString().slice(0, 10),
    }));
    render(ctx, 'growth.html', { stats, guilds });
  });

  // ===================== Read-only Admin Pages =====================
  router.get('/', async (ctx) => {
    const q = ctx.query;
    const weapon = strQuery(q.weapon);
    const mode = strQuery(q.mode);
    let builds: WeaponBuild[] = [];
    let total = 0;
    let error: string | null = null;
    try {
      const r = await fetchLoadouts({ weapon, gameMode: mode, pageSize: 50 });
      builds = r.list;
      total = r.total;
    } catch (e) {
      error = (e as Error).message;
    }
    render(ctx, 'index.html', {
      builds,
      total,
      query: { weapon: weapon ?? '', mode: mode ?? '' },
      error,
    });
  });

  app.use(router.routes());
  app.use(router.allowedMethods());

  app.on('error', (err) => {
    console.error('[server] unhandled error:', err);
  });

  return app;
}

export default createServer;
