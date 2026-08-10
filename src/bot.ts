import {
  Client,
  GatewayIntentBits,
  SlashCommandBuilder,
  EmbedBuilder,
  AttachmentBuilder,
  ActionRowBuilder,
  StringSelectMenuBuilder,
  StringSelectMenuOptionBuilder,
  ButtonBuilder,
  ButtonStyle,
  PermissionsBitField,
  ChannelType,
  ComponentType,
  ActivityType,
  Message,
  type Guild,
  type ChatInputCommandInteraction,
  type StringSelectMenuInteraction,
  type TextChannel,
} from 'discord.js';
import { REST } from '@discordjs/rest';
import { Routes } from 'discord.js';
import { config } from './config';
import { WeaponBuild } from './types';
import { fetchLoadouts, fetchDailyCodes, WeaponLoadoutError } from './api';
import { botStatus } from './status';
import { recordGuild, removeGuild } from './tracking';

// ===================== Anti-abuse: per-user cooldown (auto-cleaned) =====================

const cooldowns = new Map<string, number>();

function rateLimited(userId: string): number {
  const last = cooldowns.get(userId) ?? 0;
  const now = Date.now();
  const wait = config.cooldownMs - (now - last);
  if (wait > 0) return wait;
  cooldowns.set(userId, now);
  return 0;
}

// 每 10 分钟清理过期 cooldown 条目，防止 Map 无限增长（公开发布后用户量大）
setInterval(() => {
  const now = Date.now();
  for (const [id, ts] of cooldowns) {
    if (now - ts > config.cooldownMs * 10) cooldowns.delete(id);
  }
}, 600_000);

// ===================== Image (CDN has referer hotlink protection) =====================

async function fetchImageAsAttachment(imageUrl: string): Promise<AttachmentBuilder | null> {
  if (!imageUrl || !imageUrl.startsWith('http')) return null;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), config.imageTimeoutMs);
  try {
    const res = await fetch(imageUrl, {
      headers: { Referer: 'https://deltaforcetools.gg/', 'User-Agent': 'Mozilla/5.0' },
      signal: ctrl.signal,
    });
    if (!res.ok) return null;
    const buf = Buffer.from(await res.arrayBuffer());
    if (buf.length < 100) return null; // empty / too small = blocked by CDN
    const ext = /\.png/i.test(imageUrl) ? 'png' : 'jpg';
    return new AttachmentBuilder(buf, { name: `weapon.${ext}` });
  } catch {
    return null; // 图片失败不应影响主流程
  } finally {
    clearTimeout(timer);
  }
}

// ===================== Data fetch (throws on failure) =====================

async function getLoadouts(weapon?: string, mode?: string): Promise<WeaponBuild[]> {
  const { list } = await fetchLoadouts({
    weapon: weapon && weapon !== 'all' ? weapon : undefined,
    gameMode: mode && mode !== 'all' ? mode : undefined,
    pageSize: 50,
  });
  return list;
}

// ===================== Embed builders =====================

function errorEmbed(title: string, desc: string): EmbedBuilder {
  return new EmbedBuilder().setTitle(title).setDescription(desc).setColor(0xef4444);
}

function serviceErrorEmbed(): EmbedBuilder {
  return errorEmbed(
    '⚠️ Service Temporarily Unavailable',
    'The weapon-loadouts service is currently unreachable. Please try again in a few moments.\n\nIf this persists, the API may be down — check deltaforcetools.gg.',
  );
}

