# Changelog

All notable changes to Spoilcheck. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [SemVer](https://semver.org/).

## [0.1.0] - 2026-12-14

### Added
- Fetch.ai uAgent `spoilcheck` speaking the Agent Chat Protocol (`ChatMessage`, `ChatAcknowledgement`, `TextContent`, `StartSessionContent`, `EndSessionContent`), manifest published, mailbox enabled for Agentverse / ASI:One.
- Deterministic rules engine with limits from WHO Five Keys, USDA FSIS (2 h / 1 h above 32.2 °C, fridge ~4 h, freezer 48 h / 24 h), UK FSA (rice, reheating once, leftovers) and WHO/CDC infant-formula guidance. Every limit cited in `spoilcheck/guidance.py`.
- Verdicts EAT NOW / RE-BOIL / KEEP / THROW AWAY with clock-time deadlines, plus CHECK FIRST follow-up questions when a key fact is missing.
- Stricter handling for vulnerable eaters (baby, young child, pregnant, elderly, sick) and made-up infant formula.
- Rice and long-standing stews are THROW AWAY rather than RE-BOIL, because some bacterial toxins survive reheating.
- Food catalogue with West African, South Asian and Latin American dishes; unknown dishes mapped to the closest type and flagged.
- Live temperature and timezone from Open-Meteo (no key), with a hot-weather fallback when it's unavailable.
- Nebius Token Factory (open model, OpenAI-compatible) for parsing and guarded phrasing; regex fallback parser and template replies when no key is set.
- ASI:One Interactive Cards: quick-answer form for missing facts and a final plan card with "Power is back" / "Start over" buttons; plain text always included.
- Session memory per sender so follow-up answers update the plan.
- CLI (`python -m spoilcheck.cli`), 71 pytest tests, one-page site, demo script and submission template.
