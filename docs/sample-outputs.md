# Sample CLI outputs with live Open-Meteo weather

Captured 2026-12-14 with `python -m spoilcheck.cli --at 2026-12-14T17:30 ...` (local time fixed at 17:30, live weather and timezone from Open-Meteo). Scenario 2 and 3 were captured just before two wording tweaks: plan step "Eat the formula before 18:00." now reads "Use the formula for the next feed before 18:00; throw away whatever is left after the feed.", and "eat or drink it now" now reads "eat it now". Verdicts and deadlines are unchanged.

When Open-Meteo is unavailable (it rate-limited this sandbox later the same day), the agent switches to its hot-weather fallback; see [sample-outputs-weather-fallback.md](sample-outputs-weather-fallback.md).

## Scenario 1: Lagos power cut (message, then follow-up)

```
$ python -m spoilcheck.cli --at 2026-12-14T17:30 -i "Power went off at 2pm in Lagos. I have a pot of stew, rice from this morning and raw chicken in the freezer. No generator."
**Spoilcheck** · Lagos, Nigeria · 28 °C now (Open-Meteo) · checked 17:30

❓ **CHECK FIRST** — Stew: if it was out of the fridge: I need to know when it was cooked or left out; if it was in the fridge: KEEP until 18:00. Don't eat it until we know.
❓ **CHECK FIRST** — Rice: if it was out of the fridge: THROW AWAY; if it was in the fridge: KEEP until 18:00. Don't eat it until we know.
🟢 **KEEP until tomorrow 14:00** — Raw chicken: assuming half full, a freezer holds about 24 hours (48 if full) with the door shut; keep it closed.
   ↳ _assumed the freezer is half full_

**Plan, in order**
1. Keep the fridge/freezer shut. If the power isn't back by tomorrow 14:00, check in with me again.
2. Answer the question(s) below and I'll update the plan.

**I need to know**
- Was the stew in the fridge, or out (on the stove / counter)? If it was out, when was it cooked?
- Was the rice in the fridge, or out (on the stove / counter)?

_Lower-risk guidance from WHO, USDA FSIS and UK FSA rules, not a guarantee. When in doubt, throw it out. If anyone has severe vomiting, bloody diarrhoea or signs of dehydration, get medical help._

> The stew was on the stove since 10am and the rice was in the fridge

**Spoilcheck** · Lagos, Nigeria · 28 °C now (Open-Meteo) · checked 17:30

🔴 **THROW AWAY** — Stew: out for about 7 h 30 min, past the 2-hour limit for food out of the fridge; re-boiling won't remove toxins some bacteria make while food sits warm.
🟢 **KEEP until 18:00** — Rice: a closed fridge keeps food cold for about 4 hours without power; keep the door shut, and if the power isn't back by then, use it or cook it.
🟢 **KEEP until tomorrow 14:00** — Raw chicken: assuming half full, a freezer holds about 24 hours (48 if full) with the door shut; keep it closed.
   ↳ _assumed the freezer is half full_

**Plan, in order**
1. Throw away: Stew. Wash your hands and the containers after.
2. Keep the fridge/freezer shut. If the power isn't back by 18:00, check in with me again.

_Lower-risk guidance from WHO, USDA FSIS and UK FSA rules, not a guarantee. When in doubt, throw it out. If anyone has severe vomiting, bloody diarrhoea or signs of dehydration, get medical help._
```

## Scenario 2: baby on formula

```
$ python -m spoilcheck.cli --at 2026-12-14T17:30 "Power went off at 1pm in Abuja. My baby's formula was made at 4pm, there's pap I made at 3pm on the table and yoghurt in the fridge."
**Spoilcheck** · Abuja, Nigeria · 26 °C now (Open-Meteo) · checked 17:30

🔴 **THROW AWAY** — Pap: out for about 2 h 30 min, past the 1-hour limit because it's above 32 °C (34 °C); re-boiling won't remove toxins some bacteria make while food sits warm.
🟡 **EAT NOW by 18:00** — Formula: made 1 h 30 min ago: feed it before the 2-hour mark and finish within 1 hour of starting; throw away what's left.
🟡 **EAT NOW by 18:00** — Yoghurt: the fridge has been warming for about 30 min (past its 4-hour window), still inside the 1-hour limit because it's above 32 °C (33 °C): eat or drink it now.

**Plan, in order**
1. Throw away: Pap. Wash your hands and the containers after.
2. Eat the formula before 18:00.
3. Eat the yoghurt before 18:00.
4. While the power is off, make each formula feed fresh with water boiled and cooled to no less than 70 °C.

_Someone vulnerable is eating (baby), so I used the stricter limits._

_Lower-risk guidance from WHO, USDA FSIS and UK FSA rules, not a guarantee. When in doubt, throw it out. If anyone has severe vomiting, bloody diarrhoea or signs of dehydration, get medical help._
```

## Scenario 3: a dish it doesn't know

```
$ python -m spoilcheck.cli --at 2026-12-14T17:30 "I have some kelewele from 3pm on the table and banku in the fridge. Power went off at noon in Accra."
**Spoilcheck** · Accra, Ghana · 28 °C now (Open-Meteo) · checked 17:30

🔴 **THROW AWAY** — Kelewele _(closest match, unsure)_: out for about 2 h 30 min, past the 2-hour limit for food out of the fridge; re-boiling won't remove toxins some bacteria make while food sits warm.
🟡 **EAT NOW by 18:00** — Banku: the fridge has been warming for about 1 h 30 min (past its 4-hour window), still inside the 2-hour limit for food out of the fridge: eat or drink it now.

**Plan, in order**
1. Throw away: Kelewele. Wash your hands and the containers after.
2. Eat the banku before 18:00.

_For food I don't know well I used the closest food type and leaned toward the lower-risk choice._

_Lower-risk guidance from WHO, USDA FSIS and UK FSA rules, not a guarantee. When in doubt, throw it out. If anyone has severe vomiting, bloody diarrhoea or signs of dehydration, get medical help._
```
