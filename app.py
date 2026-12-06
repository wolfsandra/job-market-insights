import pandas as pd
import streamlit as st

from src.job_search import search_jobs

st.set_page_config(
    page_title="CareerScope | Job Search",
    page_icon="◎",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
    :root { --ink:#172235; --muted:#66758a; --line:#e6ebf2; --accent:#3157d5; --soft:#f4f7fc; }
    html, body, [class*="css"] { font-family:'DM Sans',sans-serif; color:var(--ink); }
    .stApp { background:linear-gradient(180deg,#f7f9fd 0%,#ffffff 340px); }
    .block-container { max-width:1440px; padding-top:2rem; padding-bottom:3rem; }
    h1,h2,h3 { font-family:'Manrope',sans-serif !important; letter-spacing:-.035em; color:var(--ink); }
    .hero { padding:1.6rem 1.8rem; border:1px solid #e5eaf4; border-radius:20px;
            background:linear-gradient(120deg,#ffffff 0%,#f0f4ff 100%);
            box-shadow:0 12px 34px rgba(27,45,82,.06); margin-bottom:1.3rem; }
    .eyebrow { color:#3157d5; font-weight:700; font-size:.75rem; letter-spacing:.12em; text-transform:uppercase; }
    .hero h1 { font-size:2.25rem; margin:.35rem 0 .45rem; }
    .hero p { color:#5f6e82; max-width:850px; margin:0; font-size:1rem; }
    .section-kicker { color:#718096; font-size:.76rem; font-weight:700; text-transform:uppercase; letter-spacing:.1em; margin:.2rem 0 .45rem; }
    div[data-testid="stMetric"] { background:#fff; border:1px solid var(--line); padding:1rem 1.1rem; border-radius:14px; box-shadow:0 4px 14px rgba(30,50,80,.035); }
    div[data-testid="stMetricLabel"] { color:#65748a; font-weight:600; }
    div[data-testid="stMetricValue"] { color:#18263c; font-family:'Manrope',sans-serif; }
    div[data-testid="stForm"] { background:#fff; border:1px solid var(--line); padding:1.25rem 1.35rem; border-radius:18px; box-shadow:0 8px 26px rgba(30,50,80,.045); }
    .source-card { background:#fff; border:1px solid var(--line); border-radius:13px; padding:.85rem 1rem; min-height:104px; }
    .source-name { color:#596a80; font-size:.82rem; font-weight:600; }
    .source-count { font-family:'Manrope',sans-serif; color:#1b2b44; font-size:1.55rem; font-weight:800; margin:.15rem 0; }
    .source-note { color:#8491a2; font-size:.73rem; line-height:1.35; }
    .stButton button[kind="primary"], .stFormSubmitButton button { border-radius:10px; font-weight:700; min-height:2.8rem; }
    .stDownloadButton button { border-radius:9px; }
    div[data-testid="stDataFrame"] { border:1px solid var(--line); border-radius:12px; overflow:hidden; }
    .footnote { color:#8491a2; font-size:.8rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <section class="hero">
      <div class="eyebrow">CareerScope · Phase 1</div>
      <h1>Find your next opportunity.</h1>
      <p>Search vacancies across Germany and the Netherlands. Describe your experience and ambitions in plain language; results are ranked against your requirements and linked to the original listing.</p>
    </section>
    """,
    unsafe_allow_html=True,
)

with st.form("job_profile", border=False):
    st.markdown("### Build your search")
    st.caption("Be specific about target roles, experience, tools, languages, work preferences and location.")
    profile = st.text_area(
        "Your job-search brief",
        height=150,
        placeholder=(
            "Example: Project Manager or Business Operations roles. 5 years' experience leading "
            "cross-functional projects. Jira, MS Project, Excel and Power BI. Fluent English, "
            "basic German. Hybrid or remote in Germany or the Netherlands. Permanent full-time."
        ),
        label_visibility="collapsed",
    )
    country_col, country_col2, _ = st.columns([1, 1, 3])
    with country_col:
        germany = st.checkbox("Germany", value=True)
    with country_col2:
        netherlands = st.checkbox("Netherlands", value=True)
    search_clicked = st.form_submit_button(
        "Search live vacancies  →", type="primary", use_container_width=True
    )

st.markdown(
    '<p class="footnote">Your prompt ranks vacancies; country selection controls the search geography. '
    'Searches run when you submit and do not yet create automatic alerts.</p>',
    unsafe_allow_html=True,
)

if search_clicked:
    if not profile.strip():
        st.error("Add a short description of the roles and experience you are looking for.")
    elif not (germany or netherlands):
        st.error("Select at least one country to search.")
    else:
        selected_countries = [
            country for country, enabled in
            (("Germany", germany), ("Netherlands", netherlands)) if enabled
        ]
        with st.spinner("Searching connected job sources and checking relevance…"):
            jobs, statuses = search_jobs(profile=profile, countries=selected_countries)
        st.session_state["jobs"] = jobs
        st.session_state["statuses"] = statuses
        st.session_state["profile"] = profile
        st.session_state["searched_countries"] = selected_countries

if "statuses" in st.session_state:
    st.markdown("### Search overview")
    jobs = st.session_state.get("jobs", [])
    statuses = st.session_state["statuses"]
    found_sources = sum(1 for value in statuses.values() if value.get("ok") and value.get("count", 0) > 0)
    total_retrieved = sum(int(value.get("count", 0)) for value in statuses.values() if value.get("ok"))
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Relevant vacancies", len(jobs))
    col2.metric("Sources with results", found_sources)
    col3.metric("Raw listings retrieved", total_retrieved)
    col4.metric("Countries", len(st.session_state.get("searched_countries", [])))

    st.markdown('<div class="section-kicker">Source performance</div>', unsafe_allow_html=True)
    source_cols = st.columns(3)
    for index, (source, status) in enumerate(statuses.items()):
        with source_cols[index % 3]:
            count = int(status.get("count", 0))
            message = status.get("message", "")
            if not status.get("ok"):
                label = "Unavailable"
            elif count:
                label = f"{count:,} listings"
            elif message:
                label = "Not connected"
            else:
                label = "No listings found"
            st.markdown(
                f'<div class="source-card"><div class="source-name">{source}</div>'
                f'<div class="source-count">{label}</div>'
                f'<div class="source-note">{message or ("Source responded successfully" if status.get("ok") else "Could not retrieve listings")}</div></div>',
                unsafe_allow_html=True,
            )

    st.markdown("### Matching opportunities")
    if not jobs:
        st.info(
            "No vacancies passed the current relevance and location checks. Try broadening the role "
            "titles or skills. This does not mean there are no suitable jobs."
        )
    else:
        df = pd.DataFrame(jobs)
        left, right = st.columns([3, 1])
        with left:
            st.caption("Sorted by relevance and posting date. Always confirm details on the employer's original vacancy page.")
        with right:
            minimum_score = st.select_slider(
                "Minimum match",
                options=[0, 40, 50, 60, 70, 80],
                value=40,
                format_func=lambda value: f"{value}%+",
            )
        if "match_score" in df:
            df = df[df["match_score"] >= minimum_score].copy()
        display = df.copy()
        if "posted_date" in display:
            display["posted_date"] = pd.to_datetime(
                display["posted_date"], errors="coerce", utc=True
            ).dt.strftime("%Y-%m-%d").fillna("Not stated")
        columns = [
            "match_score", "job_title", "company", "location", "seniority",
            "salary", "posted_date", "source", "match_reasons", "apply_url",
        ]
        display = display[[column for column in columns if column in display]]
        st.dataframe(
            display,
            use_container_width=True,
            hide_index=True,
            height=min(620, 42 + 38 * max(1, len(display))),
            column_config={
                "apply_url": st.column_config.LinkColumn("Original vacancy", display_text="View / apply ↗"),
                "match_score": st.column_config.ProgressColumn(
                    "Match", min_value=0, max_value=100, format="%d%%"
                ),
                "job_title": st.column_config.TextColumn("Role", width="large"),
                "match_reasons": st.column_config.TextColumn("Why it matched", width="large"),
                "posted_date": st.column_config.TextColumn("Posted"),
            },
        )
        download = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "↓  Export matching vacancies (CSV)",
            download,
            "careerscope_matching_jobs.csv",
            "text/csv",
        )

with st.expander("About sources, matching and coverage"):
    st.markdown(
        """
        - **Germany:** Federal Employment Agency public job-search service.
        - **General job feeds:** Arbeitnow.
        - **Remote roles:** Himalayas and Jobicy, subject to country-eligibility checks.
        - **Employer career pages:** Greenhouse, Lever, Ashby, Recruitee and SmartRecruiters when verified board identifiers are configured.
        - **Optional aggregator:** Adzuna requires API credentials and is not required to run a search.
        
        Results are ranked using transparent title and keyword relevance rules, not an AI hiring assessment. A source showing zero results is not proof that no vacancies exist there. Listings and application links should be checked on the original employer website.
        """
    )
    st.markdown(
        "- [German Federal Employment Agency](https://www.arbeitsagentur.de/jobsuche)  \n"
        "- [Werken voor Nederland](https://www.werkenvoornederland.nl/vacatures)  \n"
        "- [Werk.nl](https://www.werk.nl/werkzoekenden/vacatures/)  \n"
        "- [Arbeitnow](https://www.arbeitnow.com/)  \n"
        "- [Himalayas](https://himalayas.app/jobs) · [Jobicy](https://jobicy.com/)"
    )

st.markdown(
    '<hr><p class="footnote">CareerScope · Germany & Netherlands · Search results are indicative; '
    'verify availability, eligibility and requirements with the hiring organisation.</p>',
    unsafe_allow_html=True,
)
