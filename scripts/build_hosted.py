"""Flatten the spoilcheck package into hosted/ for an Agentverse Hosted Agent.

Agentverse hosted agents are multi-file but not packages, and the runtime
provides a global `agent`. Modules get an sc_ prefix to avoid name clashes.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "spoilcheck", ROOT / "hosted"
MODULES = ["cards", "catalogue", "config", "formatter", "guidance", "llm", "models",
           "parser", "rules", "service", "timeparse", "weather"]

def rewrite(text: str) -> str:
    # Agentverse hosted runtime does not register modules in sys.modules, which
    # breaks @dataclass with postponed (string) annotations. Drop the future import.
    text = text.replace('from __future__ import annotations\n', '')
    def repl(m):
        return f"from sc_{m.group(1)} import"
    text = re.sub(r"from \.(\w+) import", repl, text)
    text = re.sub(r"from spoilcheck\.(\w+) import", repl, text)
    def repl2(m):
        parts = [x.strip() for x in m.group(1).split(",")]
        out = []
        for part in parts:
            bits = part.split(" as ")
            name = bits[0].strip(); alias = bits[1].strip() if len(bits) > 1 else name
            out.append(f"import sc_{name} as {alias}")
        return "\n".join(out)
    text = re.sub(r"^from \. import (.+)$", repl2, text, flags=re.M)
    return text

OUT.mkdir(exist_ok=True)
for f in OUT.glob("*.py"):
    f.unlink()
for m in MODULES:
    (OUT / f"sc_{m}.py").write_text(rewrite((SRC / f"{m}.py").read_text()))

agent_src = rewrite((SRC / "agent.py").read_text())
# Hosted runtime supplies `agent`; drop our Agent(...) construction and run().
agent_src = re.sub(r"\nagent = Agent\(.*?\n\)\n", "\n# `agent` is provided by the Agentverse hosted runtime.\n", agent_src, flags=re.S)
agent_src = agent_src.replace("from uagents import Agent, Context, Protocol", "from uagents import Context, Protocol")
agent_src = re.sub(r"\n_README = .*?\n", "\n", agent_src)
agent_src = agent_src.replace("from pathlib import Path\n", "")
agent_src = re.sub(r'\nif __name__ == "__main__":\n    agent.run\(\)\n?', "\n", agent_src)
(OUT / "agent.py").write_text(agent_src)
print("built", sorted(p.name for p in OUT.glob("*.py")))
