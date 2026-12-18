# ICE DYNASTY — Beta 0.3

Telegram hockey manager beta with a real-world league directory for the 2026/27 season.

## Included in this beta
- Real club directory: 32 NHL, 22 KHL and 32 VHL clubs.
- Season-tagged, source-attributed featured player records.
- NHL official SVG logo URLs.
- New registration flow: choose league → choose real club → name your GM.
- `/leagues` — league counts; `/teams NHL|KHL|VHL` — team directory.
- `/realclub` — change selected club; `/roster` — player cards and IDs.
- `/story` — two opening story chapters; choices are saved and affect GM reputation.
- `/trade @username PLAYER_ID [THEIR_PLAYER_ID]` — send a player offer or a 1-for-1 swap.
- `/tradeinbox` — accept/reject offers. A manager must have opened the bot and have a public Telegram username.
- Existing profile, training, tactics, match simulation, economy, market and `/admin` features.

## Setup
1. Create a Telegram bot with @BotFather.
2. Copy `.env.example` to `.env` and add a NEW bot token.
3. Install Python 3.11+ and dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   python -m ice_dynasty
   ```
4. Open the bot and send `/start`.

## RelaxDev / GitHub
Set `BOT_TOKEN` in private environment variables/secrets. Do not commit `.env` or database files. Owner/Admin IDs remain configured in `ice_dynasty/config.py`.

## Important data and licensing notes
- NHL team logos use the league-hosted SVG pattern `https://assets.nhle.com/logos/nhl/svg/{TEAM}_dark.svg`.
- KHL and VHL team lists are season-specific. Their individual official crest files are not yet bundled in this beta; no fake logos are substituted.
- Player records are a curated subset, not complete active rosters. Each record stores its source description and season. Confirm the latest roster before using a player in a competitive match.
- This project is an independent fan/manager project. League/team names, logos and player likenesses may be protected marks/assets; public deployment or monetization may require permission. The data source does not itself grant trademark or image rights.

## Honest feature boundary
Real leagues and clubs are selectable and real player cards can be viewed/traded between beta manager rosters. However, the existing match simulator and standings are still the legacy beta engine and are not yet connected to the real 86-team league directory. Full 2026/27 real rosters, KHL/VHL logo files, real league schedules, regulation-specific standings, complete contract rules, playoffs and the full owner toolkit remain future work.