function buildEmbedSingle(b: WeaponBuild, attachment?: AttachmentBuilder | null): EmbedBuilder {
  // 防止异常超长字段破坏 embed（Discord 限制：title 256 / field value 1024 / total 6000）
  const code = (b.loadout_code || '').slice(0, 1000);
  const embed = new EmbedBuilder()
    .setTitle(`🎯 ${b.weapon_name} — ${b.game_mode}`)
    .setDescription(`**Loadout Code:**\n\`\`\`\n${code}\n\`\`\``)
    .setColor(0x22c55e);

  if (b.tags) embed.addFields({ name: 'Tags', value: b.tags.slice(0, 1000), inline: true });
  embed.addFields({ name: 'Author', value: (b.author || 'deltaforcetools.gg').slice(0, 100), inline: true });
  embed.addFields({ name: 'Type', value: (b.weapon_type || '—').slice(0, 100), inline: true });

  if (attachment) embed.setImage(`attachment://${attachment.name}`);

  const tips =
    b.description?.trim() ||
    (b.tags?.trim() ? `This build is tagged as: **${b.tags}**. Great for ${b.game_mode}!` : undefined);
  if (tips) embed.addFields({ name: '💡 Tips', value: tips.slice(0, 1000), inline: false });

  embed.addFields({
    name: '🔗 View Full Build',
    value: `[Open on deltaforcetools.gg](${config.siteUrl}/weapon-builds)`,
    inline: false,
  });

  embed.setFooter({
    text: '🔥 deltaforcetools.gg — Map, Auction Prices & Weapon Builds\nTry /popular /daily /auction /map',
  });
  return embed;
}

function embedFor(results: WeaponBuild[], query: string, attachment?: AttachmentBuilder | null): EmbedBuilder {
  if (!results.length) {
    return errorEmbed(
      'No Results Found',
      `No loadout found for **${query}**.\nBrowse all builds at: ${config.siteUrl}/weapon-builds`,
    ).addFields({
      name: 'Try Searching',
      value: 'Use `/loadout CI-19`, `/loadout AKM`, `/loadout K416` etc.',
      inline: false,
    });
  }
  return buildEmbedSingle(results[0], attachment);
}

function buildComponents(results: WeaponBuild[]): ActionRowBuilder<StringSelectMenuBuilder>[] {
  if (results.length <= 1) return [];
  const capped = results.slice(0, 25);
  const options = capped.map((b, i) => {
    const label = `${b.weapon_name} - ${b.game_mode}`;
    return new StringSelectMenuOptionBuilder()
      .setLabel(label.length > 100 ? label.slice(0, 97) + '...' : label)
      .setDescription((b.tags || b.weapon_type || '').slice(0, 100))
      .setValue(String(i));
  });
  const placeholder =
    results.length > 25
      ? `Select a build (showing 25 of ${results.length}; refine search)`
      : `Select a build (${results.length} available)...`;
  const menu = new StringSelectMenuBuilder().setCustomId('build_select').setPlaceholder(placeholder).addOptions(options);
  return [new ActionRowBuilder<StringSelectMenuBuilder>().addComponents(menu)];
}

function attachCollector(msg: Message, results: WeaponBuild[], components: ActionRowBuilder<StringSelectMenuBuilder>[]): void {
  if (!components.length) return;
  const collector = msg.createMessageComponentCollector({ componentType: ComponentType.StringSelect, time: 120_000 });
  collector.on('collect', async (i: StringSelectMenuInteraction) => {
    const idx = parseInt(i.values[0], 10);
    const sel = results[idx];
    if (!sel) return i.deferUpdate();
    try {
      const att = await fetchImageAsAttachment(sel.image_url);
      await i.update({ embeds: [buildEmbedSingle(sel, att)], components, files: att ? [att] : undefined });
    } catch {
      await i.deferUpdate();
    }
  });
  collector.on('end', async () => {
    const disabled = components.map((row) =>
      new ActionRowBuilder<StringSelectMenuBuilder>().addComponents(row.components[0].setDisabled(true)),
    );
    await msg.edit({ components: disabled }).catch(() => undefined);
  });
}

// ===================== Command definitions =====================

const MODE_CHOICES = [
  { name: 'Havoc Warfare', value: 'Havoc Warfare' },
  { name: 'Hazard Operations', value: 'Hazard Operations' },
];

