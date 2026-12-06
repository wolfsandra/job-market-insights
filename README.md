# European Job Market Monitor

A Streamlit dashboard that collects and tracks public job listings across Europe for:
- Project Management (Project Manager, PMO, Program / Project Coordinator, Delivery Manager)
- Business Operations (Operations, Process Improvement, Business Operations)
- HR (People Operations, Talent Acquisition, HR Business Partner, HR Generalist)
- Data Analysis (Data Analyst, Business Analyst, BI / Reporting Analyst)
- AI / IT (AI and IT project roles, AI Operations, Machine Learning and related roles)

## Live data collection
A GitHub Actions workflow runs every day at **06:00 UTC** and can also be started manually from the Actions tab. It collects public vacancies from:
- [Arbeitnow](https://www.arbeitnow.com/) — broad Europe-focused job feed with particularly strong German coverage.
- [EuroJobs](https://eurojobs.ai/) — European IT-focused job feed.

The collector normalizes records, matches the target role groups, deduplicates listings, and stores the rolling feed in `data/jobs.json`. The dashboard displays links to original listings. Sources and coverage vary; no single feed represents every European vacancy.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/fetch_jobs.py
streamlit run app.py
```

## Schedule and workflow
The workflow is `.github/workflows/job-search.yml`. It requires repository Actions permissions that allow the workflow token to write repository contents. The scheduled run commits updated `data/jobs.json` only when the feed changes.

## Tests
```bash
pytest -q
```

## Data quality and limitations
- Listings are public-feed results, not endorsements or guarantees that a vacancy remains open.
- Always confirm the vacancy on the employer's original page before applying.
- Salary is frequently not disclosed and is left blank when unavailable.
- The feeds are strongest in their respective coverage areas; role matching is keyword-based and may miss relevant vacancies or include false positives.
- This is a job discovery aid, not an employment agency or a guarantee of complete Europe-wide coverage.
- The dashboard falls back to clearly labelled synthetic sample data only until the first live collection succeeds.
