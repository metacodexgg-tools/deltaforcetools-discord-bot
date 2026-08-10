# Contributing to DeltaForce Tools Bot

Thanks for your interest in contributing! 🎯

## Getting Started

1. Fork this repo
2. Clone your fork: `git clone https://github.com/<your-username>/deltaforce-discord-bot.git`
3. Install: `npm install`
4. Copy `.env.example` to `.env` and fill in your tokens
5. Run: `npm run dev`

## Development Workflow

```bash
npm run dev        # tsx watch — hot reload on save
npm run typecheck  # type-check only (no emit)
npm run build      # compile to dist/
```

## Pull Request Checklist

- [ ] Code passes `npm run typecheck`
- [ ] No new dependencies unless necessary
- [ ] Keep embed footers/links pointing to deltaforcetools.gg (this is how we sustain the project)
- [ ] Test your changes in a Discord server before submitting

## Areas We Need Help With

- 🌍 **Translations** — bot responses in more languages
- 🗺️ **Map data** — new maps, loot spots, extraction points
- 📊 **Dashboard** — improve the `/growth` page with charts
- 🐛 **Bugs** — report via GitHub Issues

## Code Style

- TypeScript strict mode
- No `any` types — use proper interfaces
- Embeds use Discord.js `EmbedBuilder`
- Config goes in `.env`, not hardcoded

## Reporting Bugs

Open a [GitHub Issue](../../issues) with:
1. What you expected
2. What happened
3. Steps to reproduce
4. Your `.env` config (redact tokens!)

## License

By contributing, you agree your code will be licensed under [MIT](LICENSE).
