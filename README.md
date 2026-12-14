# Spoilcheck

**Power's out. What can you still eat?**

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

Spoilcheck is a Fetch.ai uAgent you chat with in ASI:One. Tell it what food you have, where it has been and when the power went off. It checks the live temperature where you are and sorts every item into **EAT NOW**, **RE-BOIL**, **KEEP** or **THROW AWAY**, each with a clock-time deadline and a one-line reason, then gives you a short plan in order.

| | |
|---|---|
| Agent name | `spoilcheck` |
| Agent address | `agent1qwd3803det92fqznn7k4d76l2qxtld4empy6gded0vm45tma9fsm7af6zxh` (Agentverse Hosted Agent) |
| Agentverse profile | https://agentverse.ai/agents/details/agent1qwd3803det92fqznn7k4d76l2qxtld4empy6gded0vm45tma9fsm7af6zxh/profile |
| Chat on ASI:One | https://asi1.ai/ai/agent1qwd3803det92fqznn7k4d76l2qxtld4empy6gded0vm45tma9fsm7af6zxh |
| Demo video (4:29) | https://youtu.be/JMT_QtQh8Tk |
| Example chat | https://asi1.ai/shared-chat/74867562-b0b3-4d96-aa75-e97374d54f42 |
| Built for | Merry Shipmas hackathon: Fetch.ai "Build an AI Agent That Gets Hired" (optional Nebius open-model path, see below) |

## Try it in 1 minute

1. Open the agent on ASI:One: https://asi1.ai/ai/agent1qwd3803det92fqznn7k4d76l2qxtld4empy6gded0vm45tma9fsm7af6zxh
2. Send: `Power went off at 6am in Lagos. I have a pot of stew, rice from last night and raw chicken in the freezer.`
3. Answer its follow-up questions in the card or in plain text, and it updates the plan.

The live hosted agent runs with the LLM off (regex parser + templates). The verdicts always come from the deterministic rules, with or without an LLM.

---

## The problem

In much of the world the power goes off often and the air is above 30 °C. Cooks in Lagos, Accra, Karachi or Dhaka make the same call several times a week: the light went at 2 pm, there's a pot of stew on the stove, rice from this morning and chicken in the freezer. What can still be eaten, what needs re-boiling, and what has to go?

Official advice exists, but it's spread across WHO, USDA and UK FSA pages, written in Fahrenheit for houses with steady power, and doesn't say what to do with egusi soup or jollof rice. People either throw away good food they can't afford to lose, or eat food that makes the family sick. Re-boiling feels like a fix, but some bacterial toxins (in rice left out, for example) survive boiling.

## Who it's for

- Home cooks and parents in hot places with power cuts and no reliable fridge or generator.
- Small food sellers and caterers who hold food without steady cold storage.
- Anyone feeding someone more at risk: a baby on formula, someone pregnant, an older relative, someone sick.

## What it does

```
User (ASI:One chat)
   │  "Power went off at 2pm in Lagos. Pot of stew, rice from this morning,
   │   raw chicken in the freezer. No generator."
   ▼
┌──────────────────────────── Spoilcheck uAgent (Agent Chat Protocol) ───────────────────────────┐
│ 1. Parse        LLM on Nebius (open model) → JSON  ──fails / no key──▶ regex fallback parser  │
│                 items · state · storage · since when · city · outage time · vulnerable eaters │
│ 2. Weather      Open-Meteo geocoding + forecast (no key) → local timezone + hourly °C         │
│                 down? → assume >32 °C (strict 1-hour rule) and say so                         │
│ 3. Rules        deterministic Python, unit-tested, NO LLM: WHO / USDA FSIS / UK FSA limits    │
│ 4. Reply        verdict + deadline + reason per item, plan in order, follow-up questions      │
│                 template text (LLM may rephrase, but is rejected if any verdict/time changes) │
│ 5. Card         ASI:One Interactive Card: quick-answer form or final plan (text fallback)     │
│ 6. Memory       per-sender session so "it was in the fridge" updates the plan                 │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
```

