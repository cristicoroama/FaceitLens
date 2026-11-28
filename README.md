<div align="center">

<img src="frontend/public/logo512.png" alt="FaceitLens logo" width="96" />

# FaceitLens

**HLTV-style stats for every FACEIT CS2 player.**
ELO, match history, map performance, trust score and live matches, all in one place.

[![Website](https://img.shields.io/badge/faceit--lens.com-open%20site-ff6a21?style=for-the-badge)](https://faceit-lens.com)
[![Discord bot](https://img.shields.io/badge/Discord-add%20the%20bot-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://faceit-lens.com/discordbot)
[![License: MIT](https://img.shields.io/badge/license-MIT-3dd67f?style=for-the-badge)](LICENSE)

<br />

<img src="frontend/public/og.png" alt="FaceitLens preview" width="820" />

</div>

---

## What it does

Type a FACEIT nickname, a Steam ID or a profile link and get the full picture in a second.

| | |
|---|---|
| **Player profiles** | ELO and level, lifetime and last-30 stats, HLTV 2.0 style rating, K/D, ADR, KAST, entry and clutch numbers, map-by-map breakdown, ELO history and season reports |
| **Trust score** | Account age, CS2 hours, Steam level, bans and FACEIT activity rolled into one legitimacy score, plus a dedicated smurf checker |
| **Match rooms** | Full scoreboards, win probability, player of the match, and every player's night compared to their own 30-match average |
| **Live** | See who is in a match right now, with live hub and championship matches |
| **Leaderboards** | Official FACEIT ladders for every region and country, plus a world map of where the top players come from |
| **Teammates & rivals** | Best teammates, synergy, nemeses and *Have We Met?* for any two players |
| **Major Pick'em** | Swiss-bracket simulator with private leagues for you and your friends |
| **Demo stats** | Parse a match demo for real rating, trades, utility and economy |
| **Extras** | Pro player settings, ProGuesser, CS2 server status, stream overlay, profile share cards and Wrapped |

Available in **English, Русский, Polski and Українська**.

## Discord bot

Bring FACEIT stats straight into your server.

- `/elo`, `/stats`, `/profile`, `/last`, `/maps` for any player, with images
- `/compare` and `/h2h` between two players
- `/leaderboard` with a live ELO table of your server
- `/track` to post match results in a channel automatically
- Verified level roles that update on their own

👉 [Add the bot to your server](https://faceit-lens.com/discordbot)

## Tech stack

| Part | Built with |
|---|---|
| Frontend | React 18, Vite, React Router, Tailwind v4, Recharts, hosted on Vercel |
| Backend | Django, PostgreSQL, hosted on Render |
| Data | FACEIT Data API, Steam Web API, Leetify, Liquipedia |
| Bot | discord.py |
| Extension | Chrome / Edge, Manifest V3 |

```
frontend/           React app + Vercel functions (SSR for player pages, OG images, sitemaps)
backend/            Django API (tracker app)
discord_bot/        Discord bot
browser_extension/  Browser extension
```

## Run it locally

**Backend**

```bash
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Needs `FACEIT_API_KEY` in the environment. `STEAM_API_KEY`, `ANTHROPIC_API_KEY` and `DATABASE_URL` are optional.

**Frontend**

```bash
cd frontend
npm ci
npm run dev
```

Point it at your backend with `VITE_API_URL` in `frontend/.env.local`.

## Contributing

Bug reports and ideas are welcome. Open an [issue](https://github.com/cristicoroama/FaceitLens/issues) or use the feedback page on the site.

## Disclaimer

FaceitLens is an independent project. It is not affiliated with, endorsed by or sponsored by FACEIT Ltd. or Valve Corporation. Counter-Strike and Steam are trademarks of Valve Corporation; FACEIT is a trademark of FACEIT Ltd. Trust and smurf scores are automated estimates from public stats, not accusations.

---

<div align="center">

Made by [@cristicoroama](https://github.com/cristicoroama) · [coroamamh@gmail.com](mailto:coroamamh@gmail.com)

⭐ If FaceitLens helped you, give the repo a star.

</div>
