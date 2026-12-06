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
        for key in ("data", "jobs", "results", "items", "vacancies", "stellenangebote"):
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
    if any(re.search(r"\\b" + re.escape(alias) + r"\\b", loc) for alias in COUNTRY_ALIASES["Germany"]):
        return "Germany"
    if any(re.search(r"\\b" + re.escape(alias) + r"\\b", loc) for alias in COUNTRY_ALIASES["Netherlands"]):
        return "Netherlands"
    city = loc.split(",")[0].strip()
    if city in GERMAN_CITIES:
        return "Germany"
    if city in DUTCH_CITIES:
        return "Netherlands"
    return None

def _country_allowed(location: str, remote: bool, countries: list[str]) -> bool:
    loc = location.lower()
    for country in countries:
        aliases = COUNTRY_ALIASES[country]
        if any(re.search(r"\b" + re.escape(alias) + r"\b", loc) for alias in aliases):
            return True
    # Keep explicit Europe-wide remote vacancies in scope, but not unqualified "remote".
    return remote and any(x in loc for x in ("europe", "eu-wide", "emea", "european union"))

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

def _profile_terms(profile: str) -> list[str]:
    text = profile.lower()
    phrases = [
        "project manager", "project management", "program manager", "programme manager",
        "project coordinator", "pmo", "scrum master", "delivery manager",
        "business operations", "operations manager", "operations analyst", "process improvement",
        "hr business partner", "human resources", "people operations", "talent acquisition", "hr generalist",
        "data analyst", "business analyst", "bi analyst", "business intelligence", "reporting analyst",
        "ai project manager", "ai operations", "it project manager", "it business analyst",
        "machine learning", "data science", "product manager", "product analyst",
        "visa sponsorship", "right to work", "work permit",
    ]
    found = [p for p in phrases if p in text]
    stop = {
        "looking", "look", "search", "find", "want", "need", "have", "with", "for", "and", "the", "from",
        "years", "year", "experience", "experienced", "using", "use", "tools", "technology", "technologies",
        "language", "languages", "fluent", "basic", "intermediate", "advanced", "proficient", "speak",
        "senior", "junior", "remote", "hybrid", "onsite", "location", "role", "roles", "job", "jobs",
        "work", "full", "time", "part", "permanent", "contract", "salary", "minimum", "maximum",
        "germany", "german", "deutschland", "netherlands", "dutch", "nederland", "holland",
        "english", "french", "spanish", "italian", "polish", "portuguese", "swedish", "danish",
        "norwegian", "turkish", "arabic", "europe", "european", "berlin", "amsterdam", "utrecht",
        "rotterdam", "munich", "hamburg", "frankfurt", "yrs",
    }
    tokens = [
        token for token in re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{2,}", text)
        if token not in stop and not token.isdigit()
    ]
    return list(dict.fromkeys(found + tokens))[:24]

def _score(job: dict[str, Any], profile: str) -> tuple[int, str]:
    prompt = profile.lower()
    title = job["job_title"].lower()
    body = f"{job.get('description', '')} {job.get('skills', '')} {job.get('seniority', '')}".lower()
    terms = _profile_terms(profile)
    title_hits = [term for term in terms if term in title]
    body_hits = [term for term in terms if term in body]
    score = min(70, len(title_hits) * 22 + len(body_hits) * 7)
    reasons = []
    if title_hits:
        reasons.append("Title: " + ", ".join(title_hits[:3]))
    if body_hits:
        reasons.append("Profile keywords: " + ", ".join(body_hits[:5]))
    years = re.search(r"(\d+)\s*\+?\s*(?:years|yrs)", prompt)
    if years:
        exp = int(years.group(1))
        if exp >= 5 and re.search(r"senior|lead|principal|manager", title + " " + body):
            score += 12
            reasons.append("Seniority may fit stated experience")
        elif exp <= 2 and re.search(r"junior|graduate|entry|associate", title + " " + body):
            score += 12
            reasons.append("Entry-level wording found")
    language_hits = [lang for lang in LANGUAGES if re.search(r"\b" + re.escape(lang) + r"\b", prompt)]
    if language_hits:
        found = [lang for lang in language_hits if re.search(r"\b" + re.escape(lang) + r"\b", body)]
        if found:
            score += min(12, 4 * len(found))
            reasons.append("Language mentioned: " + ", ".join(found))
        else:
            reasons.append("Language requirement not confirmed in listing")
    # Keep the relevance score interpretable and avoid pretending to predict hiring outcomes.
    return min(100, max(0, score)), "; ".join(reasons) or "Limited profile detail in vacancy text"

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

    unique = {}
    for row in all_rows:
        unique[row["id"]] = row
    ranked = []
    for row in unique.values():
        score, reasons = _score(row, profile)
        row["match_score"] = score
        row["match_reasons"] = reasons
        ranked.append(row)
    ranked.sort(key=lambda item: (item["match_score"], item.get("posted_date", "")), reverse=True)
    return ranked[:300], statuses
