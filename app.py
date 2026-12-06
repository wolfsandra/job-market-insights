import pandas as pd
import plotly.express as px
import streamlit as st
from src.analysis import clean_jobs, salary_by_role, top_skills

st.set_page_config(page_title="Job Market Insights", page_icon="📊", layout="wide")
st.title("📊 Job Market Insights Dashboard")
st.caption("Explore hiring trends, salaries, locations, and in-demand skills using an illustrative sample dataset.")

@st.cache_data
def load_data():
    return clean_jobs(pd.read_csv("data/sample_jobs.csv"))

df = load_data()
if df.empty:
    st.warning("No job records found.")
    st.stop()

with st.sidebar:
    st.header("Filters")
    locations = sorted(df["location"].dropna().unique())
    selected_locations = st.multiselect("Location", locations, default=locations)
    roles = sorted(df["job_title"].dropna().unique())
    selected_roles = st.multiselect("Job title", roles, default=roles)
    seniorities = sorted(df["seniority"].dropna().unique())
    selected_seniorities = st.multiselect("Seniority", seniorities, default=seniorities)

filtered = df[
    df["location"].isin(selected_locations)
    & df["job_title"].isin(selected_roles)
    & df["seniority"].isin(selected_seniorities)
]
if filtered.empty:
    st.info("No jobs match these filters. Adjust the selections in the sidebar.")
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("Job postings", f"{len(filtered):,}")
c2.metric("Average annual salary", f"€{filtered['salary_eur'].mean():,.0f}")
c3.metric("Locations", filtered["location"].nunique())

left, right = st.columns(2)
with left:
    salary = salary_by_role(filtered)
    st.subheader("Average salary by role")
    st.plotly_chart(px.bar(salary, x="job_title", y="salary_eur", color="job_title",
                           labels={"job_title":"Role","salary_eur":"Average salary (€)"}).update_layout(showlegend=False),
                    use_container_width=True)
with right:
    st.subheader("Postings by location")
    counts = filtered["location"].value_counts().rename_axis("location").reset_index(name="postings")
    st.plotly_chart(px.pie(counts, names="location", values="postings", hole=0.45),
                    use_container_width=True)

st.subheader("Most requested skills")
skills = top_skills(filtered)
if not skills.empty:
    st.plotly_chart(px.bar(skills, x="skill", y="count", labels={"skill":"Skill","count":"Mentions"}),
                    use_container_width=True)
else:
    st.info("No skills listed for the current filters.")

st.subheader("Explore job postings")
st.dataframe(filtered[["job_title","seniority","location","company","salary_eur","skills","posted_date"]],
             use_container_width=True, hide_index=True)
st.caption("Demo data is synthetic and for portfolio demonstration only; it does not represent live vacancies or market statistics.")
