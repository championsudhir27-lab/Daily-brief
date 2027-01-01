"""Build the India Policy Library dataset from harvested raw files.

Input:  /scratch/work/harvest/raw_*.json
Output: /scratch/work/site/data/library.json  (full dataset)
        /scratch/work/site/data/index.json    (lighter payload for the web page)
"""
import glob
import json
import os
import re
import unicodedata
from urllib.parse import urlparse

RAW = "/scratch/work/harvest"
OUT = "/scratch/work/site/data"
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- sources
# domain suffix -> (short org name, kind, india_only)
SOURCES = {
    "orfonline.org": ("Observer Research Foundation (ORF)", "Think tank", True),
    "cprindia.org": ("Centre for Policy Research (CPR)", "Think tank", True),
    "takshashila.org.in": ("Takshashila Institution", "Think tank", True),
    "csep.org": ("Centre for Social and Economic Progress (CSEP)", "Think tank", True),
    "vidhilegalpolicy.in": ("Vidhi Centre for Legal Policy", "Think tank", True),
    "prsindia.org": ("PRS Legislative Research", "Think tank", True),
    "ncaer.org": ("NCAER", "Think tank", True),
    "icrier.org": ("ICRIER", "Think tank", True),
    "carnegieindia.org": ("Carnegie Endowment (India)", "Think tank", False),
    "carnegieendowment.org": ("Carnegie Endowment (India)", "Think tank", False),
    "brookings.edu": ("Brookings Institution", "Think tank", False),
    "accountabilityindia.in": ("Accountability Initiative", "Think tank", True),
    "cbgaindia.org": ("Centre for Budget and Governance Accountability", "Think tank", True),
    "dakshindia.org": ("DAKSH", "Think tank", True),
    "ceew.in": ("Council on Energy, Environment and Water (CEEW)", "Think tank", True),
    "cstep.in": ("CSTEP", "Think tank", True),
    "esyacentre.org": ("Esya Centre", "Think tank", True),
    "nipfp.org.in": ("National Institute of Public Finance and Policy (NIPFP)", "Research institute", True),
    "iegindia.org": ("Institute of Economic Growth", "Research institute", True),
    "cds.edu": ("Centre for Development Studies", "Research institute", True),
    "mids.ac.in": ("Madras Institute of Development Studies", "Research institute", True),
    "igidr.ac.in": ("Indira Gandhi Institute of Development Research (IGIDR)", "Research institute", True),
    "xkdr.org": ("XKDR Forum", "Research institute", True),
    "iipa.org.in": ("Indian Institute of Public Administration", "Research institute", True),
    "csds.in": ("Centre for the Study of Developing Societies (CSDS)", "Research institute", True),
    "irade.org": ("Integrated Research and Action for Development (IRADe)", "Research institute", True),
    "povertyactionlab.org": ("J-PAL South Asia", "Research institute", False),
    "epw.in": ("Economic and Political Weekly", "Journal", True),
    "ideas.repec.org": ("RePEc / IDEAS", "Repository", False),
    "shodhganga.inflibnet.ac.in": ("Shodhganga (INFLIBNET)", "Thesis repository", True),
    "arxiv.org": ("arXiv", "Preprint repository", False),
    "papers.ssrn.com": ("SSRN", "Preprint repository", False),
    "niti.gov.in": ("NITI Aayog", "Government", True),
    "pib.gov.in": ("Press Information Bureau", "Government", True),
    "rbi.org.in": ("Reserve Bank of India", "Government", True),
    "indiabudget.gov.in": ("Union Budget (Ministry of Finance)", "Government", True),
    "mospi.gov.in": ("Ministry of Statistics (MoSPI)", "Government", True),
    "meity.gov.in": ("Ministry of Electronics and IT (MeitY)", "Government", True),
    "mohfw.gov.in": ("Ministry of Health and Family Welfare", "Government", True),
    "education.gov.in": ("Ministry of Education", "Government", True),
    "labour.gov.in": ("Ministry of Labour and Employment", "Government", True),
    "commerce.gov.in": ("Ministry of Commerce and Industry", "Government", True),
    "mnre.gov.in": ("Ministry of New and Renewable Energy", "Government", True),
    "theindiaforum.in": ("The India Forum", "Magazine", True),
    "idronline.org": ("India Development Review", "Magazine", True),
}

