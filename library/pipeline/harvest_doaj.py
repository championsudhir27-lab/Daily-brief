"""DOAJ (open-access journals) harvester for the India Policy Library."""
import asyncio
import json
import re
import sys
import time

sys.path.insert(0, "/scratch/work")
import sarvam_tools as s

OUT = "/scratch/work/harvest"

QUERIES = [
    "india public policy", "india public health", "india education policy",
    "india energy climate", "india agriculture farmers", "india fiscal policy",
    "india governance", "india foreign policy", "india digital technology policy",
    "india labour employment", "india social protection welfare", "india trade",
    "india urban infrastructure", "india environment", "india law justice",
    "india regulation", "india poverty inequality", "india water sanitation",
]

INDIA = re.compile(r"\b(india|indian|bharat)\b", re.I)
POLICY = re.compile(r"policy|governance|regulat|welfare|scheme|reform|public|law|legislat|subsid|budget|institution|programme|program", re.I)


def _text_of(env):
    if isinstance(env, dict):
        for c in env.get("content", []):
            if c.get("type") == "text":
                return c.get("text", "")
    return ""


def clean(s, n=900):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", str(s))
    return re.sub(r"\s+", " ", s).strip()[:n]


async def fetch(q, sem, page_size=12):
    url = f"https://doaj.org/api/search/articles/{q.replace(' ', '%20')}?pageSize={page_size}"
    async with sem:
        for attempt in range(2):
            try:
                env = await s.call_raw("web_get_contents", urls=url)
                payload = json.loads(_text_of(env))
                res = payload.get("results") or []
                if not res:
                    print("  no result", q, str(payload.get("failed"))[:150])
                    return []
                body = res[0].get("text", "")
                try:
                    return json.loads(body).get("results", [])
                except Exception:
                    print("  truncated parse", q, len(body))
                    return []
            except Exception as e:  # noqa
                print("  err", q, e)
                await asyncio.sleep(1)
    return []


async def main():
    sem = asyncio.Semaphore(3)
    t0 = time.time()
    res = await asyncio.gather(*[fetch(q, sem) for q in QUERIES])
    out, seen = [], set()
    for items in res:
        for it in items:
            bj = it.get("bibjson") or {}
            title = clean(bj.get("title"), 300)
            abstract = clean(bj.get("abstract"), 900)
            if not title:
                continue
            if not (INDIA.search(f"{title} {abstract}") and POLICY.search(f"{title} {abstract}")):
                continue
            links = bj.get("link") or []
            fulltext = next((l.get("url") for l in links if l.get("type") in ("fulltext", "homepage") and l.get("url")), None)
            doi = None
            for ident in (bj.get("identifier") or []):
                if ident.get("type") == "doi":
                    doi = ident.get("id")
            url = ("https://doi.org/" + doi) if doi else fulltext
            if not url:
                continue
            key = (doi or url).lower()
            if key in seen:
                continue
            seen.add(key)
            out.append({
                "url": url,
                "doi": doi,
                "fulltext": fulltext,
                "title": title,
                "date": str(bj.get("year") or ""),
                "snippet": abstract,
                "authors": [a.get("name") for a in (bj.get("author") or [])[:4] if a.get("name")],
                "venue": clean((bj.get("journal") or {}).get("title"), 120),
                "keywords": (bj.get("keywords") or [])[:6],
                "oa": True,
            })
    json.dump(out, open(f"{OUT}/raw_doaj.json", "w"), ensure_ascii=False)
    print(f"doaj kept {len(out)} of {sum(len(x) for x in res)} in {time.time()-t0:.0f}s")
    for o in out[:4]:
        print(" ", o["title"][:70], "|", o["venue"][:40], "|", o["date"])


asyncio.run(main())
