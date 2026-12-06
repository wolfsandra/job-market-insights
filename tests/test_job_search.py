import pytest

from src.job_search import _country_allowed, _infer_country, _normalise, _profile_terms, _score

def test_profile_terms_detects_multiple_role_phrases():
    terms = _profile_terms("I want Project Manager or Business Operations roles in Germany")
    assert "project manager" in terms
    assert "business operations" in terms

def test_normalise_arbeitnow_job():
    row = _normalise({
        "title": "Project Manager",
        "company_name": "Example GmbH",
        "location": "Berlin, Germany",
        "url": "https://example.com/job/1",
        "tags": ["Jira", "Agile"],
        "created_at": 1760000000,
    }, "Arbeitnow")
    assert row["job_title"] == "Project Manager"
    assert row["company"] == "Example GmbH"
    assert row["apply_url"].startswith("https://")

def test_country_filter_keeps_germany_and_netherlands():
    assert _country_allowed("Berlin, Germany", False, ["Germany", "Netherlands"])
    assert _country_allowed("Amsterdam, Netherlands", False, ["Germany", "Netherlands"])
    assert not _country_allowed("Paris, France", False, ["Germany", "Netherlands"])

def test_profile_score_rewards_title_match():
    job = {
        "job_title": "Project Manager",
        "description": "Manage projects with Jira and Agile methods.",
        "skills": "Jira Agile",
        "seniority": "Senior",
    }
    score, reasons = _score(job, "Senior Project Manager with 5 years experience and Jira")
    assert score > 0
    assert "Title" in reasons

def test_infer_country_from_city_only_job_locations():
    assert _infer_country("Berlin") == "Germany"
    assert _infer_country("Amsterdam") == "Netherlands"
    assert _infer_country("Paris") is None

def test_generic_manager_title_is_not_a_match_for_project_search():
    job = {
        "job_title": "Territory Account Manager",
        "description": "Manage enterprise sales accounts and business development.",
        "skills": "Sales",
        "seniority": "Senior",
    }
    score, reasons = _score(job, "Project Manager or Business Operations Manager with 5 years experience and Jira")
    assert score == 0
    assert "does not match" in reasons

def test_requested_role_and_tools_receive_relevant_score():
    job = {
        "job_title": "Project Manager",
        "description": "Lead projects using Jira, Confluence and Agile methods.",
        "skills": "Jira Confluence Agile",
        "seniority": "Mid-level",
    }
    score, reasons = _score(job, "Project Manager with 5 years experience, Jira, Confluence and Agile")
    assert score >= 60
    assert "Requested title" in reasons
    assert "Relevant skills/tools" in reasons


def test_infer_country_recognises_netherlands_aliases():
    assert _infer_country('Netherlands') == 'Netherlands'
    assert _infer_country('The Hague, NL') == 'Netherlands'


def test_country_filter_accepts_worldwide_remote_roles():
    assert _country_allowed('Anywhere / worldwide', True, ['Germany'])
    assert not _country_allowed('Paris, France', False, ['Germany', 'Netherlands'])


def test_remote_country_filter_rejects_mixed_regions_and_unknown_locations():
    assert not _country_allowed("APAC, Europe, USA", True, ["Germany", "Netherlands"])
    assert not _country_allowed("", True, ["Germany", "Netherlands"])
    assert not _country_allowed("Not specified", True, ["Germany", "Netherlands"])
    assert _country_allowed("Europe", True, ["Germany", "Netherlands"])


def test_remote_country_filter_accepts_worldwide():
    assert _country_allowed("Worldwide", True, ["Germany"])
    assert _country_allowed("Anywhere", True, ["Netherlands"])