# URL path patterns that identify a document (regex, matched on path+query)
INCLUDE = {
    "orfonline.org": [r"/(english/|hindi/)?(research|expert-speak)/", r"/public/uploads/.*\.pdf"],
    "cprindia.org": [r"/briefsreports/", r"/workingpapers?/", r"/wp-content/uploads/", r"/system/tdf/"],
    "takshashila.org.in": [r"/content/publications/", r"/research/", r"/content/blogs/", r"/commentary/", r"\.pdf$"],
    "csep.org": [r"/wp-content/uploads/", r"/working-paper/", r"/publication", r"/research", r"/opinion"],
    "vidhilegalpolicy.in": [r"/wp-content/uploads/", r"/blog/", r"/research/", r"/publication", r"/report"],
    "prsindia.org": [r"/policy/", r"/theprsblog/", r"/files/(policy|budget)/", r"/budgets/"],
    "ncaer.org": [r"/publication", r"/wp-content/uploads/"],
    "icrier.org": [r"/pdf/", r"/wp-content/uploads/", r"/publications?/", r"/research"],
    "carnegieindia.org": [r"/research/", r"/publications?/"],
    "carnegieendowment.org": [r"/research/", r"/publications?/"],
    "brookings.edu": [r"/articles/", r"/papers/", r"/research/", r"/wp-content/uploads/"],
    "accountabilityindia.in": [r"/blog/", r"/sites/default/files/", r"/publication"],
    "cbgaindia.org": [r"/wp-content/uploads/", r"/publication", r"/policy-brief", r"/blog/"],
    "dakshindia.org": [r"/wp-content/uploads/", r"/model-high-court-rules/", r"/Technology-and-Analytics", r"^/[a-z0-9-]{18,}$"],
    "ceew.in": [r"/publications/", r"/sites/default/files/", r"/gfc/quick-reads"],
    "cstep.in": [r"/publications?-details\.php", r"/publication/", r"/wp-content/uploads/", r"/publications\.php"],
    "esyacentre.org": [r"/documents/\d{4}/", r"/perspectives/\d{4}/", r"/wp-content/uploads/"],
    "nipfp.org.in": [r"/publication-index-page/", r"/media/documents", r"/media/medialibrary"],
    "iegindia.org": [r"/upload/(publication|profile_publication)", r"/wp-content/uploads/"],
    "cds.edu": [r"/publications?/", r"/wp-content/uploads/"],
    "mids.ac.in": [r"/assets/doc/"],
    "igidr.ac.in": [r"/pdf/publication/", r"/journal-article", r"/pdf/"],
    "xkdr.org": [r"/paper/", r"/wp-content/uploads/", r"/pdf", r"/blog", r"/viewpoint"],
    "iipa.org.in": [r"/cms/public/uploads/", r"/upload/", r"/publication"],
    "csds.in": [r"/uploads/custom_files_new/", r"/sites/default/files/"],
    "irade.org": [r"/wp-content/uploads/", r"/eerc/pdf/"],
    "povertyactionlab.org": [r"/sites/default/files/", r"/publication/", r"/evaluation/", r"/research/", r"/print/pdf"],
    "epw.in": [r"/journal/", r"/engage/article/"],
    "ideas.repec.org": [r"^/[apwh]/"],
    "shodhganga.inflibnet.ac.in": [r"/handle/10603/"],
    "arxiv.org": [r"/abs/", r"/pdf/", r"/html/"],
    "papers.ssrn.com": [r"/sol3/papers\.cfm"],
    "niti.gov.in": [r"/sites/default/files/", r"/documents", r"/reports?", r"/publication"],
    "pib.gov.in": [r"/PressReleasePage\.aspx", r"/PressReleseDetailm\.aspx"],
    "rbi.gov.in": [r"/scripts/Publication", r"/Publications", r"/en/web/.*publication"],
    "indiabudget.gov.in": [r"/documents/", r"/budget", r"\.pdf$"],
    "mospi.gov.in": [r"/sites/default/files/", r"/publication", r"/report"],
    "meity.gov.in": [r"/sites/default/files/", r"/writereaddata/", r"/publication", r"/report"],
    "mohfw.gov.in": [r"/sites/default/files/", r"/publication", r"/report"],
    "education.gov.in": [r"/sites/default/files/", r"/upload", r"/publication", r"/report"],
    "labour.gov.in": [r"/sites/default/files/", r"/upload", r"/publication", r"/report"],
    "commerce.gov.in": [r"/sites/default/files/", r"/uploads?/", r"/publication", r"/report", r"/documents"],
    "mnre.gov.in": [r"/sites/default/files/", r"/upload", r"/publication", r"/report"],
    "theindiaforum.in": [r"^/(public-policy|economy|politics|society|environment|health|education|science-technology|law|international-relations|agriculture|culture)/[^/]+$"],
    "idronline.org": [r"^/(article/)?[a-z0-9-]{15,}$"],
}