The LLM never decides whether food is kept or thrown away. It only reads the message into structured data and, optionally, rewrites the reply. If its rewrite drops or changes any verdict or deadline, or uses the word "safe", Spoilcheck discards it and sends the template reply.

### Sample reply (from the local CLI, live Lagos weather)

```
🔴 THROW AWAY — Stew: out for about 7 h 30 min, past the 2-hour limit for food out of the fridge;
   re-boiling won't remove toxins some bacteria make while food sits warm.
🟢 KEEP until 18:00 — Rice: a closed fridge keeps food cold for about 4 hours without power; keep the
   door shut, and if the power isn't back by then, use it or cook it.
🟢 KEEP until tomorrow 14:00 — Raw chicken: assuming half full, a freezer holds about 24 hours
   (48 if full) with the door shut; keep it closed.

Plan, in order
1. Throw away: Stew. Wash your hands and the containers after.
2. Keep the fridge/freezer shut. If the power isn't back by 18:00, check in with me again.
```

Full outputs for the three demo scenarios are in [`docs/`](docs/).

## The rules (and where each number comes from)

Every limit lives in [`spoilcheck/guidance.py`](spoilcheck/guidance.py) with the exact sentence it comes from. We only use limits the sources state.

| Rule | Limit | Source |
|---|---|---|
| Food out of the fridge | 2 hours | USDA FSIS Danger Zone; WHO Five Keys ("Do not leave cooked food at room temperature for more than 2 hours") |
| Air above 90 °F (32.2 °C) | 1 hour | USDA FSIS Danger Zone |
| Cooked rice | chill within about 1 hour; fridge max 24 h; reheat once | UK FSA Home food fact checker |
| Rice / stew left out too long | **THROW AWAY**, not re-boil: toxins from *Bacillus cereus* and *Staph. aureus* "cannot be eliminated by reheating" | Centre for Food Safety HK; CDC ("cooking ... does not destroy the toxin") |
| Fridge without power, door shut | about 4 hours | USDA FSIS Keeping Food Safe During an Emergency |
| Freezer without power, door shut | about 48 h full / 24 h half full | USDA FSIS (same page) |
| Thawed freezer food | ice crystals and fridge-cold → can refreeze; thawed and warm > 2 h → discard | USDA FSIS (same page) |
| Shelf-stable | bread, tortillas, whole fruit, raw vegetables → keep | USDA FSIS (same page, save/discard table) |
| Reheat | 165 °F / 74 °C or steaming hot; soups and stews to a boil (70 °C); reheat once | USDA FSIS; WHO Five Keys; UK FSA Cooking your food |
| Hot holding | above 60 °C | WHO Five Keys |
| Leftovers in a working fridge | eat within 48 h | UK FSA chill guidance |
| Made-up infant formula | discard after 2 h; finish within 1 h of starting a feed; leftovers go; during outages make each feed fresh | WHO/FAO powdered infant formula guidelines; CDC emergency formula guidance |

**Our own design choices** (not from a source, and marked as such in the code):
- Vulnerable eaters (baby, young child, pregnant, elderly, sick): use the stricter official limit (1 hour) at any temperature, and never give KEEP when a key fact is missing.
- Freezer fill unknown → assume half full (24 h).
- Weather unavailable → assume above 32 °C (1-hour rule) and tell the user.
- Vague times ("this morning") → the earliest likely clock time, stated in the reply.
- Where it was stored unknown → test both likely places; if they disagree, ask (CHECK FIRST) and say what each answer would mean.
- Unknown dish → closest food type, flagged as unsure, leaning to the lower-risk answer.

Spoilcheck says "lower risk", never "safe".

### Food catalogue

Rice dishes (rice, jollof, fried rice, coconut rice, biryani, waakye), stews and soups (tomato stew, egusi, okra, ogbono, pepper soup, efo riro, curry, dal, sauces), beans, ogi/pap, moi moi, akara, yam, pasta, potatoes, swallows (fufu, amala, eba, pounded yam, banku, ugali), cooked and raw meat, chicken and fish, eggs, milk and yoghurt, zobo, kunu, cut fruit, whole fruit and vegetables, bread, tortillas, chapati, dry garri, infant formula (made-up and powder). See [`spoilcheck/catalogue.py`](spoilcheck/catalogue.py).

