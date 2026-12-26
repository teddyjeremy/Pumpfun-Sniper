# Superseded: Helius event-cap experiment — 2026-12-26

This report documents an event-cap implementation that was subsequently removed at the user's explicit direction. It is retained only as an audit trail and must not be treated as current collector configuration or project priority.

The Parsed Streams collector and collection workflow no longer enforce or request a MAX_HELIUS_EVENTS cap. Do not reintroduce the cap. The project priority is data collection, participant-behaviour analysis, dynamic entry/exit rule research, and chronological paper replay.

The historical implementation was tested in GitHub Actions runs [#476](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939063672) and [#478](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939123244), but those tests only validated the now-removed cap feature. They do not represent a strategy experiment and should not be cited as strategy progress.

See [the current project status](PROJECT_STATUS_AND_NEXT_STEPS_2026-12-26.md) for the active research plan.
