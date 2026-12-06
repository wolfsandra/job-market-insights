"""Live job discovery for Germany and the Netherlands.

Connectors:
- Federal Employment Agency (Germany) public job-search API.
- Arbeitnow public job-board feed (Germany / Europe; country-filtered).
- Optional employer career boards using Greenhouse, Lever and Ashby public GET APIs.

No authenticated scraping or bypassing of website access controls.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any

import requests

HEADERS = {"User-Agent": "PersonalisedJobSearch/1.0 (public vacancy search)"}
BA_URL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobs"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"

COUNTRY_ALIASES = {
    "Germany": ("germany", "deutschland", "de"),
    "Netherlands": ("netherlands", "nederland", "holland", "nl"),
}
LANGUAGES = ("english", "german", "dutch", "french", "spanish", "italian", "polish", "portuguese", "swedish", "danish", "norwegian", "turkish", "arabic")

def _plain(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(_plain(x) for x in value)
    if isinstance(value, dict):
        return " ".join(_plain(x) for x in value.values())
    return re.sub(r"<[^>]+>", " ", str(value)).strip()

def _extract_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in ("data", "jobs", "results", "items", "vacancies", "stellenangebote", "jvs", "offers", "content"):
            value = payload.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
    return []

GERMAN_CITIES = {
    "berlin", "hamburg", "munich", "münchen", "cologne", "köln", "frankfurt", "frankfurt am main",
    "stuttgart", "düsseldorf", "dusseldorf", "leipzig", "dresden", "hannover", "hanover", "nuremberg",
    "nürnberg", "bremen", "bonn", "essen", "dortmund", "heidelberg", "freiburg", "karlsruhe",
    "mannheim", "augsburg", "mainz", "wiesbaden", "regensburg", "ulm", "potsdam", "münster",
}
DUTCH_CITIES = {
    "amsterdam", "rotterdam", "the hague", "den haag", "utrecht", "eindhoven", "groningen",
    "tilburg", "almere", "breda", "nijmegen", "haarlem", "arnhem", "enschede", "maastricht",
    "leiden", "delft", "amersfoort", "zwolle", "apeldoorn",
}

def _infer_country(location: str) -> str | None:
    loc = location.lower().strip()
    if any(re.search(r"\b" + re.escape(alias) + r"\b", loc) for alias in COUNTRY_ALIASES["Germany"]):
        return "Germany"
    if any(re.search(r"\b" + re.escape(alias) + r"\b", loc) for alias in COUNTRY_ALIASES["Netherlands"]):
        return "Netherlands"
    city = loc.split(",")[0].strip()
    if city in GERMAN_CITIES:
        return "Germany"
    if city in DUTCH_CITIES:
        return "Netherlands"
    return None

def _country_allowed(location: str, remote: bool, countries: list[str]) -> bool:
    loc = re.sub(r"\s+", " ", (location or "").lower()).strip()
    if not loc or loc in {"not specified", "remote"}:
        return False
    for country in countries:
        aliases = COUNTRY_ALIASES[country]
        if any(re.search(r"\b" + re.escape(alias) + r"\b", loc) for alias in aliases):
            return True
    # A worldwide/anywhere restriction explicitly includes both target countries.
    if remote and any(term in loc for term in ("worldwide", "anywhere", "global")):
        return True
    # Accept a Europe-only remote designation, not mixed regions like "APAC, Europe, USA".
    europe_only = {
        "europe", "remote europe", "europe remote", "remote - europe",
        "europe only", "eu", "eu-wide", "european union",
    }
    return remote and loc in europe_only

def _normalise(raw: dict[str, Any], source: str, forced_country: str | None = None) -> dict[str, Any] | None:
    title = _plain(raw.get("title") or raw.get("job_title") or raw.get("beruf") or raw.get("stellenbezeichnung") or raw.get("name"))
    company_obj = raw.get("company") or raw.get("company_name") or raw.get("employer") or raw.get("arbeitgeber") or raw.get("firmenname")
    company = _plain(company_obj.get("display_name") if isinstance(company_obj, dict) else company_obj)
    loc_obj = raw.get("location") or raw.get("arbeitsort") or raw.get("workplace") or ""
    if isinstance(loc_obj, dict):
        location = _plain(loc_obj)
    else:
        location = _plain(loc_obj)
    location = location or forced_country or "Not specified"
    description = _plain(raw.get("description") or raw.get("descriptionPlain") or raw.get("content") or raw.get("jobDescription") or raw.get("stellenbeschreibung"))
    tags = _plain(raw.get("tags") or raw.get("skills") or raw.get("department") or raw.get("team") or "")
    url = _plain(raw.get("applyUrl") or raw.get("apply_url") or raw.get("hostedUrl") or raw.get("absolute_url") or raw.get("redirect_url") or raw.get("url") or raw.get("job_url"))
    ref = _plain(raw.get("referenznummer") or raw.get("refnr") or raw.get("id"))
    if not url and source == "Federal Employment Agency" and ref:
        url = f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref}"
    if not title or not url.startswith("http"):
        return None
    posted = (raw.get("created_at") or raw.get("posted_at") or raw.get("publishedAt") or raw.get("first_published")
              or raw.get("publicationDate") or raw.get("aktuelleVeroeffentlichungsdatum") or raw.get("posted_date") or "")
    if isinstance(posted, (int, float)):
        # Lever timestamps are milliseconds; Unix timestamps are seconds.
        import datetime
        seconds = posted / 1000 if posted > 10_000_000_000 else posted
        posted = datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).isoformat()
    salary_obj = raw.get("salaryRange") or raw.get("compensation") or raw.get("salary") or {}
    salary = _plain(salary_obj)
    if isinstance(salary_obj, dict):
        low = salary_obj.get("min") or salary_obj.get("minValue")
        high = salary_obj.get("max") or salary_obj.get("maxValue")
        currency = salary_obj.get("currency") or salary_obj.get("currencyCode") or "EUR"
        salary = f"{low}–{high} {currency}" if low or high else _plain(salary_obj.get("summary") or salary_obj.get("compensationTierSummary"))
    seniority = _plain(raw.get("seniority") or raw.get("experience") or raw.get("level") or "Not specified")
    remote = raw.get("remote", raw.get("isRemote", raw.get("is_remote", False)))
    remote = remote is True or str(remote).strip().lower() in {"true", "yes", "remote", "hybrid", "1"}
    return {
        "id": f"{source}:{ref or url}",
        "job_title": title,
        "company": company or "Not specified",
        "location": location,
        "seniority": seniority or "Not specified",
        "salary": salary or "Not disclosed",
        "posted_date": _plain(posted),
        "description": description,
        "skills": tags,
        "source": source,
        "apply_url": url,
        "remote": remote,
    }

ROLE_PHRASES = (
    "project manager", "project management", "program manager", "programme manager",
    "project coordinator", "project lead", "project delivery lead", "project officer",
    "pmo analyst", "pmo", "scrum master", "delivery manager",
    "business operations manager", "business operations analyst", "business operations",
    "operations manager", "operations analyst", "revenue operations",
    "business analyst", "data analyst", "data analytics", "data analysis",
    "bi analyst", "business intelligence analyst", "reporting analyst", "analytics",
    "hr business partner", "hr generalist", "human resources", "people operations",
    "people analyst", "talent acquisition", "recruitment analyst", "recruiter",
    "it project coordinator", "it project manager", "it business analyst",
    "ai project manager", "ai operations", "technology project manager",
    "machine learning", "data science",
)
GENERIC_STOPWORDS = {
    "looking", "look", "search", "find", "want", "need", "have", "with", "for", "and", "the", "from",
    "years", "year", "experience", "experienced", "including", "professional", "strong", "skills",
    "using", "use", "tools", "technology", "technologies", "language", "languages", "fluent", "basic",
    "intermediate", "advanced", "proficient", "speak", "senior", "junior", "remote", "hybrid", "onsite",
    "location", "role", "roles", "job", "jobs", "work", "full", "time", "part", "permanent", "contract",
    "salary", "minimum", "maximum", "germany", "german", "deutschland", "netherlands", "dutch",
    "nederland", "holland", "english", "french", "spanish", "italian", "polish", "portuguese",
    "swedish", "danish", "norwegian", "turkish", "arabic", "europe", "european", "berlin",
    "amsterdam", "utrecht", "rotterdam", "munich", "hamburg", "frankfurt", "yrs", "manager",
    "business", "operations", "project", "analyst", "management", "stakeholder", "coordination",
    "reporting", "company", "industry", "open", "prefer", "preferred", "okay", "willing",
}
def _profile_terms(profile: str) -> list[str]:
    text = profile.lower()
    found = [p for p in ROLE_PHRASES if p in text]
    # Keep only concrete tools, methods and specialist terms for search/scoring.
    tokens = [
        token for token in re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{2,}", text)
        if token not in GENERIC_STOPWORDS and not token.isdigit()
    ]
    return list(dict.fromkeys(found + tokens))[:24]

def _requested_roles(profile: str) -> list[str]:
    text = re.sub(r"[^a-z0-9+#. ]", " ", profile.lower())
    return [phrase for phrase in ROLE_PHRASES if phrase in text]

def _score(job: dict[str, Any], profile: str) -> tuple[int, str]:
    title = re.sub(r"[^a-z0-9+#. ]", " ", job.get("job_title", "").lower())
    body = f"{job.get('description', '')} {job.get('skills', '')}".lower()
    requested = _requested_roles(profile)
    if not requested:
        return 0, "No clear target job title could be extracted from the prompt"
    title_hits = [phrase for phrase in requested if phrase in title]
    # A title must identify one of the requested role types. Generic words such as
    # manager, business, analyst or project are deliberately not enough.
    if not title_hits:
        return 0, "Job title does not match a requested role"

    score = 50
    reasons = ["Title match (Requested title): " + ", ".join(title_hits[:3])]
    terms = [t for t in _profile_terms(profile) if t not in requested and len(t) > 2]
    tool_hits = [term for term in terms if re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", body)]
    if tool_hits:
        score += min(25, len(tool_hits) * 5)
        reasons.append("Relevant skills/tools: " + ", ".join(tool_hits[:5]))

    # Reward evidence of the requested experience band only when the listing states it.
    years = re.search(r"(\d+)\s*\+?\s*(?:years|yrs)", profile.lower())
    if years:
        exp = int(years.group(1))
        exp_match = re.search(r"(\d+)\s*\+?\s*(?:years|yrs)", body)
        if exp_match and int(exp_match.group(1)) <= exp + 2:
            score += 8
            reasons.append("Experience requirement appears compatible")

    # Penalise clearly incompatible mandatory language requirements when the user
    # says their level is basic/intermediate rather than fluent.
    low_level = set()
    for lang in ("german", "dutch", "french"):
        if re.search(r"(?:basic|a1|a2|intermediate|b1).{0,35}" + lang + r"|" + lang + r".{0,35}(?:basic|a1|a2|intermediate|b1)", profile.lower()):
            low_level.add(lang)
    for lang in low_level:
        if re.search(r"(?:fluent|native|c1|c2|professional fluency).{0,35}" + lang + r"|" + lang + r".{0,35}(?:fluent|native|c1|c2|professional fluency)", body):
            return 0, f"Excluded: listing appears to require fluent {lang}, above the level stated in the prompt"
    return max(0, min(100, score)), "; ".join(reasons)

def _fetch_arbeitnow(session: requests.Session, countries: list[str]) -> tuple[list[dict[str, Any]], str]:
    rows = []
    for page in range(1, 5):
        response = session.get(ARBEITNOW_URL, params={"page": page}, timeout=25)
        response.raise_for_status()
        payload = response.json()
        for item in _extract_items(payload):
            row = _normalise(item, "Arbeitnow")
            if row:
                inferred = _infer_country(row["location"])
                if inferred in countries:
                    if inferred.lower() not in row["location"].lower():
                        row["location"] = f"{row['location']}, {inferred}"
                    rows.append(row)
        links = payload.get("links", {}) if isinstance(payload, dict) else {}
        if isinstance(payload, dict) and not links.get("next"):
            break
        time.sleep(0.25)
    return rows, "ok"

def _fetch_ba(session: requests.Session, profile: str) -> tuple[list[dict[str, Any]], str]:
    # The BA API is Germany-specific. Search up to four of the most relevant role phrases.
    terms = _profile_terms(profile)[:4]
    rows = []
    for term in terms:
        response = session.get(
            BA_URL,
            headers={"X-API-Key": "jobboerse-jobsuche"},
            params={"was": term, "wo": "Deutschland", "page": 1, "size": 50, "veroeffentlichtseit": 30},
            timeout=25,
        )
        response.raise_for_status()
        payload = response.json()
        for item in _extract_items(payload):
            row = _normalise(item, "Federal Employment Agency", "Germany")
            if row:
                rows.append(row)
        time.sleep(0.2)
    return rows, "ok"

def _fetch_adzuna(session: requests.Session, profile: str, countries: list[str]) -> tuple[list[dict[str, Any]], str]:
    app_id = os.getenv("ADZUNA_APP_ID", "").strip()
    app_key = os.getenv("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        return [], "Not configured (add ADZUNA_APP_ID and ADZUNA_APP_KEY)"
    country_codes = {"Germany": "de", "Netherlands": "nl"}
    terms = _profile_terms(profile)[:3]
    rows = []
    for country in countries:
        for term in terms:
            response = session.get(
                f"https://api.adzuna.com/v1/api/jobs/{country_codes[country]}/search/1",
                params={
                    "app_id": app_id,
                    "app_key": app_key,
                    "results_per_page": 50,
                    "what": term,
                    "max_days_old": 30,
                    "content-type": "application/json",
                },
                timeout=30,
            )
            response.raise_for_status()
            for item in _extract_items(response.json()):
                row = _normalise(item, "Adzuna")
                if row and _country_allowed(row["location"], row["remote"], [country]):
                    rows.append(row)
            time.sleep(0.25)
    return rows, "ok"


def _fetch_himalayas(session: requests.Session, profile: str, countries: list[str]) -> tuple[list[dict[str, Any]], str]:
    rows = []
    terms = _profile_terms(profile)[:3] or ["project manager"]
    codes = {"Germany": "DE", "Netherlands": "NL"}
    for country in countries:
        for term in terms:
            response = session.get(
                "https://himalayas.app/jobs/api/search",
                params={"q": term, "country": codes[country], "worldwide": "true", "page": 1},
                timeout=25,
            )
            response.raise_for_status()
            for item in _extract_items(response.json()):
                restrictions = item.get("locationRestrictions") or []
                restriction_text = " ".join(_plain(x) for x in restrictions).lower() if isinstance(restrictions, list) else _plain(restrictions).lower()
                if not restriction_text or not _country_allowed(restriction_text, True, [country]):
                    continue
                adapted = {
                    "title": item.get("title"),
                    "company_name": item.get("companyName") or item.get("company"),
                    "location": ", ".join(restrictions) if isinstance(restrictions, list) else restriction_text,
                    "description": item.get("description") or item.get("excerpt"),
                    "url": item.get("applicationLink") or item.get("url"),
                    "created_at": item.get("pubDate") or item.get("publishedAt"),
                    "remote": True,
                }
                row = _normalise(adapted, "Himalayas")
                if row:
                    row["location"] = row["location"] or "Remote — " + country + " eligible"
                    row["remote"] = True
                    rows.append(row)
            time.sleep(0.25)
    return rows, "ok"


def _fetch_jobicy(session: requests.Session, profile: str, countries: list[str]) -> tuple[list[dict[str, Any]], str]:
    rows = []
    terms = _profile_terms(profile)[:3] or ["project manager"]
    for term in terms:
        response = session.get(
            "https://jobicy.com/api/jobs",
            params={"count": 100, "geo": "europe", "tag": term, "order": "match"},
            timeout=25,
        )
        response.raise_for_status()
        for item in _extract_items(response.json()):
            geo = _plain(item.get("jobGeo") or item.get("geo") or item.get("location"))
            if not any(_country_allowed(geo, True, [country]) for country in countries):
                continue
            adapted = {
                "title": item.get("jobTitle") or item.get("title"),
                "company_name": item.get("companyName") or item.get("company"),
                "location": geo,
                "description": item.get("jobDescription") or item.get("jobExcerpt") or item.get("description"),
                "url": item.get("url") or item.get("jobUrl"),
                "created_at": item.get("pubDate") or item.get("publishedAt"),
                "remote": True,
            }
            row = _normalise(adapted, "Jobicy")
            if row:
                rows.append(row)
        time.sleep(0.25)
    return rows, "ok"

def _fetch_ats(session: requests.Session) -> tuple[list[dict[str, Any]], str]:
    config = os.getenv("ATS_BOARDS", "").strip()
    if not config:
        return [], "No employer ATS boards configured (set ATS_BOARDS JSON)"
    boards = json.loads(config)
    rows = []
    for board in boards[:30]:
        provider = str(board.get("provider", "")).lower()
        slug = str(board.get("slug", "")).strip()
        country = str(board.get("country", "")).strip()
        if not slug or country.lower() not in {"germany", "netherlands"}:
            continue
        if provider == "greenhouse":
            url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
            response = session.get(url, params={"content": "true"}, timeout=25)
            response.raise_for_status()
            payload = response.json()
            items = _extract_items(payload)
        elif provider == "lever":
            url = f"https://api.eu.lever.co/v0/postings/{slug}"
            response = session.get(url, params={"mode": "json"}, timeout=25)
            if response.status_code == 404:
                url = f"https://api.lever.co/v0/postings/{slug}"
                response = session.get(url, params={"mode": "json"}, timeout=25)
            response.raise_for_status()
            items = _extract_items(response.json())
        elif provider == "ashby":
            url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
            response = session.get(url, params={"includeCompensation": "true"}, timeout=25)
            response.raise_for_status()
            payload = response.json()
            items = _extract_items(payload)
        elif provider == "recruitee":
            url = f"https://{slug}.recruitee.com/api/offers"
            response = session.get(url, timeout=25)
            response.raise_for_status()
            items = _extract_items(response.json())
        elif provider == "smartrecruiters":
            url = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings"
            response = session.get(url, params={"limit": 100}, timeout=25)
            response.raise_for_status()
            items = _extract_items(response.json())
            for item in items:
                item.setdefault("url", f"https://jobs.smartrecruiters.com/{slug}/{item.get('id', '')}")
                item.setdefault("title", item.get("name"))
                item.setdefault("company_name", slug)
                item.setdefault("location", item.get("location", {}).get("city", "") if isinstance(item.get("location"), dict) else item.get("location", ""))
        else:
            continue
        for item in items:
            row = _normalise(item, f"{provider.title()} ATS", country)
            if row:
                # ATS location fields often contain a city but omit the country.
                if country.lower() not in row["location"].lower():
                    row["location"] = f"{row['location']}, {country}"
                rows.append(row)
        time.sleep(0.5)
    return rows, "ok"

def search_jobs(profile: str, countries: list[str]) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    session = requests.Session()
    session.headers.update(HEADERS)
    all_rows: list[dict[str, Any]] = []
    statuses: dict[str, dict[str, Any]] = {}

    connectors = [
        ("Arbeitnow", lambda: _fetch_arbeitnow(session, countries)),
        ("Adzuna", lambda: _fetch_adzuna(session, profile, countries)),
        ("Himalayas (remote)", lambda: _fetch_himalayas(session, profile, countries)),
        ("Jobicy (remote)", lambda: _fetch_jobicy(session, profile, countries)),
        ("Employer ATS boards", lambda: _fetch_ats(session)),
    ]
    if "Germany" in countries:
        connectors.insert(0, ("Federal Employment Agency", lambda: _fetch_ba(session, profile)))
    for name, connector in connectors:
        try:
            rows, note = connector()
            if name == "Employer ATS boards":
                rows = [r for r in rows if _country_allowed(r["location"], r["remote"], countries)
                        or any(country.lower() in r["location"].lower() for country in countries)]
            all_rows.extend(rows)
            statuses[name] = {"ok": True, "count": len(rows), "message": "" if note == "ok" else note}
        except Exception as exc:
            statuses[name] = {"ok": False, "count": 0, "message": str(exc)[:180]}

    # Deduplicate mirrored feed entries by employer, title and location, not only URL.
    unique: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in all_rows:
        key = (row["job_title"].strip().lower(), row["company"].strip().lower(), row["location"].strip().lower())
        if key not in unique:
            unique[key] = row

    ranked = []
    for row in unique.values():
        score, reasons = _score(row, profile)
        if score < 40:
            continue
        row["match_score"] = score
        row["match_reasons"] = reasons
        ranked.append(row)
    ranked.sort(key=lambda item: (item["match_score"], item.get("posted_date", "")), reverse=True)
    return ranked[:100], statuses