## Sources (fetched and read 2026-12-14)

- WHO, Five keys to safer food (poster): https://www.who.int/publications/i/item/WHO-SDE-PHE-FOS-01.1
- WHO, Five keys to safer food manual: https://www.who.int/publications/i/item/9789241594639
- WHO/FAO, Safe preparation, storage and handling of powdered infant formula: https://www.who.int/publications/i/item/9789241595414
- USDA FSIS, "Danger Zone" (40 °F - 140 °F): https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/danger-zone-40f-140f
- USDA FSIS, Keeping Food Safe During an Emergency: https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/keeping-food-safe-during
- UK FSA, How to chill, freeze and defrost food safely: https://www.gov.uk/government/publications/how-to-chill-freeze-and-defrost-food-safely/how-to-chill-freeze-and-defrost-food-safely
- UK FSA, Cooking your food: https://www.gov.uk/government/publications/cooking-your-food/cooking-your-food
- UK FSA, Home food fact checker (rice): https://www.gov.uk/government/publications/home-food-fact-checker/home-food-fact-checker
- CDC, Prepare and Store Powdered Infant Formula in an Emergency: https://www.cdc.gov/infant-feeding-emergencies-toolkit/php/powdered-infant-formula.html
- CDC, About Staph Food Poisoning: https://www.cdc.gov/staph-food-poisoning/about/index.html
- Centre for Food Safety (Hong Kong), Heat-stable toxins from *B. cereus* and *S. aureus*: https://www.cfs.gov.hk/english/multimedia/multimedia_pub/multimedia_pub_fsf_193_01.html
- Open-Meteo APIs: https://open-meteo.com/en/docs · terms: https://open-meteo.com/en/terms
- Nebius Token Factory API: https://docs.tokenfactory.nebius.com/api-reference/introduction · model catalog: https://tokenfactory.nebius.com/models/catalog
- Fetch.ai Agent Chat Protocol: https://innovationlab.fetch.ai/resources/docs/agent-communication/agent-chat-protocol
- ASI:One Interactive Cards: https://innovationlab.fetch.ai/resources/docs/interactive-cards/asi-interactive-cards

## Limits (please read)

- Spoilcheck gives **lower-risk guidance based on general rules**, not a guarantee and not medical advice. It can't see, smell or test your food. When in doubt, throw it out.
- The official limits were written for typical homes; real fridges, pots and kitchens vary. Time limits are the main control: if food looks, smells or tastes off, throw it away even if it's inside its deadline.
- The air temperature is for your city, not your kitchen, which is often hotter.
- It doesn't cover chemical hazards, allergies, mould on dry goods, home canning, breast milk storage, or food from flooded areas.
- The regex fallback parser understands common phrasings in English. Unusual phrasing may need the LLM parser or a follow-up answer.
- If anyone has severe vomiting, bloody diarrhoea, high fever or signs of dehydration, get medical help.

## Run it

Python 3.10+ (tested on 3.12).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # optional: add NEBIUS_API_KEY and AGENT_SEED

# Try it in the terminal (no Agentverse needed)
python -m spoilcheck.cli "Power went off at 2pm in Lagos. I have a pot of stew, rice from this morning and raw chicken in the freezer. No generator."
python -m spoilcheck.cli -i      # interactive, keeps the session for follow-ups
python -m spoilcheck.cli --at 2026-12-14T17:30 --card "..."   # fixed local time, print the card JSON

# Tests (74 pass)
python -m pytest -q

