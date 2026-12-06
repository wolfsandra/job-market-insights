"""Data cleaning and aggregation helpers for the dashboard."""
import pandas as pd

REQUIRED_COLUMNS = {"job_title", "seniority", "location", "company", "salary_eur", "skills", "posted_date"}

def clean_jobs(data: pd.DataFrame) -> pd.DataFrame:
    """Validate and normalize job-posting records."""
    missing = REQUIRED_COLUMNS - set(data.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
    result = data.copy()
    result["salary_eur"] = pd.to_numeric(result["salary_eur"], errors="coerce")
    result["posted_date"] = pd.to_datetime(result["posted_date"], errors="coerce")
    for col in ["job_title", "seniority", "location", "company", "skills"]:
        result[col] = result[col].fillna("").astype(str).str.strip()
    result = result.dropna(subset=["salary_eur", "posted_date"])
    result = result[result["salary_eur"] > 0]
    return result.reset_index(drop=True)

def salary_by_role(data: pd.DataFrame) -> pd.DataFrame:
    """Return mean salary by role, highest first."""
    return (data.groupby("job_title", as_index=False)["salary_eur"].mean()
            .sort_values("salary_eur", ascending=False))

def top_skills(data: pd.DataFrame, limit: int = 12) -> pd.DataFrame:
    """Count skill mentions across comma-separated skill lists."""
    skills = (skill.strip() for value in data["skills"].dropna() for skill in str(value).split(","))
    counts = pd.Series([s for s in skills if s]).value_counts().head(limit)
    return counts.rename_axis("skill").reset_index(name="count")
