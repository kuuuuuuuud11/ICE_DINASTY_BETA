# Changelog

## Beta 0.3 — Real Hockey World
- Added season 2026/27 directory: 32 NHL, 22 KHL and 32 VHL clubs.
- Added NHL official SVG logo URLs and season-tagged player records.
- Added a curated, source-tagged featured-player layer for NHL, KHL and VHL.
- New manager onboarding selects a real league and club.
- Added formatted real-player roster cards and stable player IDs.
- Added two opening narrative chapters with persistent choices and reputation effects.
- Added Telegram username identity and manager-to-manager trade offers; supports 1-for-1 player swaps.
- Added league/club/roster/story/trade commands.
- Existing simulation, training, finances and admin tools remain available as legacy beta systems.

## Known limitations
- KHL/VHL crest files are not bundled yet; their team directory is present but `logo_url` is empty until official club assets are sourced and cleared for use. NHL logos use the league's SVG asset endpoint.
- Featured players are not a complete roster database. The NHL source is opening-night roster data, KHL records are a curated list of verified players, and VHL records are a small sample. Player moves and ages need ongoing synchronization.
- Real-league calendar, standings, regulation-specific simulation and full salary/contract trading are not yet connected to the legacy simulation engine.
- The current trade workflow transfers player ownership inside the beta manager rosters; it does not represent or execute real-world professional transfers.
