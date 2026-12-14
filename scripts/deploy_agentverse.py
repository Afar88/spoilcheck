"""Create/update the Spoilcheck hosted agent on Agentverse.

Auth: Authorization: Bearer $AGENTVERSE_API_KEY (or injected by the caller).
Usage: python scripts/deploy_agentverse.py [AGENT_ADDRESS]
"""
import json, os, sys, time
from pathlib import Path
import urllib.request

API = "https://agentverse.ai/v1/hosting/agents"
ROOT = Path(__file__).resolve().parent.parent
KEY = os.getenv("AGENTVERSE_API_KEY")

def call(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "spoilcheck-deploy/0.1 (+https://github.com/Afar88/spoilcheck)")
    req.add_header("Accept", "application/json")
    if KEY:
        req.add_header("Authorization", f"Bearer {KEY}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            txt = r.read().decode()
            return r.status, (json.loads(txt) if txt else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:800]

readme = (ROOT / "README.md").read_text()
address = sys.argv[1] if len(sys.argv) > 1 else None
if not address:
    st, res = call("POST", API, {"name": "Spoilcheck",
        "short_description": "Power's out. What can you still eat? Sorts your food into EAT NOW / RE-BOIL / KEEP / THROW AWAY with deadlines during power cuts in hot weather.",
        "readme": readme})
    print("create", st, res if st != 200 else {k: res.get(k) for k in ("name", "address")})
    if st != 200:
        sys.exit(1)
    address = res["address"]
else:
    call("POST", f"{API}/{address}/stop")

files = [{"language": "python", "name": p.name, "value": p.read_text()}
         for p in sorted((ROOT / "hosted").glob("*.py"))]
files.sort(key=lambda f: f["name"] != "agent.py")
st, res = call("PUT", f"{API}/{address}/code", {"code": json.dumps(files)})
print("code", st, res)
if st != 200:
    sys.exit(1)
st, res = call("POST", f"{API}/{address}/start")
print("start", st, res if st != 200 else {k: res.get(k) for k in ("address", "running", "compiled")})
time.sleep(15)
st, res = call("GET", f"{API}/{address}/logs/latest")
print("logs", st, json.dumps(res)[:3000])
print("ADDRESS", address)
