"""Shared helpers for the India Policy Library harvester.

Runs inside run_program (web_search / web_get_contents through sarvam_tools.call_raw).
Each batch writes one raw JSON file into /scratch/work/harvest/.
"""
import asyncio
import json
import os
import re
import time

import sarvam_tools as s

OUT = "/scratch/work/harvest"
os.makedirs(OUT, exist_ok=True)

TOPICS = [
    "India public policy research",
    "India economy fiscal policy",
    "India energy climate policy",
    "India health policy",
    "India education policy",
    "India agriculture farmer policy",
    "India governance institutions reform",
    "India foreign policy security",
    "India technology digital data policy",
    "India law justice reform",
    "India welfare social policy",
    "India labour employment",
    "India trade industry policy",
    "India urban infrastructure policy",
    "India environment water policy",
]


def _text_of(envelope):
    """Pull the JSON text payload out of a tool envelope."""
    if isinstance(envelope, dict):
        for c in envelope.get("content", []):
            if c.get("type") == "text":
                return c.get("text", "")
    return ""


async def search(q, domains, n=60, sem=None, retries=2):
    sem = sem or asyncio.Semaphore(3)
    last = None
    for attempt in range(retries + 1):
        try:
            async with sem:
                env = await s.call_raw(
                    "web_search", query=q, num_results=n,
                    include_domains=",".join(domains) if domains else "",
                )
            payload = json.loads(_text_of(env))
            return payload.get("results", [])
        except Exception as e:  # noqa
            last = e
            await asyncio.sleep(1.5 * (attempt + 1))
    print(f"  ! failed {q!r} {domains}: {last}")
    return []


async def run_batch(name, domains, topics=None, n=60, extra_queries=None):
    """Harvest one or more domains over the topic list and save raw results."""
    topics = topics or TOPICS
    sem = asyncio.Semaphore(3)
    tasks = []
    for t in topics:
        tasks.append(search(t, domains, n=n, sem=sem))
    for q in (extra_queries or []):
        tasks.append(search(q, domains, n=n, sem=sem))
    t0 = time.time()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    items = []
    seen = set()
    for res in results:
        if isinstance(res, Exception):
            continue
        for r in res:
            u = (r.get("url") or "").split("#")[0].rstrip("/")
            if not u or u in seen:
                continue
            seen.add(u)
            hl = r.get("highlights") or []
            items.append({
                "url": u,
                "title": (r.get("title") or "").strip(),
                "date": r.get("published_date"),
                "snippet": (hl[0] if hl else (r.get("text") or ""))[:1200],
                "image": r.get("image"),
                "domains": domains,
            })
    path = os.path.join(OUT, f"raw_{name}.json")
    with open(path, "w") as f:
        json.dump(items, f, ensure_ascii=False)
    print(f"[{name}] domains={domains} queries={len(tasks)} unique={len(items)} in {time.time()-t0:.0f}s -> {path}")
    return items
