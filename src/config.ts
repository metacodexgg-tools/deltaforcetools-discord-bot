import path from 'path';
import dotenv from 'dotenv';

dotenv.config();

// Project root resolves correctly whether run via tsx (src/) or compiled (dist/)
const ROOT = path.resolve(__dirname, '..');

function intEnv(key: string, fallback: number): number {
  const v = parseInt(process.env[key] || '', 10);
  return Number.isFinite(v) && v > 0 ? v : fallback;
}

const invitePermissions = intEnv('INVITE_PERMISSIONS', 117824); // SendMessages, EmbedLinks, ReadHistory, UseSlash, AddReactions

export const config = {
  port: intEnv('PORT', 8000),

  discordToken: process.env.DISCORD_BOT_TOKEN || '',
  clientId: process.env.DISCORD_CLIENT_ID || '',
  guildId: process.env.DISCORD_GUILD_ID || '',

  apiBase: process.env.API_BASE_URL || `http://localhost:${process.env.PORT || '8000'}`,
  siteUrl: process.env.SITE_URL || 'https://deltaforcetools.gg',

  // 一键邀请链接（OAuth2 添加机器人流程），供 /invite 与欢迎帖使用
  invitePermissions,
  botInviteUrl: `https://discord.com/oauth2/authorize?client_id=${
    process.env.DISCORD_CLIENT_ID || ''
  }&scope=bot%20applications.commands&permissions=${invitePermissions}`,
  // 你自己的官方社区服务器（可选，展示在邀请帖里）
  supportServerUrl: process.env.SUPPORT_SERVER_URL || '',

  // 官方 weapon-loadouts 接口（实时数据源）。注意：不要在此硬编码密钥，统一从 .env 注入。
  apiToken: process.env.API_TOKEN || '',
  externalApiBase: process.env.EXTERNAL_API_BASE || 'https://deltaforcetools.gg',

  // 运营 / 反滥用配置
  enableAutoReply: process.env.ENABLE_AUTO_REPLY === 'true', // 默认关闭，公开服务器避免刷屏
  cooldownMs: intEnv('COOLDOWN_MS', 3000), // 每个用户两次查询最小间隔
  requestTimeoutMs: intEnv('REQUEST_TIMEOUT_MS', 8000), // 外部 API 请求超时
  imageTimeoutMs: intEnv('IMAGE_TIMEOUT_MS', 8000), // 图片下载超时
  maxRetries: intEnv('API_RETRIES', 1), // 外部 API 失败重试次数

  dirs: {
    root: ROOT,
    uploads: path.join(ROOT, 'data', 'uploads'),
    templates: path.join(ROOT, 'templates'),
    static: path.join(ROOT, 'static'),
  },
};

export type AppConfig = typeof config;