# Run the uAgent with a mailbox (connects to Agentverse / ASI:One)
python -m spoilcheck.agent
```

On first start the agent prints its address and an Agent Inspector link. Open the link, choose **Connect → Mailbox**, and the agent becomes reachable from Agentverse and ASI:One.

### Deploy as an Agentverse Hosted Agent (what the live agent uses)

The hosted runtime takes a flat set of Python files, so `scripts/build_hosted.py` copies the package into `hosted/` (modules prefixed `sc_`, relative imports rewritten).

```bash
python scripts/build_hosted.py                 # regenerate hosted/ from spoilcheck/
export AGENTVERSE_API_KEY=...                  # Agentverse → Profile → API Keys (Hosting: write)
python scripts/deploy_agentverse.py            # first time: creates the agent, uploads code, starts it
python scripts/deploy_agentverse.py agent1...  # later: stop, upload new code, start, print latest logs
```

The live agent runs without `NEBIUS_API_KEY`, so it uses the regex parser and templates. Add the key as an Agentverse agent secret to turn on the Nebius LLM path.

### Environment variables

| Variable | Default | What it does |
|---|---|---|
| `NEBIUS_API_KEY` | (empty) | Turns on the LLM parser/phraser. Without it the agent uses the regex parser and templates. |
| `NEBIUS_BASE_URL` | `https://api.tokenfactory.nebius.com/v1/` | Nebius Token Factory OpenAI-compatible endpoint. |
| `NEBIUS_MODEL` | `meta-llama/Llama-3.3-70B-Instruct` | Any open instruct model from the Nebius catalog. |
| `AGENT_NAME` | `spoilcheck` | uAgent name. |
| `AGENT_SEED` | (empty) | Seed phrase for a stable agent address. Keep it secret. |
| `AGENT_PORT` | `8000` | Local port for the agent server. |
| `SPOILCHECK_DEFAULT_TZ` | `Africa/Lagos` | Timezone when the city is unknown or the weather lookup fails. |
| `SPOILCHECK_CARDS` | `true` | Send ASI:One Interactive Cards with the text. |
| `SPOILCHECK_LLM_PHRASING` | `true` | Let the LLM rephrase replies (guarded). |

Keys are read from the environment only. `.env` is git-ignored.

## Project layout

```
spoilcheck/
  agent.py       uAgent + Agent Chat Protocol handler (mailbox, manifest, session per sender)
  service.py     conversation logic: parse → weather → rules → reply → card → session
  rules.py       deterministic rules engine (no LLM, no network)
  guidance.py    every limit with its source sentence and URL
  catalogue.py   food catalogue and closest-match for unknown dishes
  parser.py      regex fallback parser
  llm.py         Nebius client: JSON parse + guarded phrasing
  weather.py     Open-Meteo geocoding + forecast, hot fallback
  cards.py       ASI:One Interactive Cards (form + plan)
  formatter.py   template reply
  timeparse.py   "2pm", "this morning", "3 hours ago" → local datetimes
  cli.py         local end-to-end runner
tests/           pytest: rules, parser, weather (mocked HTTP), chat handler, uAgent handler
site/index.html  one-page site
docs/            sample CLI outputs for the demo scenarios
```

## Tools, licences and AI used

- **Built with Hark AI assistance** (code, docs and site drafted with Hark; reviewed by the author).
- [uAgents](https://github.com/fetchai/uAgents) `uagents` 0.26.1 and `uagents-core` 0.4.12 — Apache-2.0.
- [Open-Meteo](https://open-meteo.com/) geocoding and forecast APIs — free non-commercial API; data under CC BY 4.0. Weather data by Open-Meteo.com.
- [Nebius Token Factory](https://tokenfactory.nebius.com/) — hosted open models via an OpenAI-compatible API. Default model Meta Llama 3.3 70B Instruct (Llama 3.3 Community License).
- `openai` Python SDK 3.68.0 — Apache-2.0 (used only as the client for Nebius).
- `httpx` — BSD-3-Clause · `pydantic` — MIT · `python-dotenv` — BSD-3-Clause · `pytest` — MIT.
- Guidance text from WHO, USDA FSIS, UK FSA (Open Government Licence v3.0), CDC and CFS Hong Kong, cited above.

## Licence

MIT © 2026 Avie. See [LICENSE](LICENSE).