const commands = [
  new SlashCommandBuilder()
    .setName('loadout')
    .setDescription('Search weapon loadout / 改枪码 by weapon name')
    .addStringOption((o) =>
      o
        .setName('weapon')
        .setDescription('Weapon name (CI-19, AKM, K416...)')
        .setRequired(true)
        .setMaxLength(50),
    )
    .addStringOption((o) =>
      o.setName('mode').setDescription('Game mode filter').setRequired(false).addChoices(...MODE_CHOICES),
    ),
  new SlashCommandBuilder()
    .setName('popular')
    .setDescription('Show the most popular weapon loadouts')
    .addStringOption((o) =>
      o.setName('mode').setDescription('Game mode filter').setRequired(false).addChoices(...MODE_CHOICES),
    ),
  new SlashCommandBuilder().setName('daily').setDescription('Get today’s daily codes'),
  new SlashCommandBuilder().setName('auction').setDescription('Check auction house prices'),
  new SlashCommandBuilder()
    .setName('map')
    .setDescription('View interactive maps (loot, extracts, spawns)')
    .addStringOption((o) =>
      o
        .setName('map')
        .setDescription('Pick a specific map')
        .setRequired(false)
        .addChoices(
          { name: 'Zero Dam', value: 'zero-dam' },
          { name: 'Layali Grove', value: 'layali-grove' },
          { name: 'Space City', value: 'space-city' },
          { name: 'Brakkesh', value: 'brakkesh' },
          { name: 'AZ3', value: 'az3' },
        ),
    ),
  new SlashCommandBuilder().setName('help').setDescription('List all commands and how to use the bot'),
  new SlashCommandBuilder()
    .setName('invite')
    .setDescription('Add DeltaForce Tools to your own server + see our reach'),
  new SlashCommandBuilder()
    .setName('stats')
    .setDescription('Bot growth: servers, total reach & top communities'),
];

async function registerCommands(): Promise<void> {
  if (!config.clientId) {
    console.warn('[bot] DISCORD_CLIENT_ID not set — skipping slash command registration.');
    return;
  }
  if (!config.discordToken) return;
  const rest = new REST({ version: '10' }).setToken(config.discordToken);
  const body = commands.map((c) => c.toJSON());
  try {
    if (config.guildId) {
      await rest.put(Routes.applicationGuildCommands(config.clientId, config.guildId), { body });
      console.log(`[bot] Registered ${body.length} commands to guild ${config.guildId}`);
    } else {
      await rest.put(Routes.applicationCommands(config.clientId), { body });
      console.log(`[bot] Registered ${body.length} global commands (may take up to 1h to propagate)`);
    }
  } catch (e) {
    console.error('[bot] Failed to register slash commands:', e);
  }
}

// ===================== Command handler (with global error boundary) =====================

