# Submission pack (fill in before submitting)

> A person submits. Nothing here has been submitted.

| Field | Value |
|---|---|
| Project name | Spoilcheck |
| Tagline | Power's out. What can you still eat? |
| Demo video URL (3–5 min) | `TODO_DEMO_VIDEO_URL` |
| Public repo URL | https://github.com/Afar88/spoilcheck |
| Agentverse profile URL | https://agentverse.ai/agents/details/agent1qwd3803det92fqznn7k4d76l2qxtld4empy6gded0vm45tma9fsm7af6zxh/profile |
| Agent address | `agent1qwd3803det92fqznn7k4d76l2qxtld4empy6gded0vm45tma9fsm7af6zxh` |
| ASI:One shared chat URL | https://asi1.ai/shared-chat/67ec502d-bf17-4e52-91c7-cabbf6b7822a |
| Live link (site) | `TODO_SITE_URL` |
| Tracks | Fetch.ai: Build an AI Agent That Gets Hired · Nebius power-up: Run it on open models |

## Writeup

**Spoilcheck** is a Fetch.ai uAgent for cooks in hot places where the power keeps going off. In ASI:One you tell it, in your own words, what food you have, where it's been and when the power went. It looks up the live temperature for your city, then sorts every item into EAT NOW, RE-BOIL, KEEP or THROW AWAY, each with a clock-time deadline, a one-line reason and a short plan in order.

**Why it matters.** Power cuts plus 30 °C+ heat turn leftovers into a daily gamble. Official rules exist, but they're spread across WHO, USDA and UK FSA pages and don't mention egusi, jollof or formula during an outage. Spoilcheck brings them together for the food people actually cook, and it's honest about uncertainty: when a key fact is missing it asks instead of guessing, and it leans to the lower-risk answer.

**How it works.** An open model (Llama 3.3 70B Instruct on Nebius Token Factory) reads the message into JSON; a regex parser takes over when no key is set or the output fails validation. Open-Meteo gives the local timezone and hourly temperature. A deterministic, unit-tested Python rules engine decides each verdict from cited limits: 2 hours out of the fridge (1 hour above 32.2 °C), about 4 hours for a closed fridge, 48/24 hours for a full/half freezer, cooked rice chilled within an hour, and made-up infant formula discarded after 2 hours. Rice and stews left out too long are THROW AWAY, not RE-BOIL, because toxins from *B. cereus* and *Staph. aureus* survive reheating. Stricter limits apply when a baby, pregnant, elderly or sick person is eating. The model may rephrase the reply, but its text is rejected if any verdict or deadline changes or if it says "safe". ASI:One Interactive Cards ask for missing facts and show the final plan; session memory per sender makes follow-ups work.

**Built with:** uAgents + Agent Chat Protocol, Agentverse mailbox, ASI:One Interactive Cards, Nebius Token Factory, Open-Meteo, Python, pytest. Built with Hark AI assistance.

**Limits:** lower-risk guidance, not a guarantee or medical advice; city temperature, not kitchen temperature; English-language parsing.