EXCLUDE_PATH = re.compile(
    r"/(tag|tags|category|categories|author|authors|people|person|team|event|events|search|about|contact|"
    r"careers?|login|subscribe|newsletter|donate|privacy|terms|feed|wp-json|wp-admin|sitemap|podcast|podcasts|"
    r"videos?|gallery|photo|photos|quiz|jobs?|tender|tenders|notice|notices|archive|archives)(/|$|\?|\.)",
    re.I,
)
EXCLUDE_QUERY = re.compile(r"[?&](page|p|s|month|year|sort|order|filter|q)=", re.I)
EXCLUDE_TITLE = re.compile(
    r"^(home|homepage|about us|contact us|page not found|404|error|subscribe|newsletter|search|"
    r"press release page|press release:? ?press information bureau|archive|events?)\b", re.I)

INDIA = re.compile(r"\b(india|indian|bharat|delhi|mumbai|kerala|tamil nadu|bengal|karnataka|gujarat|rajasthan|odisha|punjab|bihar|uttar pradesh|andhra|telangana)\b", re.I)

TOPICS = [
    ("Economy & Public Finance", r"fiscal|budget|tax|gst|monetary|inflation|public finance|expenditure|debt|subsid|banking|credit|finance|capital|investment climate|rupee|insurance"),
    ("Governance & Institutions", r"governance|federalism|bureaucra|civil service|decentralis|decentraliz|panchayat|municipal|election|parliament|legislature|institution|accountability|transparency|right to information|\brti\b|state capacity|policy design"),
    ("Health", r"health|hospital|nutrition|immunis|immuniz|ayushman|medicine|disease|maternal|vaccin|pharma|mental health|tb\b|malaria"),
    ("Education & Skills", r"education|school|learning|teacher|universit|higher education|skill|nep\b|student|literacy"),
    ("Energy & Climate", r"energy|solar|renewable|electricity|climate|carbon|coal|power sector|grid|battery|hydrogen|net zero|emission"),
    ("Environment & Water", r"environment|water|pollution|forest|biodiversity|sanitation|air quality|waste|river|groundwater|ecosystem"),
    ("Agriculture & Food", r"agricultur|farmer|crop|food|irrigation|fertilis|fertiliz|\bmsp\b|kisan|harvest|rural economy|livestock"),
    ("Law & Justice", r"\blaw\b|legal|court|judiciar|justice|constitution|rights|tribunal|crime|police|prison|litigation|arbitration|legislation"),
    ("Technology & Data", r"digital|technolog|data protection|\bai\b|artificial intelligence|internet|telecom|privacy|cyber|platform|semiconductor|innovation|startup|space|drone|upi|fintech"),
    ("Foreign Policy & Security", r"foreign|diplomac|security|defence|defense|china|pakistan|geopolit|neighbour|strategic|military|nuclear|multilateral|g20|brics|quad|south asia|indo-pacific"),
    ("Trade & Industry", r"trade|export|import|tariff|industry|manufactur|wto|fdi|msme|industrial policy|supply chain|global value"),
    ("Labour & Employment", r"labour|labor|employment|worker|wage|jobs?\b|unemployment|informal|migration|gig|skilling|workforce"),
    ("Social Policy & Welfare", r"welfare|social protection|poverty|inequal|pension|scheme|mgnrega|inclusion|disabilit|child|women|gender|caste|tribe|reservation|housing scheme|ration|public distribution"),
    ("Urban & Infrastructure", r"urban|cit(y|ies)|infrastructure|housing|transport|mobility|metro|slum|smart city|roads?|railway|aviation|logistics|construction"),
]
TOPIC_RES = [(name, re.compile(rx, re.I)) for name, rx in TOPICS]

