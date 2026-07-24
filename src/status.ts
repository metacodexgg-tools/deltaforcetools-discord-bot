// 跨模块共享的机器人运行状态，供 /health 健康检查读取。
export const botStatus = {
  connected: false,
  username: '',
  latency: -1, // Discord 网关延迟(ms)，-1 表示未连接
  startedAt: 0,
};
