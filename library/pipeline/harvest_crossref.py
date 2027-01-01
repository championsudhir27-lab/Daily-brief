"""Crossref harvester for the India Policy Library (run inside run_program)."""
import asyncio
import json
import re
import sys
import time

sys.path.insert(0, "/scratch/work")
import sarvam_tools as s

OUT = "/scratch/work/harvest"

QUERIES = [
    "India public policy",
    "India public health policy",
    "India education policy",
    "India energy climate policy",
    "India agriculture farmer policy",
    "India fiscal policy public finance",
    "India governance institutions",
    "India foreign policy",
    "India digital technology data policy",
    "India labour employment policy",
    "India welfare social protection",
    "India trade policy",
    "India urban policy infrastructure",
    "India environmental policy",
    "India law justice reform",
    "India regulation governance",
    "India poverty inequality welfare",
    "India water sanitation policy",
    "India electricity subsidy policy",
    "India pension social security",
    "India municipal governance",
    "India judiciary legal reform",
    "India industrial policy manufacturing",
    "India climate change adaptation",
    "India food security public distribution",
]

INDIA = re.compile(r"\b(india|indian|bharat)\b", re.I)
POLICY = re.compile(
    r"policy|governance|regulat|welfare|scheme|reform|public|law|legislat|act\b|subsid|taxation|budget|institution",
    re.I,
)


def _text_of(env):
    if isinstance(env, dict):
        for c in env.get("content", []):
            if c.get("type") == "text":
                return c.get("text", "")
    return ""


def clean_abstract(a):
    if not a:
        return ""
    a = re.sub(r"<[^>]+>", " ", a)
    a = re.sub(r"\s+", " ", a).strip()
    return a[:900]


async def fetch(q, sem, rows=12):
    url = (
        "https://api.crossref.org/works?query.bibliographic=" + q.replace(" ", "+")
        + "&filter=has-abstract:true,from-pub-date:2015-01-01,type:journal-article"
        + f"&rows={rows}&select=DOI,title,author,issued,container-title,URL,license,is-referenced-by-count"
    )
    async with sem:
        for attempt in range(2):
            try:
                env = await s.call_raw("web_get_contents", urls=url)
                payload = json.loads(_text_of(env))
                res = payload.get("results") or []
                if not res:
                    print("  no result:", q, str(payload.get("failed"))[:200])
                    return []
                body = res[0].get("text", "")
                try:
                    return json.loads(body)["message"]["items"]
                except Exception:
                    # response cut at 100k chars: decode complete items one by one
                    marker = '"items":['
                    i = body.find(marker)
                    if i < 0:
                        return []
                    pos = i + len(marker)
                    dec = json.JSONDecoder()
                    items = []
                    while pos < len(body):
                        try:
                            obj, end = dec.raw_decode(body, pos)
                        except Exception:
                            break
                        items.append(obj)
                        pos = end
                        while pos < len(body) and body[pos] in " ,\n\t":
                            pos += 1
                        if pos >= len(body) or body[pos] == "]":
                            break
                    return items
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
            doi = (it.get("DOI") or "").lower()
            if not doi or doi in seen:
                continue
            title = (it.get("title") or [""])[0]
            abstract = ""
            if not title:
                continue
            blob = f"{title} {abstract}"
            if not (INDIA.search(blob) and POLICY.search(blob)):
                continue
            seen.add(doi)
            issued = (it.get("issued") or {}).get("date-parts", [[None]])[0]
            authors = []
            for a in (it.get("author") or [])[:4]:
                nm = f"{a.get('given','')} {a.get('family','')}".strip()
                if nm:
                    authors.append(nm)
            lic = it.get("license") or []
            oa = any("creativecommons" in (l.get("URL") or "").lower() for l in lic)
            out.append({
                "url": "https://doi.org/" + it["DOI"],
                "doi": it["DOI"],
                "title": title.strip(),
                "date": "-".join(str(x) for x in issued if x),
                "snippet": abstract,
                "authors": authors,
                "venue": (it.get("container-title") or [""])[0],
                "citations": it.get("is-referenced-by-count", 0),
                "oa": oa,
            })
    path = f"{OUT}/raw_crossref.json"
    json.dump(out, open(path, "w"), ensure_ascii=False)
    print(f"crossref kept {len(out)} of {sum(len(x) for x in res)} in {time.time()-t0:.0f}s -> {path}")
    for o in out[:5]:
        print(" ", o["title"][:70], "|", o["venue"][:40], "|", o["date"])


asyncio.run(main())