async function handleCommand(interaction: ChatInputCommandInteraction): Promise<void> {
  const cmd = interaction.commandName;

  if (cmd === 'help') {
    await interaction.reply({
      embeds: [
        new EmbedBuilder()
          .setTitle('🤖 DeltaForce Tools — Commands')
          .setColor(0x22c55e)
          .setDescription('Search Delta Force weapon loadouts, maps, auctions & daily codes.')
          .addFields(
            { name: '/loadout <weapon> [mode]', value: 'Search a weapon build (e.g. `/loadout CI-19`). Pick from the dropdown if multiple.', inline: false },
            { name: '/popular [mode]', value: 'Top community loadouts right now.', inline: false },
            { name: '/daily', value: 'Today’s free redeem codes.', inline: false },
            { name: '/auction', value: 'Auction house price tracker.', inline: false },
            { name: '/map', value: '2D & 3D interactive maps (loot, extracts, spawns).', inline: false },
            { name: '/invite', value: 'Add the bot to your own server (one-click link).', inline: false },
            { name: '/stats', value: 'Our growth: servers, reach & top communities.', inline: false },
            { name: '/help', value: 'Show this message.', inline: false },
          )
          .setFooter({ text: '🔥 Powered by deltaforcetools.gg' }),
      ],
    });
    return;
  }

  if (cmd === 'invite') {
    const { guildCount, totalMembers } = computeReach();
    const embed = new EmbedBuilder()
      .setTitle('➕ Add DeltaForce Tools to your server')
      .setDescription(
        `Bring free weapon loadouts, daily codes, auction prices & maps to your community!\n\n` +
          `🔥 Already helping **${guildCount}** server${guildCount === 1 ? '' : 's'} with **${totalMembers.toLocaleString()}** players.`,
      )
      .setColor(0x22c55e)
      .addFields({ name: '🌐 Website', value: `[deltaforcetools.gg](${config.siteUrl})`, inline: true });
    if (config.supportServerUrl) {
      embed.addFields({ name: '💬 Community', value: `[Join our Discord](${config.supportServerUrl})`, inline: true });
    }
    embed.setFooter({ text: '🔥 deltaforcetools.gg — Loadouts, Maps, Auction & Daily Codes' });
    // 非 ephemeral：让频道里其他人也能看到并点击 → 裂变
    await interaction.reply({ embeds: [embed], components: [inviteRow()] });
    return;
  }

  if (cmd === 'stats') {
    const { guildCount, totalMembers } = computeReach();
    const embed = new EmbedBuilder()
      .setTitle('📈 DeltaForce Tools — Growth')
      .setDescription('Our reach across all connected communities.')
      .setColor(0x3b82f6)
      .addFields(
        { name: '🏠 Servers', value: String(guildCount), inline: true },
        { name: '👥 Players Reached', value: totalMembers.toLocaleString(), inline: true },
      );
    const liveGuilds = clientRef ? Array.from(clientRef.guilds.cache.values()) : [];
    const top = [...liveGuilds].sort((a, b) => b.memberCount - a.memberCount).slice(0, 5);
    if (top.length) {
      top.forEach((g, i) => {
        embed.addFields({
          name: `#${i + 1}  ${g.name}`,
          value: `${g.memberCount.toLocaleString()} members`,
          inline: false,
        });
      });
    } else {
      embed.addFields({ name: '🌱', value: 'No communities tracked yet — use /invite to add us!', inline: false });
    }
    embed.setFooter({ text: '🔥 deltaforcetools.gg — Invite the bot: /invite' });
    await interaction.reply({ embeds: [embed] });
    return;
  }

  if (cmd === 'daily') {
    await interaction.deferReply();
    try {
      const codes = await fetchDailyCodes();
      if (!codes.length) {
        // 解析失败（网站改版等）→ 回退到链接，不显示"没有代码"以免误导
        await interaction.editReply({
          embeds: [
            new EmbedBuilder()
              .setTitle('📋 Daily Codes')
              .setDescription(`Get today's free redeem codes!\n\n👉 [Check Daily Codes →](${config.siteUrl})`)
              .setColor(0x3b82f6)
              .setFooter({ text: '🔥 deltaforcetools.gg — Updated daily at 08:00!' }),
          ],
        });
        return;
      }
      const dateStr = codes[0]?.date || new Date().toISOString().slice(0, 10).replace(/-/g, '/');
      const embed = new EmbedBuilder()
        .setTitle(`📋 Daily Codes — ${dateStr}`)
        .setColor(0x3b82f6)
        .setDescription('Redeem these codes in-game for free rewards!');
      codes.forEach((c) => {
        embed.addFields({ name: `🗺️ ${c.map}`, value: `\`\`\`${c.code}\`\`\``, inline: true });
      });
      embed.addFields({
        name: '🔗 More Info',
        value: `[Visit deltaforcetools.gg →](${config.siteUrl})`,
        inline: false,
      });
      embed.setFooter({ text: '🔥 deltaforcetools.gg — Updated daily at 08:00!' });
      await interaction.editReply({ embeds: [embed] });
    } catch {
      // 网络故障 → 也回退到链接
      await interaction.editReply({
        embeds: [
          new EmbedBuilder()
            .setTitle('📋 Daily Codes')
            .setDescription(`Couldn't fetch codes right now. Please check directly:\n\n👉 [Daily Codes →](${config.siteUrl})`)
            .setColor(0x3b82f6)
            .setFooter({ text: '🔥 deltaforcetools.gg' }),
        ],
      });
    }
    return;
  }

  if (cmd === 'auction') {
    await interaction.reply({
      embeds: [
        new EmbedBuilder()
          .setTitle('💰 Auction House')
          .setDescription(
            `Track real-time prices, profit margins & sell timing!\n\n👉 [Open Auction Tracker →](${config.siteUrl}/auction-house)`,
          )
          .setColor(0xa855f7)
          .setFooter({ text: '🔥 deltaforcetools.gg — Real-time auction data' }),
      ],
    });
    return;
  }

  if (cmd === 'map') {
    const mapChoice = interaction.options.getString('map') || undefined;
    const MAPS = [
      { name: 'Zero Dam', slug: 'zero-dam', desc: 'Hazard Operations — dams, military facilities' },
      { name: 'Layali Grove', slug: 'layali-grove', desc: 'Hazard Operations — desert village & caves' },
      { name: 'Space City', slug: 'space-city', desc: 'Hazard Operations — urban high-rise complex' },
      { name: 'Brakkesh', slug: 'brakkesh', desc: 'Hazard Operations — industrial port zone' },
      { name: 'AZ3', slug: 'az3', desc: 'Hazard Operations — newest operation map' },
    ];
    if (mapChoice) {
      const sel = MAPS.find((m) => m.slug === mapChoice || m.name === mapChoice);
      if (sel) {
        await interaction.reply({
          embeds: [
            new EmbedBuilder()
              .setTitle(`🗺️ ${sel.name} — Interactive Map`)
              .setDescription(`${sel.desc}\n\n👉 [Open ${sel.name} Map →](${config.siteUrl}/map/${sel.slug})`)
              .setColor(0x14b8a6)
              .setFooter({ text: '🔥 deltaforcetools.gg — Loot, extracts, spawns & more' }),
          ],
        });
        return;
      }
    }
    const embed = new EmbedBuilder()
      .setTitle('🗺️ Interactive Maps')
      .setDescription('Explore all Delta Force maps with loot locations, extraction points & spawn data.')
      .setColor(0x14b8a6);
    MAPS.forEach((m) => {
      embed.addFields({
        name: m.name,
        value: `${m.desc}\n👉 [Open Map →](${config.siteUrl}/map/${m.slug})`,
        inline: false,
      });
    });
    embed.setFooter({ text: '🔥 deltaforcetools.gg — 2D & 3D interactive maps' });
    await interaction.reply({ embeds: [embed] });
    return;
  }

  if (cmd === 'loadout' || cmd === 'popular') {
    await interaction.deferReply();
    try {
      if (cmd === 'loadout') {
        const weapon = interaction.options.getString('weapon') || '';
        const mode = interaction.options.getString('mode') || undefined;
        const results = await getLoadouts(weapon, mode);
        const attachment = results.length > 0 ? await fetchImageAsAttachment(results[0].image_url) : null;
        const embed = embedFor(results, weapon, attachment);
        const components = buildComponents(results);
        const msg = await interaction.editReply({
          embeds: [embed],
          components,
          files: attachment ? [attachment] : undefined,
        });
        attachCollector(msg as Message, results, components);
      } else {
        const mode = interaction.options.getString('mode') || undefined;
        const results = await getLoadouts(undefined, mode);
        const top = results.slice(0, 5);
        if (!top.length) {
          await interaction.editReply({
            embeds: [errorEmbed('No Results Found', `No popular loadouts${mode ? ` for ${mode}` : ''} right now.`)],
          });
          return;
        }
        const embed = new EmbedBuilder().setTitle('🔥 Most Popular Loadouts').setColor(0xfacc15);
        top.forEach((b, i) => {
          embed.addFields({
            name: `#${i + 1} — ${b.weapon_name} (${b.game_mode})`,
            value: `\`\`\`\n${b.loadout_code.slice(0, 900)}\n\`\`\`\n${b.tags} | [Details](${config.siteUrl}/weapon-builds)`,
            inline: false,
          });
        });
        embed.setFooter({ text: '🔥 deltaforcetools.gg — Try /loadout /daily /auction /map' });
        await interaction.editReply({ embeds: [embed] });
      }
    } catch (e) {
      console.error('[bot] command error:', e);
      const embed =
        e instanceof WeaponLoadoutError && e.code === 401
          ? errorEmbed('⚠️ Configuration Error', 'The bot’s API token is invalid. Please contact the bot owner.')
          : serviceErrorEmbed();
      try {
        await interaction.editReply({ embeds: [embed] });
      } catch {
        /* already expired */
      }
    }
    return;
  }
}

