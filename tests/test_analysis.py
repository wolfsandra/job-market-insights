import pandas as pd
import pytest
from src.analysis import clean_jobs, salary_by_role, top_skills

@pytest.fixture
def sample():
    return pd.DataFrame({
        "job_title": ["Data Analyst", "Data Scientist", "Data Analyst"],
        "seniority": ["Junior", "Mid", "Senior"],
        "location": ["Berlin", "Munich", "Berlin"],
        "company": ["A", "B", "C"],
        "salary_eur": [45000, 65000, 55000],
        "skills": ["SQL, Python", "Python, ML", "SQL, Tableau"],
        "posted_date": ["2025-01-01", "2025-01-02", "2025-01-03"],
    })

def test_clean_jobs_converts_types_and_keeps_valid_rows(sample):
    cleaned = clean_jobs(sample)
    assert len(cleaned) == 3
    assert pd.api.types.is_datetime64_any_dtype(cleaned["posted_date"])

def test_clean_jobs_drops_invalid_salary(sample):
    sample.loc[0, "salary_eur"] = "not-a-number"
    assert len(clean_jobs(sample)) == 2

def test_salary_by_role_averages_and_sorts(sample):
    result = salary_by_role(clean_jobs(sample))
    assert result.iloc[0]["job_title"] == "Data Scientist"
    assert result.iloc[1]["salary_eur"] == 50000

def test_top_skills_counts_mentions(sample):
    result = top_skills(clean_jobs(sample))
    counts = dict(zip(result["skill"], result["count"]))
    assert counts["Python"] == 2
    assert counts["SQL"] == 2

def test_clean_jobs_requires_columns():
    with pytest.raises(ValueError, match="Missing required columns"):
        clean_jobs(pd.DataFrame({"job_title": ["Analyst"]}))
