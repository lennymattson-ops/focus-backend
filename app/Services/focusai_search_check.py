"""FOCUS AI Search Connection Check (Stage 1, test W0).

Sends one web search to the Perplexity Search API with the key already set
in this terminal (PERPLEXITY_API_KEY), then prints how many results came
back and their titles. It never prints the key.

Run from C:\\Focus Application\\Backend:
    py focusai_search_check.py
"""

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

QUERY = "Frederick Maryland small business development center"

key = os.environ.get("PERPLEXITY_API_KEY", "").strip()
if not key:
    print("PERPLEXITY_API_KEY isn't set in this terminal. Set it the usual way, then run this again.")
    sys.exit(1)

body = {"query": QUERY, "max_results": 3, "country": "US", "max_tokens_per_page": 256}
request = Request(
    "https://api.perplexity.ai/search",
    data=json.dumps(body).encode("utf-8"),
    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    method="POST",
)
try:
    with urlopen(request, timeout=30) as response:
        payload = json.load(response)
except HTTPError as exc:
    print(f"Search API: HTTP {exc.code}")
    if exc.code in (401, 403):
        print("The key can't use the Search API. Stop here and send me this message.")
    sys.exit(1)
except URLError as exc:
    print(f"Search API: no connection ({exc.reason})")
    sys.exit(1)

results = payload.get("results") or []
print(f"Search API: OK, {len(results)} results")
for item in results:
    print(f"- {item.get('title')}  ({item.get('url')})")