// ===================== Fission: invite / stats / guild tracking =====================

// 实时统计机器人当前覆盖的服务器数与玩家数（用于社交证明）
function computeReach(): { guildCount: number; totalMembers: number } {
  const guilds = clientRef ? Array.from(clientRef.guilds.cache.values()) : [];
  return {
    guildCount: guilds.length,
    totalMembers: guilds.reduce((s, g) => s + (g.memberCount || 0), 0),
  };
}

// 一行"添加机器人"链接按钮，复用 OAuth2 邀请链接
function inviteRow(): ActionRowBuilder<ButtonBuilder> {
  const btn = new ButtonBuilder()
    .setLabel('Add to Server')
    .setStyle(ButtonStyle.Link)
    .setURL(config.botInviteUrl)
    .setEmoji('🔗');
  return new ActionRowBuilder<ButtonBuilder>().addComponents(btn);
}

// 在刚加入的服务器里找一个机器人能发消息的文字频道（优先 system / general / bot / welcome）
function findPostableChannel(guild: Guild): TextChannel | null {
  const me = guild.members.me;
  if (!me) return null;
  const textChannels = Array.from(guild.channels.cache.values()).filter(
    (c): c is TextChannel => c.type === ChannelType.GuildText,
  );
  const score = (c: TextChannel): number => {
    const n = c.name.toLowerCase();
    if (guild.systemChannelId && c.id === guild.systemChannelId) return 0;
    if (n.includes('general')) return 1;
    if (n.includes('bot')) return 2;
    if (n.includes('welcome')) return 3;
    return 9;
  };
  const ranked = [...textChannels].sort((a, b) => score(a) - score(b));
  for (const c of ranked) {
    const perms = c.permissionsFor(me);
    if (perms?.has(PermissionsBitField.Flags.SendMessages) && perms.has(PermissionsBitField.Flags.EmbedLinks)) {
      return c;
    }
  }
  return null;
}

