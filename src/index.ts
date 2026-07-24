import { createServer } from './server';
import { startBot, stopBot } from './bot';
import { config } from './config';

const app = createServer();

const server = app.listen(config.port, () => {
  console.log('='.repeat(50));
  console.log('  DeltaForce Tools — Node.js (Koa + TypeScript)');
  console.log('='.repeat(50));
  console.log(`  [server] Admin panel: http://localhost:${config.port}`);
  console.log(`  [server] API:         http://localhost:${config.port}/api/builds`);
  console.log(`  [server] Health:      http://localhost:${config.port}/health`);
  console.log(`  [server] Site URL:    ${config.siteUrl}`);
  console.log('='.repeat(50));
});

// Start the Discord bot (does not block the HTTP server).
startBot().catch((err) => {
  console.error('[bot] Failed to start:', err);
});

// ===================== Graceful shutdown =====================
let shuttingDown = false;
async function shutdown(signal: string): Promise<void> {
  if (shuttingDown) return;
  shuttingDown = true;
  console.log(`\n[shutdown] received ${signal}, closing gracefully...`);
  stopBot();
  server.close(() => {
    console.log('[shutdown] HTTP server closed.');
    process.exit(0);
  });
  // 兜底：5s 后强制退出
  setTimeout(() => {
    console.error('[shutdown] force exit after timeout.');
    process.exit(1);
  }, 5000).unref();
}

process.on('SIGINT', () => void shutdown('SIGINT'));
process.on('SIGTERM', () => void shutdown('SIGTERM'));
