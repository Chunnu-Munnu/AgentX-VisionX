"""OPTIONAL and untested. Load catalogue.csv into a Rezolve Labs knowledge base.

Not needed to run, test or score the agent: the revised problem statement dropped the vendor
requirement, and every reported number uses the kit's local search. Kept only for teams that
want to try the optional external-search adapter in agentx/backends.py.

    1. set REZOLVE_API_KEY             (PowerShell: $env:REZOLVE_API_KEY="...")
    2. python rezolve_setup.py         # prints the knowledge-base id
    3. set REZOLVE_KB_ID=<that id> and AGENTX_SEARCH=rezolve
    4. python run_eval.py --out ../outputs/rezolve

Without all three variables the agent stays on the kit's local search (offline, no cost).
If a Rezolve call fails mid-run, the local search answers that call (agentx/backends.py).
Not yet run by the team (needs the Labs account + credit coupon). Each search costs one credit;
a full dev run uses about 300 searches.
"""
import json
import os
import sys
import time
import urllib.request
import uuid
from pathlib import Path

API = os.environ.get("REZOLVE_API_BASE", "https://api.rezolvelabs.com/api/v1")
CATALOGUE = Path(__file__).resolve().parent.parent / "data" / "ps1-anticipatory-commerce" / "catalogue.csv"


def call(method, path, key, body=None, headers=None):
    req = urllib.request.Request(f"{API}{path}", data=body, method=method,
                                 headers={"X-API-KEY": key, **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def main():
    key = os.environ.get("REZOLVE_API_KEY")
    if not key:
        sys.exit("Set REZOLVE_API_KEY first.")
    kb = call("POST", "/developer-platform/knowledge-bases", key,
              json.dumps({"name": "AgentX PS1 catalogue"}).encode(),
              {"Content-Type": "application/json"})["data"]["id"]
    print("knowledge base:", kb)

    boundary = uuid.uuid4().hex
    data = CATALOGUE.read_bytes()
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"catalogue.csv\"\r\n"
            f"Content-Type: text/csv\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
    doc = call("POST", f"/developer-platform/knowledge-bases/{kb}/documents", key, body,
               {"Content-Type": f"multipart/form-data; boundary={boundary}"})["data"]["id"]
    print("document:", doc)

    for _ in range(30):
        info = call("GET", f"/developer-platform/knowledge-bases/{kb}/documents/{doc}", key)["data"]
        print("status:", info.get("status"))
        if info.get("status") == "ready":
            print("available filters:", info.get("availableFilters"))
            print(f"\nexport REZOLVE_KB_ID={kb}")
            return
        time.sleep(2)
    sys.exit("Document not ready after 60 s; poll again later.")


if __name__ == "__main__":
    main()