// 进新服自动发欢迎帖：既是落地引导，也是"二次传播"入口（帖里带邀请链接）
async function postWelcome(guild: Guild): Promise<void> {
  const channel = findPostableChannel(guild);
  if (!channel) return;
  const desc = [
    `Free Delta Force tools are now live in **${guild.name}**!`,
    '',
    '• `/loadout <weapon>` — search weapon build codes',
    '• `/daily` — today’s free redeem codes',
    '• `/auction` — real-time auction prices',
    '• `/map` — interactive loot / extract maps',
    '',
    `🌐 [deltaforcetools.gg](${config.siteUrl})`,
  ].join('\n');
  const embed = new EmbedBuilder()
    .setTitle('🤖 DeltaForce Tools is here!')
    .setDescription(desc)
    .setColor(0x22c55e)
    .setFooter({ text: '🔥 deltaforcetools.gg — Invite me to more servers with /invite' });
  await channel.send({ embeds: [embed], components: [inviteRow()] });
}

// 周期刷新各服务器成员数，保证 /stats 与看板数据新鲜
function refreshGuildTracking(): void {
  if (!clientRef) return;
  for (const g of clientRef.guilds.cache.values()) {
    recordGuild({ id: g.id, name: g.name, memberCount: g.memberCount });
  }
}

// ===================== Bot setup =====================

const WEAPON_KEYWORDS = [
  'ci-19', 'akm', 'k416', 'aug', 'as val', 'ak-12', 'm7', 'smg-45', 's12k', 'svd',
  'mp5', 'm249', 'pp-19', 'sr-25', 'vector', 'scar-h', 'scar-l', 'g36', 'm4a1', 'pkp',
  'qbz-95', 'aks-74', 'sr-3m', 'awm', 'vss', 'g3', 'mcx', 'sg552', 'm16a4', 'car-15',
  'r93', 'sv-98', 'mp7',
];

let clientRef: Client | null = null;

