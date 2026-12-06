# Germany and Netherlands job-source coverage

The searcher uses public, documented feeds and employer-hosted ATS job-board endpoints. It does not bypass logins, paywalls, CAPTCHAs, robots controls, or private APIs. Every result should retain its original source and application URL.

## Connectors currently implemented

| Connector | Coverage | Access / setup |
|---|---|---|
| Federal Employment Agency (Bundesagentur für Arbeit) | Germany | Public job-search endpoint; queried automatically when Germany is selected. |
| Arbeitnow | Germany / Europe | Public job-board API; country-filtered after retrieval. |
| Adzuna | Germany and Netherlands | Requires Render environment variables `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`. |
| Himalayas | Remote roles open to candidates in Germany / Netherlands | Free public country-filtered API; attribution and original application-link rules are respected. |
| Jobicy | Europe-wide remote roles | Free public API; filtered to Europe-eligible listings and original source URLs retained. |
| Greenhouse, Lever, Ashby | Employer career pages | Public ATS endpoints; add employer board slugs to `ATS_BOARDS`. |
| Recruitee | Employer career pages | Public company offers endpoint; add company slug to `ATS_BOARDS`. |
| SmartRecruiters | Employer career pages | Public company postings endpoint; add company identifier to `ATS_BOARDS`. |

`ATS_BOARDS` is a JSON array, for example:

```json
[
  {"provider":"greenhouse","slug":"company-board-token","country":"Germany"},
  {"provider":"lever","slug":"company-site-slug","country":"Netherlands"},
  {"provider":"ashby","slug":"company-board","country":"Germany"},
  {"provider":"recruitee","slug":"company-subdomain","country":"Netherlands"},
  {"provider":"smartrecruiters","slug":"company-identifier","country":"Germany"}
]
```

Only use a slug verified from the employer's actual careers page. Recruiters and staffing companies can be added in the same way when their vacancies are hosted on a supported ATS; this avoids scraping recruiter search pages and captures the employer's live posting data.

## High-value boards to add or search through approved feeds

### Germany

- General: StepStone, Indeed, LinkedIn Jobs, XING Jobs, Jobware, meinestadt.de, JobScout24, stellenanzeigen.de, Jobvector.
- Public / government: Bundesagentur für Arbeit, Interamt (public-sector roles), EURES, Make it in Germany.
- Startups / technology: Berlin Startup Jobs, GermanTech Jobs, Pegel, Jobs Without German, Germany Dev Jobs, Wellfound, Otta/Welcome to the Jungle, Honeypot, Landing.jobs.
- Research / academia: academics.de, EURAXESS, Academic Positions.
- Recruiters / staffing: Hays, Randstad, Robert Half, Michael Page, Robert Walters, Amadeus Fire, DIS AG, GULP, FERCHAU, Page Personnel, Manpower, Adecco.

### Netherlands

- General: Nationale Vacaturebank, Indeed, LinkedIn Jobs, Intermediair, Jobbird, Jooble, Careerjet, YoungCapital.
- Public / government: Werk.nl / UWV, Werken voor Nederland, EURES, European Job Days.
- Startups / scale-ups: Wellfound, Dutch Startup Jobs, I amsterdam Startup Map, Work in South Holland startup board, Make it in the North, Magnet.me, The Next Web / TNW jobs, Welcome to the Jungle.
- International / English-language: IamExpat Jobs, Together Abroad, Undutchables, XpatJobs, YourDutchJob, Welcome to NL.
- Research / academia / NGO: AcademicTransfer, EURAXESS, Academic Positions, OneWorld, Impactpool, UNjobs, EuroBrussels.
- Recruiters / staffing: Randstad, Hays, Undutchables, Adams Multilingual, Octagon Professionals, Michael Page, Robert Walters, Page Personnel, YoungCapital, Manpower, Adecco.

## Important coverage notes

A board being listed above does not mean it is already queried automatically. Many major portals prohibit automated crawling or have no open vacancy API; they must be connected through an approved API/partner feed or through employers' public ATS endpoints. Adzuna needs credentials. ATS coverage depends on the configured company slugs. Keep each connector's status and returned-job count visible so an empty result is not mistaken for complete market coverage.