GENERIC_INCLUDE = re.compile(
    r"(research|publication|publications|working[-_ ]?paper|papers?|report|reports|policy[-_ ]?brief|brief|"
    r"article|analysis|commentary|blog|journal|publication-details|documents?|uploads?|files?|study|review)",
    re.I)


def host_of(url):
    try:
        return urlparse(url).hostname or ""
    except Exception:
        return ""


def match_source(host):
    host = host.lower()
    for suffix in sorted(SOURCES, key=len, reverse=True):
        if host == suffix or host.endswith("." + suffix):
            return suffix
    return None


def clean_title(t):
    t = re.sub(r"^Shodhganga@INFLIBNET:\s*", "", t)
    t = re.sub(r"^Press Release:\s*", "", t)
    t = re.split(r"\s+\|\s+", t)[0]
    t = re.sub(r"\s+[-–—]\s+(CPR|ORF|CEEW|CSTEP|NCAER|ICRIER|Daksh|Esya Centre|Vidhi|Takshashila.*)$", "", t, flags=re.I)
    t = re.sub(r"^Shodhganga@INFLIBNET\s*", "", t)
    t = re.sub(r"\s+", " ", t).strip(" -–|—")
    return t


def clean_snippet(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("##", " ").replace("...", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:600]


def norm_key(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()[:80]


def topics_for(text):
    hits = []
    for name, rx in TOPIC_RES:
        n = len(rx.findall(text))
        if n:
            hits.append((n, name))
    hits.sort(reverse=True)
    return [h[1] for h in hits[:3]]


def parse_date(d):
    if not d:
        return ""
    m = re.match(r"(\d{4})", str(d))
    return m.group(1) if m else ""


def load_raw():
    items = []
    for path in sorted(glob.glob(os.path.join(RAW, "raw_*.json"))):
        tag = os.path.basename(path)[4:-5]
        data = json.load(open(path))
        for it in data:
            it["_batch"] = tag
        items.extend(data)
    return items


def build():
    raw = load_raw()
    out = {}
    stats = {"raw": len(raw), "dropped_url": 0, "dropped_title": 0, "dropped_india": 0, "dropped_dup": 0}

    for it in raw:
        url = (it.get("url") or "").strip()
        if not url:
            continue
        host = host_of(url)
        src = match_source(host)
        if not src:
            stats["dropped_url"] += 1
            continue
        org, kind, india_only = SOURCES[src]
        if src == "shodhganga.inflibnet.ac.in":
            pass
        path = urlparse(url).path or "/"
        q = urlparse(url).query
        pq = path + ("?" + q if q else "")

        if EXCLUDE_PATH.search(path) or EXCLUDE_QUERY.search("?" + q):
            stats["dropped_url"] += 1
            continue
        if src == "esyacentre.org" and "/documents/tag/" in path:
            stats["dropped_url"] += 1
            continue

        pats = INCLUDE.get(src)
        if pats:
            if not any(re.search(p, path if p.startswith("^") else pq, re.I) for p in pats):
                stats["dropped_url"] += 1
                continue
        else:
            if not GENERIC_INCLUDE.search(path):
                stats["dropped_url"] += 1
                continue

        title = clean_title(it.get("title") or "")
        if len(title) < 18 or EXCLUDE_TITLE.match(title):
            stats["dropped_title"] += 1
            continue
        if re.search(r"^press information bureau|^pib\b|^press release$|^home\b|^index\b", title, re.I):
            stats["dropped_title"] += 1
            continue
        if title.lower() in ("press information bureau", "press release", "home", "publications", "reports"):
            stats["dropped_title"] += 1
            continue
        if re.search(r"curriculum vitae|\bresume\b|/CV[-_]", title + " " + url, re.I):
            stats["dropped_title"] += 1
            continue
        if re.match(r"^(page|archive|all |latest |list of)", title, re.I) or title.lower().endswith("archives"):
            stats["dropped_title"] += 1
            continue

        snippet = clean_snippet(it.get("snippet") or "")
        blob = f"{title} {snippet}"

        if not india_only and not INDIA.search(blob):
            stats["dropped_india"] += 1
            continue
        if src in ("papers.ssrn.com", "arxiv.org") and not INDIA.search(title):
            stats["dropped_india"] += 1
            continue

        year = parse_date(it.get("date") or "")
        if not year:
            m = re.search(r"/(20[0-2]\d)[/-]", path)
            if m:
                year = m.group(1)
        # crossref / doaj carry their own metadata
        extra = {k: it[k] for k in ("authors", "venue", "doi", "oa", "citations", "fulltext", "keywords") if it.get(k)}

        rec = {
            "title": title,
            "url": url,
            "org": org,
            "kind": kind,
            "domain": src,
            "date": year,
            "snippet": snippet,
            "topics": topics_for(blob),
        }
        rec.update(extra)

        # dedupe: by url, then by normalised title
        ukey = url.split("#")[0].rstrip("/").lower()
        tkey = norm_key(title)
        prev = out.get(ukey)
        if prev is None and tkey:
            prev = next((r for r in out.values() if r["_tkey"] == tkey), None)
        if prev is not None:
            stats["dropped_dup"] += 1
            # keep the richer record
            if len(rec.get("snippet", "")) > len(prev.get("snippet", "")):
                prev["snippet"] = rec["snippet"]
                prev["topics"] = rec["topics"] or prev["topics"]
                if not prev.get("date") and rec.get("date"):
                    prev["date"] = rec["date"]
            continue
        rec["_tkey"] = tkey
        out[ukey] = rec

    recs = list(out.values())
    for r in recs:
        r.pop("_tkey", None)
    recs.sort(key=lambda r: (r.get("date") or "0000"), reverse=True)
    stats["kept"] = len(recs)
    print(json.dumps(stats, indent=1))

    json.dump(recs, open(f"{OUT}/library.json", "w"), ensure_ascii=False, indent=0)

    # compact payload for the web page: [title, url, org, kind, year, snippet, topics]
    slim = [[r["title"], r["url"], r["org"], r["kind"], r.get("date") or "",
             (r.get("snippet") or "")[:220], r.get("topics") or []] for r in recs]
    json.dump(slim, open(f"{OUT}/index.json", "w"), ensure_ascii=False, separators=(",", ":"))
    print("wrote", len(recs), "records;", os.path.getsize(f"{OUT}/index.json") // 1024, "KB index")

    # quick breakdown
    from collections import Counter
    print(Counter(r["kind"] for r in recs).most_common())
    print(Counter(r["org"] for r in recs).most_common(15))
    print(Counter(t for r in recs for t in r["topics"]).most_common(20))


if __name__ == "__main__":
    build()
