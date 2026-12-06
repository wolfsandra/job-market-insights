# Job Market Insights Dashboard

An interactive Streamlit portfolio project for exploring job-posting patterns, salary ranges, locations, and requested skills.

## Features
- Filter postings by location, role, and seniority
- Compare average salaries by role
- Explore posting distribution by location
- See the most frequently mentioned skills
- Unit tests for data cleaning and aggregation helpers

## Tech stack
Python · Pandas · Streamlit · Plotly · Pytest · GitHub Actions

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Data
`data/sample_jobs.csv` contains synthetic sample records created solely for demonstration. It is not live vacancy data and must not be interpreted as a reliable estimate of the labor market.

## Tests
```bash
pytest -q
```

## Deployment
The included `render.yaml` describes a Render web service. The dashboard listens on the port provided by Render.

## Possible extensions
Connect a public job-posting API, add time-series trends, compare remote/hybrid roles, and enrich skill extraction with NLP.
