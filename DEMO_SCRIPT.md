# Spoilcheck demo script (about 4 minutes)

Screen recording of ASI:One chatting with the Spoilcheck agent. No real food needed. Keep the browser zoomed so the verdicts are readable on a phone.

**Before recording:** agent running with mailbox connected, chat opened at `TODO_AGENT_URL`, a fresh session (send `reset` first, then clear the chat).

---

## 0:00 – 0:20 · The problem (20 s)

*On screen: the Spoilcheck site hero, then ASI:One.*

> "In hot countries the power goes off all the time. Then every cook has the same question: the light went at 2, there's stew on the stove, rice from this morning, chicken in the freezer. What can I still eat? Throw away too much and you waste money. Keep the wrong thing and someone gets sick. Spoilcheck answers in one message, using official food-safety rules and the real temperature outside."

## 0:20 – 1:30 · Scenario 1: Lagos power cut (70 s)

Type:
```
Power went off at 2pm in Lagos. I have a pot of stew, rice from this morning and raw chicken in the freezer. No generator.
```
Point out:
- It found the three foods, the outage time, Lagos, and looked up the live Lagos temperature (Open-Meteo).
- Chicken: **KEEP until tomorrow 14:00**, because a half-full freezer holds about 24 hours with the door shut.
- Stew and rice: **CHECK FIRST**. It doesn't guess. It explains what each answer would mean and shows a quick-answer card.

Answer (type it, or use the card):
```
The stew was on the stove since 10am and the rice was in the fridge
```
Point out:
- Stew: **THROW AWAY**. Out 7+ hours, past the 2-hour limit, and re-boiling won't remove toxins.
- Rice: **KEEP until 18:00**, the end of the fridge's 4-hour window.
- The plan in order, and the "Power is back" button.

## 1:30 – 2:30 · Scenario 2: baby on formula (60 s)

Send `reset`, then:
```
Power went off at 1pm in Abuja. My baby's formula was made at 4pm, there's pap I made at 3pm on the table and yoghurt in the fridge.
```
Point out:
- It noticed a baby is eating and switched to the stricter limits.
- Formula: **EAT NOW by 18:00** — WHO says discard made-up formula after 2 hours; CDC says finish within 1 hour of starting a feed.
- Pap: **THROW AWAY**. Yoghurt: eat it now while it's inside the window.
- Plan step: during the power cut, make each feed fresh with water boiled and cooled to at least 70 °C.

## 2:30 – 3:10 · Scenario 3: a dish it doesn't know (40 s)

Send `reset`, then:
```
I have some kelewele from 3pm on the table and banku in the fridge. Power went off at noon in Accra.
```
Point out:
- Kelewele isn't in its food list. It mapped it to the closest food type, said it's unsure, and leaned to the lower-risk answer.
- Banku from the fridge: eat it now, before the deadline.

## 3:10 – 4:00 · How it works and sources (50 s)

*On screen: README diagram, then `spoilcheck/guidance.py`, then the test run.*

> "The AI never decides whether food is kept or thrown away. An open model on Nebius only reads the message into structured data. The decision is plain Python rules, tested with 71 automated tests. Every number comes from WHO, USDA FSIS, the UK Food Standards Agency or CDC, and each one is cited in the code. If the AI's wording ever changes a verdict or a time, or uses the word 'safe', we throw its wording away and send the template. Weather is live from Open-Meteo; if it's down, Spoilcheck assumes it's above 32 degrees and says so. It's built as a Fetch.ai uAgent with the chat protocol, so anyone can use it in ASI:One. Spoilcheck: power's out, what can you still eat?"

End on the site with the "Chat on ASI:One" button.
