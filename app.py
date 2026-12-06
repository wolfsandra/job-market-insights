import pandas as pd
import plotly.express as px
import streamlit as st

from src.job_search import search_jobs

st.set_page_config(page_title="Personalised Job Search", page_icon="🎯", layout="wide")
st.title("🎯 Personalised Job Search")
st.write(
    "Describe the role you want in your own words. Include job titles, years of experience, "
    "tools and technologies, languages, work authorisation, salary, preferred locations and remote preferences."
)

with st.form("job_profile"):
    profile = st.text_area(
        "Your job-search prompt",
        height=190,
        placeholder=(
            "Example: I am looking for Project Manager or Business Operations roles. "
            "I have 5 years of experience managing cross-functional projects, use Jira, "
            "MS Project, Excel and Power BI, and have worked with SAP and AI tools. "
            "I speak English fluently and have basic German. I want hybrid or remote roles "
            "in Germany or the Netherlands, preferably Berlin, Amsterdam or Utrecht. "
            "I am open to permanent full-time roles."
        ),
    )
    col_a, col_b = st.columns(2)
    with col_a:
        germany = st.checkbox("Germany", value=True)
    with col_b:
        netherlands = st.checkbox("Netherlands", value=True)
    search_clicked = st.form_submit_button("Search live vacancies", type="primary", use_container_width=True)

st.caption(
    "Phase 1 searches Germany and the Netherlands. Your prompt is used to rank vacancies; "
    "the country checkboxes define the geographic scope."
)

if search_clicked:
    if not profile.strip():
        st.error("Please describe the roles and experience you are looking for.")
    elif not (germany or netherlands):
        st.error("Select at least one country.")
    else:
        with st.spinner("Searching public job feeds and configured employer career boards..."):
            jobs, statuses = search_jobs(
                profile=profile,
                countries=[c for c, enabled in [("Germany", germany), ("Netherlands", netherlands)] if enabled],
            )
        st.session_state["jobs"] = jobs
        st.session_state["statuses"] = statuses
        st.session_state["profile"] = profile

if "statuses" in st.session_state:
    st.subheader("Sources checked")
    cols = st.columns(max(1, len(st.session_state["statuses"])))
    for col, (source, status) in zip(cols, st.session_state["statuses"].items()):
        with col:
            if status.get("ok"):
                st.metric(source, f"{status.get('count', 0)} found")
                if status.get("message"):
                    st.caption(status["message"])
            else:
                st.metric(source, "Unavailable")
                st.caption(status.get("message", "Source could not be queried."))

    jobs = st.session_state.get("jobs", [])
    if not jobs:
        st.warning(
            "No matching vacancies were returned by the connected public sources. "
            "Try broader role terms or check again later. This does not mean there are no suitable jobs."
        )
    else:
        df = pd.DataFrame(jobs)
        st.success(f"{len(df)} matching vacancies found. Results are ranked against your prompt.")
        a, b, c = st.columns(3)
        a.metric("Matching jobs", len(df))
        b.metric("Sources", df["source"].nunique())
        c.metric("Locations", df["location"].nunique())

        if "match_reasons" in df:
            st.caption("Match scores are transparent keyword relevance indicators, not an AI hiring assessment.")
        display = df.copy()
        if "posted_date" in display:
            display["posted_date"] = pd.to_datetime(display["posted_date"], errors="coerce", utc=True).dt.strftime("%Y-%m-%d").fillna("Not stated")
        columns = ["match_score", "job_title", "company", "location", "seniority", "salary", "posted_date", "source", "match_reasons", "apply_url"]
        display = display[[x for x in columns if x in display]]
        st.dataframe(
            display,
            use_container_width=True,
            hide_index=True,
            column_config={
                "apply_url": st.column_config.LinkColumn("Original vacancy", display_text="Open / apply"),
                "match_score": st.column_config.ProgressColumn("Match", min_value=0, max_value=100, format="%d%%"),
            },
        )
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("Download matching jobs (CSV)", csv, "matching_jobs.csv", "text/csv")

st.divider()
st.subheader("Sources and coverage")
st.markdown(
    """
- **Germany — Federal Employment Agency:** public job-search endpoint documented by the German Federal Employment Agency API reference.
- **Germany and Netherlands — Arbeitnow:** public job-board feed. Its inventory is not a complete national vacancy register and tends to be stronger in technology roles.
- **Employer ATS career boards:** Greenhouse, Lever and Ashby public job-board APIs can be queried when employer board slugs are configured by the operator.
- **Netherlands government:** the official *Werken voor Nederland* vacancy portal is linked below. The Dutch government data catalogue describes a government-vacancy API, but its API documentation currently requires separate access; Werk.nl does not offer a public API for all vacancies. We do not scrape login-protected or undocumented endpoints.
    """
)
st.markdown(
    "- [German Federal Employment Agency job search](https://www.arbeitsagentur.de/jobsuche)  \\n"
    "- [Dutch government vacancies — Werken voor Nederland](https://www.werkenvoornederland.nl/vacatures)  \\n"
    "- [Dutch national vacancy service — Werk.nl](https://www.werk.nl/werkzoekenden/vacatures/)  \\n"
    "- [Arbeitnow](https://www.arbeitnow.com/)  \\n"
    "- [Adzuna API developer portal](https://developer.adzuna.com/)"
)
st.info(
    "This first phase performs a live search when you submit your prompt. It does not yet save personal profiles, "
    "send alerts, or run daily searches for individual users. Search coverage depends on the public feeds and ATS "
    "boards connected; listings should always be verified on the employer's original page."
)
