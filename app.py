import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from src.analysis import clean_jobs, salary_by_role, top_skills

st.set_page_config(page_title="European Job Market Monitor", page_icon="🌍", layout="wide")
st.title("🌍 European Job Market Monitor")
st.caption("Fresh vacancies across Europe in Project Management, Business Operations, HR, Data Analysis and AI / IT.")

LIVE_PATH = Path("data/jobs.json")

@st.cache_data(ttl=1800)
def load_data():
    if LIVE_PATH.exists():
        try:
            records = json.loads(LIVE_PATH.read_text(encoding="utf-8"))
            if records:
                frame = pd.DataFrame(records)
                for col in ["job_title", "seniority", "location", "company", "skills", "posted_date", "apply_url", "source", "category"]:
                    if col not in frame:
                        frame[col] = ""
                frame["salary_eur"] = pd.to_numeric(frame.get("salary_eur"), errors="coerce")
                frame["posted_date"] = pd.to_datetime(frame["posted_date"], errors="coerce", utc=True)
                frame["seniority"] = frame["seniority"].replace("", "Not specified").fillna("Not specified")
                return frame, True
        except (OSError, ValueError, TypeError):
            pass
    sample = clean_jobs(pd.read_csv("data/sample_jobs.csv"))
    sample["apply_url"] = ""
    sample["source"] = "Synthetic demo data"
    sample["category"] = "Demo"
    return sample, False

df, is_live = load_data()
if is_live:
    st.success(f"Live feed · {len(df):,} collected vacancies · refreshed by scheduled search")
else:
    st.warning("Live collection has not populated yet. Showing clearly labelled synthetic demo data.")
if df.empty:
    st.info("No vacancies have been collected yet. Run the scheduled job-search workflow in GitHub Actions.")
    st.stop()

with st.sidebar:
    st.header("Search filters")
    categories = sorted(df["category"].fillna("Other").unique())
    selected_categories = st.multiselect("Role area", categories, default=categories)
    locations = sorted(df["location"].fillna("Unspecified").unique())
    selected_locations = st.multiselect("Country / location", locations, default=locations)
    roles = sorted(df["job_title"].dropna().unique())
    selected_roles = st.multiselect("Job title", roles, default=roles)
    remote_only = st.checkbox("Remote roles only", value=False)

filtered = df[
    df["category"].fillna("Other").isin(selected_categories)
    & df["location"].fillna("Unspecified").isin(selected_locations)
    & df["job_title"].isin(selected_roles)
]
if remote_only:
    remote_col = filtered.get("remote", pd.Series(False, index=filtered.index))
    filtered = filtered[remote_col.astype(str).str.lower().isin(["true", "yes", "remote", "1"])]

if filtered.empty:
    st.info("No jobs match these filters. Adjust the selections in the sidebar.")
    st.stop()

salary_values = filtered["salary_eur"].dropna() if "salary_eur" in filtered else pd.Series(dtype=float)
c1, c2, c3 = st.columns(3)
c1.metric("Matching vacancies", f"{len(filtered):,}")
c2.metric("Average listed salary", f"€{salary_values.mean():,.0f}" if not salary_values.empty else "Not disclosed")
c3.metric("Countries / locations", filtered["location"].nunique())

left, right = st.columns(2)
with left:
    st.subheader("Average listed salary by role")
    salary = salary_by_role(filtered.dropna(subset=["salary_eur"])) if not salary_values.empty else pd.DataFrame()
    if not salary.empty:
        st.plotly_chart(px.bar(salary, x="job_title", y="salary_eur", color="job_title",
                               labels={"job_title":"Role","salary_eur":"Average salary (€)"}).update_layout(showlegend=False),
                        use_container_width=True)
    else:
        st.caption("Salary information is not published for these listings.")
with right:
    st.subheader("Vacancies by location")
    counts = filtered["location"].fillna("Unspecified").value_counts().rename_axis("location").reset_index(name="postings")
    st.plotly_chart(px.bar(counts.head(15), x="location", y="postings",
                           labels={"location":"Location","postings":"Vacancies"}),
                    use_container_width=True)

st.subheader("Most requested skills")
skills = top_skills(filtered)
if not skills.empty:
    st.plotly_chart(px.bar(skills, x="skill", y="count", labels={"skill":"Skill","count":"Mentions"}),
                    use_container_width=True)
else:
    st.caption("Skills are not consistently supplied by all job sources.")

st.subheader("Matching vacancies")
columns = ["job_title", "category", "company", "location", "seniority", "salary_eur", "posted_date", "source", "apply_url"]
visible = filtered[[c for c in columns if c in filtered]].copy()
if "posted_date" in visible:
    visible["posted_date"] = visible["posted_date"].dt.strftime("%Y-%m-%d").fillna("")
st.dataframe(
    visible.sort_values("posted_date", ascending=False, na_position="last"),
    use_container_width=True,
    hide_index=True,
    column_config={"apply_url": st.column_config.LinkColumn("Original listing", display_text="Open job")}
)
st.caption("Listings are collected from public job feeds. Always verify availability, eligibility, location and application details on the employer's original page.")
