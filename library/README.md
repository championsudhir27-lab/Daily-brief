# India Policy Library

A searchable, public library of **open-access research on Indian public policy**: working papers, policy briefs,
journal articles, government reports and PhD theses. Every record links to the original source; nothing is hosted here.

**Live site:** https://championsudhir27-lab.github.io/Daily-brief/library/

**Code:** https://github.com/championsudhir27-lab/Daily-brief/tree/Main/library

## What is in it

| | |
|---|---|
| Records | 8,519 |
| Organisations | 42 |
| Topics | 14 |
| Source types | Think tank, Research institute, Journal, Repository, Thesis repository, Preprint repository, Magazine, Government |

Sources include ORF, Centre for Policy Research, Takshashila, CSEP, Vidhi, PRS Legislative Research, NCAER, ICRIER,
CEEW, CSTEP, CSEP, CBGA, Accountability Initiative, DAKSH, Esya Centre, NIPFP, IEG, CDS, MIDS, IGIDR, XKDR, IIPA, CSDS,
IRADe, J-PAL, EPW, The India Forum, India Development Review, NITI Aayog, RBI, Union Budget, MoSPI and other ministries,
plus Crossref, DOAJ, RePEc/IDEAS, SSRN, arXiv and Shodhganga.

## Files

| Path | What it is |
|---|---|
| `index.html` | The whole web app: search, topic / source-type / organisation / year filters, sorting |
| `data/index.json` | Compact dataset the page loads: `[title, url, org, kind, year, snippet, topics]` |
| `data/library.json` | Full dataset with authors, venue, DOI and keyword fields where available |
| `pipeline/` | The scripts that harvest and rebuild the dataset |

## How the library is built

1. **Harvest** (`pipeline/harvest_lib.py`) — web search restricted to each organisation's domain, run over 15 policy
   topic queries per organisation, keeping every result URL with its title, date and snippet.
2. **Scholarly sources** (`pipeline/harvest_crossref.py`, `pipeline/harvest_doaj.py`) — Crossref and DOAJ APIs queried
   for India + policy topics; kept only when the title mentions India and a policy keyword.
3. **Build** (`pipeline/build_library.py`) — keeps only document-like URLs (drops tag, author, event and listing pages),
   cleans titles, drops duplicates by URL and by normalised title, assigns topic tags, and writes `data/`.
4. The page is plain HTML/CSS/JS — no build step, no dependencies, hosted on GitHub Pages.

## Refresh the library

```bash
# 1. re-run the harvesters (need the agent's web-search / web-fetch tools)
# 2. rebuild the dataset
python3 pipeline/build_library.py
# 3. commit and push
git add data && git commit -m "Refresh library" && git push
```

## Notes

- Only links are stored. Respect each publisher's terms before redistributing full text.
- Topic tags are assigned automatically from title and snippet keywords; they are a guide, not a classification.
- Records without a year show no date; the year filter has a "Year not stated" option.
