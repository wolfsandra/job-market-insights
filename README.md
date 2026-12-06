# Personalised Job Search — Germany & Netherlands

A Streamlit application where a job seeker describes their requirements in one natural-language prompt. The application searches connected public vacancy sources, ranks returned listings against the prompt, and links directly to the original vacancy.

## User experience
Write one prompt with any combination of:
- Desired job titles, functions and seniority
- Years of experience and responsibilities
- Tools, platforms, methods and technologies
- Languages and proficiency requirements
- Preferred cities, countries, commuting radius and remote / hybrid / onsite preference
- Employment type, salary expectations and work authorisation

Select Germany and/or the Netherlands, then choose **Search live vacancies**. Results are deduplicated and ranked with a transparent keyword relevance score. The prompt is not sent to an external AI provider.

## Phase 1 sources
- **Germany:** Federal Employment Agency public job-search API.
- **Germany / Netherlands:** Arbeitnow public job-board feed (its coverage is not comprehensive and is more technology-oriented).
- **Germany / Netherlands:** Adzuna API connector (optional; requires a free developer app ID and key, stored as Render environment variables).
- **Employer career pages:** public Greenhouse, Lever and Ashby job-board APIs when employer board slugs are configured.
- **Netherlands government:** the official [Werken voor Nederland](https://www.werkenvoornederland.nl/vacatures) portal is linked in the app. The government data catalogue describes a vacancy API for central-government career sites, but the documentation requires separate access. The UWV confirms Werk.nl does not provide a public API for all its vacancies. The application does not scrape undocumented or protected pages.

### Configure Adzuna
Register at [Adzuna Developer](https://developer.adzuna.com/) to obtain an `app_id` and `app_key`, then add these as environment variables in Render:
- `ADZUNA_APP_ID`
- `ADZUNA_APP_KEY`

Adzuna's API documentation describes country-specific job search endpoints for Germany (`de`) and the Netherlands (`nl`). Personal job-search use is permitted under its API terms; observe the provider's display and attribution requirements.

## Configure employer ATS boards
Set a Render environment variable named `ATS_BOARDS` to a JSON array, for example:
```json
[
  {"provider":"greenhouse","slug":"example-company","country":"Germany"},
  {"provider":"lever","slug":"another-company","country":"Netherlands"},
  {"provider":"ashby","slug":"ai-company","country":"Germany"}
]
```
Only use employer board slugs you have identified from their public careers pages. Public ATS APIs return one employer's board at a time; they are not global search engines. Keep the list to employers you actually want to monitor.

## Local setup
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Tests
```bash
pytest -q
```

## Important limitations
- Phase 1 performs a live search when a user submits a prompt. It does not yet save personal profiles, send alerts, or run background searches for each user.
- The relevance score is keyword-based, not an AI judgement or guarantee of eligibility.
- Job-board coverage varies; some employers do not expose public feeds, and some platforms require commercial API access or a partnership.
- Salary, language requirements and work-authorisation details may be missing. Verify all details and vacancy status on the employer's original page.
- The app is a discovery tool, not an employment agency.