export async function startBot(): Promise<void> {
  if (!config.discordToken) {
    console.warn('[bot] DISCORD_BOT_TOKEN not set — Discord bot disabled.');
    return;
  }
  if (!config.apiToken) {
    console.warn('[bot] API_TOKEN not set — loadout queries will fail. Set it in .env.');
  }

  const client = new Client({
    intents: [GatewayIntentBits.Guilds, GatewayIntentBits.GuildMessages, GatewayIntentBits.MessageContent],
  });
  clientRef = client;

  client.once('clientReady', () => {
    botStatus.connected = true;
    botStatus.username = client.user?.tag ?? '';
    botStatus.startedAt = Date.now();
    client.user?.setActivity('/loadout — deltaforcetools.gg', { type: ActivityType.Listening });
    refreshGuildTracking(); // 上线即同步一次服务器快照
    console.log(`[bot] Logged in as ${botStatus.username} (ID: ${client.user?.id})`);
    console.log(`[bot] Live API: ${config.externalApiBase}  |  Site: ${config.siteUrl}`);
    console.log('[bot] Try: /loadout CI-19');
  });

  client.on('interactionCreate', async (interaction) => {
    if (!interaction.isChatInputCommand()) return;

    // 限速仅针对会打外部 API 的命令
    const dataCmd = ['loadout', 'popular', 'daily'].includes(interaction.commandName);
    if (dataCmd) {
      const wait = rateLimited(interaction.user.id);
      if (wait > 0) {
        try {
          await interaction.reply({
            embeds: [
              errorEmbed('⏳ Slow down', `Please wait **${(wait / 1000).toFixed(1)}s** before searching again.`),
            ],
            ephemeral: true,
          });
        } catch {
          /* ignore */
        }
        return;
      }
    }

    try {
      await handleCommand(interaction);
    } catch (e) {
      console.error('[bot] unhandled interaction error:', e);
      try {
        const embed = serviceErrorEmbed();
        if (interaction.deferred || interaction.replied) await interaction.editReply({ embeds: [embed] });
        else await interaction.reply({ embeds: [embed], ephemeral: true });
      } catch {
        /* ignore */
      }
    }
  });

  // 自动回复：默认关闭，开启后仍需 @提及本机器人（避免公开服务器刷屏）
  client.on('messageCreate', async (message) => {
    if (!config.enableAutoReply) return;
    if (message.author.bot) return;
    if (!client.user || !message.mentions.has(client.user)) return;

    const content = message.content.toLowerCase();
    let mentioned: string | null = null;
    for (const w of WEAPON_KEYWORDS) {
      if (content.includes(w)) {
        mentioned = w;
        break;
      }
    }
    if (!mentioned) return;
    if (rateLimited(message.author.id) > 0) return;

    try {
      const results = await getLoadouts(mentioned);
      if (!results.length) return;
      const embed = embedFor(results, mentioned);
      const components = buildComponents(results);
      const msg = await message.reply({ embeds: [embed], components });
      attachCollector(msg as Message, results, components);
    } catch {
      /* 自动回复失败静默忽略，不影响主流程 */
    }
  });

  // ===================== 裂变：服务器归属与二次传播 =====================
  client.on('guildCreate', async (guild) => {
    recordGuild({ id: guild.id, name: guild.name, memberCount: guild.memberCount });
    console.log(`[bot] Joined guild "${guild.name}" (${guild.memberCount} members)`);
    // 进新服自动发欢迎帖，帖内含邀请链接 → 该服成员可见并继续传播
    await postWelcome(guild).catch(() => undefined);
  });

  client.on('guildDelete', (guild) => {
    removeGuild(guild.id);
    console.log(`[bot] Left guild "${guild.name}" (${guild.id})`);
  });

  // 每 30 分钟刷新一次各服务器成员数，保持 /stats 与看板数据新鲜
  setInterval(refreshGuildTracking, 30 * 60_000);

  // 网关延迟心跳，供 /health 使用
  setInterval(() => {
    if (client.isReady()) botStatus.latency = client.ws.ping;
  }, 15_000);

  await registerCommands();
  await client.login(config.discordToken);
}

export function stopBot(): void {
  if (clientRef) {
    clientRef.destroy();
    clientRef = null;
  }
  botStatus.connected = false;
}
