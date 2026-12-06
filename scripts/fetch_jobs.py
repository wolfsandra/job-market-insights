"""Collect public European vacancies and persist a deduplicated JSON feed.

Sources:
- Arbeitnow public job-board API (broad Europe/Germany coverage)
- EuroJobs public API (European IT roles)

No login, scraping of authenticated pages, or bypassing access controls.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "jobs.json"
ARBEITNOW = "https://www.arbeitnow.com/api/job-board-api"
EUROJOBS = "https://eurojobs.ai/api/v1/jobs"
HEADERS = {"User-Agent": "EuropeanJobMarketMonitor/1.0 (public job-feed client)"}

ROLE_PATTERNS = {
    "Project Management": r"project manager|project management|programme manager|program manager|project coordinator|pmo|scrum master|delivery manager|portfolio manager",
    "Business Operations": r"business operations|operations manager|operations analyst|business operations analyst|process improvement|operational excellence|business process|strategy operations",
    "HR": r"human resources|\bhr\b|people operations|people partner|talent acquisition|recruiter|hr business partner|hr generalist|people manager",
    "Data Analysis": r"data analyst|business analyst|bi analyst|business intelligence|reporting analyst|analytics consultant|insights analyst|data quality analyst",
    "AI / IT": r"artificial intelligence|\bai\b|machine learning|it project|it manager|it business analyst|ai operations|technical project|technology project|data engineer|ai product",
}
ROLE_TERMS = [
    "project manager", "project management", "program manager", "PMO",
    "business operations", "operations manager", "process improvement",
    "human resources", "people operations", "talent acquisition", "HR business partner",
    "data analyst", "business analyst", "BI analyst", "reporting analyst",
    "AI project manager", "AI operations", "IT project manager", "machine learning",
]

def text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(str(x) for x in value if x is not None)
    return re.sub(r"<[^>]+>", " ", str(value)).strip()

def classify(title: str, description: str = "", tags: str = "") -> str | None:
    # Prefer title and structured tags to avoid matching unrelated roles that
    # merely mention a function somewhere in a long description.
    haystack = f"{title} {tags}".lower()
    for category, pattern in ROLE_PATTERNS.items():
        if re.search(pattern, haystack, flags=re.I):
            return category
    return None

def salary_number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    raw = str(value).lower().replace(",", "").replace("€", " ")
    match = re.search(r"(?<!\d)(\d{2,6})(?:\.\d+)?", raw)
    if not match:
        return None
    amount = float(match.group(0))
    if "k" in raw and amount < 1000:
        amount *= 1000
    return amount if 10000 <= amount <= 1000000 else None

def normalize(item: dict[str, Any], source: str) -> dict[str, Any] | None:
    title = text(item.get("title") or item.get("job_title") or item.get("name"))
    company = text(item.get("company") or item.get("company_name") or item.get("employer"))
    location = text(item.get("location") or item.get("locations") or item.get("country") or "Europe")
    description = text(item.get("description") or item.get("description_text") or item.get("summary"))
    tags = text(item.get("tags") or item.get("skills") or item.get("categories"))
    category = classify(title, description, tags)
    if not title or not category:
        return None
    url = text(item.get("url") or item.get("apply_url") or item.get("application_url") or item.get("job_url"))
    if not url.startswith("http"):
        return None
    posted = (item.get("created_at") or item.get("posted_at") or item.get("published_at")
              or item.get("posted_date") or item.get("date") or "")
    if isinstance(posted, (int, float)):
        posted = datetime.fromtimestamp(posted, tz=timezone.utc).isoformat()
    salary = salary_number(item.get("salary") or item.get("salary_eur") or item.get("salary_min"))
    if salary and salary < 10000:
        salary = None
    seniority = text(item.get("seniority") or item.get("experience") or item.get("level") or "Not specified")
    remote_value = item.get("remote", item.get("is_remote", False))
    remote = remote_value is True or str(remote_value).strip().lower() in {"true", "yes", "remote", "1"}
    job_id = text(item.get("id") or item.get("slug")) or hashlib.sha256(url.encode()).hexdigest()[:20]
    return {
        "id": f"{source}:{job_id}",
        "job_title": title,
        "category": category,
        "company": company or "Not specified",
        "location": location or "Europe",
        "seniority": seniority,
        "salary_eur": salary,
        "skills": tags,
        "posted_date": text(posted),
        "apply_url": url,
        "source": source,
        "remote": bool(remote),
        "description": description[:1200],
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }

def extract_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in ("data", "jobs", "results", "items", "vacancies"):
            value = payload.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
    return []

def fetch_arbeitnow(session: requests.Session) -> list[dict[str, Any]]:
    found = []
    for page in range(1, 6):
        response = session.get(ARBEITNOW, params={"page": page}, timeout=30)
        response.raise_for_status()
        payload = response.json()
        items = extract_items(payload)
        if not items:
            break
        found.extend(x for x in (normalize(item, "Arbeitnow") for item in items) if x)
        if not payload.get("links", {}).get("next") if isinstance(payload, dict) else False:
            break
        time.sleep(0.4)
    return found

def fetch_eurojobs(session: requests.Session) -> list[dict[str, Any]]:
    found = []
    # EuroJobs is an IT-focused EU/EEA/UK/Swiss feed; targeted queries keep requests modest.
    for term in ("project manager", "business analyst", "data analyst", "AI", "operations"):
        response = session.get(EUROJOBS, params={"q": term}, timeout=30)
        if response.status_code == 404:
            break
        response.raise_for_status()
        found.extend(x for x in (normalize(item, "EuroJobs") for item in extract_items(response.json())) if x)
        time.sleep(0.4)
    return found

def main() -> None:
    session = requests.Session()
    session.headers.update(HEADERS)
    collected: list[dict[str, Any]] = []
    for source_name, fetch in (("Arbeitnow", fetch_arbeitnow), ("EuroJobs", fetch_eurojobs)):
        try:
            rows = fetch(session)
            print(f"{source_name}: matched {len(rows)} relevant listings")
            collected.extend(rows)
        except Exception as exc:
            print(f"{source_name} fetch failed: {exc}")
    if not collected:
        raise SystemExit("No source returned matching vacancies; keeping the previous feed unchanged.")
    previous = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    by_id = {row["id"]: row for row in previous if isinstance(row, dict) and row.get("id")}
    for row in collected:
        by_id[row["id"]] = row
    merged = sorted(by_id.values(), key=lambda row: row.get("posted_date") or "", reverse=True)[:5000]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(merged)} deduplicated listings ({len(collected)} fetched this run).")

if __name__ == "__main__":
    main()
