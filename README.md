# Customer 360

A data engineering project that turns raw TV viewing and search logs into a data model, three analytics marts, a Grafana dashboard and a web app.

**[Live website](https://customer360-fe.vercel.app)** · **[Live Grafana dashboard](https://broadkale273.grafana.net/public-dashboards/0e5f0986db9243aea7c981390a255723)** (no login needed) · **[Architecture notes](docs/ARCHITECTURE.md)** (in Vietnamese)

**Stack:** PySpark, pandas, PostgreSQL (Supabase), Grafana Cloud, React, Vercel

[![Grafana dashboard showing total searchers, contracts, category change rate, watch hours by category, top search categories and category transitions](docs/grafana_dashboard.png)](https://broadkale273.grafana.net/public-dashboards/0e5f0986db9243aea7c981390a255723)

## 1. Overview

The project answers three questions:

| Question | Mart | Result |
|---|---|---|
| What do people search for? | M1 `mart_search_top_category` | Animation is the top known category in both search periods |
| What do people watch? | M2 `mart_content_category` | TV channels account for 96.6% of 47.7M watch hours. Films reach 12.5% of contracts but are the most-watched category for only 2.9% |
| Do people's search categories change? | M3 `mart_search_transition` | 66.7% of 3,157 users changed category ([definition](#category-change-rate)) |

The website also has a customer lookup, which joins synthetic customer profiles with search and viewing behaviour.

## 2. Data scope

| Data | Dates | Size |
|---|---|---|
| Search logs, period `T6` | 1–2 June 2022 | 61,995 users |
| Search logs, period `T7` | 1–2 July 2022 | 61,070 users |
| Search logs, both periods combined | 4 days | 118,670 distinct users, of whom 4,395 searched in both periods |
| Viewing logs | 1–7 April 2022 | 1.7M contracts |
| Customer profiles | n/a | 1,000 **synthetic** profiles |

- `T6` and `T7` are internal period codes. Each covers **two days**, not a full month.
- The pairing between search users and viewing contracts is also synthetic.

### Category change rate

A user's category is the category of the keyword they searched for most in that period. The rate only includes users with a known category in **both** periods (3,157 users). `Other` means that the category is unknown, so a move to or from `Other` can't be counted as a change. Including `Other` would give 71.6% of 4,395 users.

## 3. Architecture

```mermaid
flowchart TD
    S["Search logs (Parquet)"] --> ES["etl_log_search.py<br/>PySpark"]
    K["Keyword → category mapping"] --> ES
    K -->|"40,481 keywords"| L
    C["Viewing logs (JSON)"] --> EC["etl_log_content.py<br/>PySpark"]
    EC -->|"1.7M rows"| M["build_marts.py<br/>pandas"]
    ES -->|"118,670 users"| L["load_to_supabase.py"]
    EC -->|"999 contracts with a customer profile"| L
    P["1,000 synthetic profiles"] --> L
    M -->|"M2: 5 rows"| L
    L --> DB[("Supabase PostgreSQL<br/>tables, M1 and M3 views")]
    DB -->|"grafana_reader role"| G["Grafana Cloud"]
    DB -->|"public anon key"| W["React on Vercel"]
```

**Each mart is computed where its full input data is available:**
- **M2 is built locally** because it needs all 1.7M viewing rows. Only the rows for 999 contracts with a customer profile are loaded into Supabase.
- **M1 and M3 are SQL views** because the full search table is in Supabase. They always reflect the latest load.

**Loading is a full refresh in one transaction.** The loader truncates the tables, inserts parent tables before child tables, and commits once. An error rolls everything back. After the commit, it compares the row counts of all six tables with the source data and logs `OK` or `MISMATCH`.

## 4. Data model

| Table or view | One row is | Rows loaded |
|---|---|---|
| `dim_user` | a user who searched | 118,670 |
| `dim_customer` | a synthetic customer profile | 1,000 |
| `dim_keyword_category` | a keyword | 40,481 |
| `fact_search_behavior` | a user, with results for both periods | 118,670 |
| `fact_content_behavior` | a contract with a customer profile | 999 |
| M1 `mart_search_top_category` (view) | a period and category | |
| M2 `mart_content_category` (table) | a category and viewing period | 5 |
| M3 `mart_search_transition` (view) | a pair of categories, `T6` → `T7` | |

**Why are there two dimensions for people?** Only 1,000 of the 118,670 search users have a customer profile. If the search fact referenced `dim_customer`, the other 117,670 users would break the foreign key. `dim_user` contains every searcher, and `dim_customer` references it as a smaller group with profiles. This keeps all search data and still enforces the foreign keys.

**Not every measure can be summed.** A contract can watch several categories, so adding up `n_contracts_watched` counts it more than once (2,117,669 in total). Each contract has exactly one most-watched category, so `n_contracts_most_watch` adds up to 1,709,079, the number of rows in the viewing dataset.

## 5. Data quality

### Bugs found and fixed

| Problem | Impact | Fix |
|---|---|---|
| **NULLs counted as changes.** Users who searched in only one period had a NULL category in the other, so they were labelled `Changed`. | 98.9% of all users were labelled `Changed` | Check for NULL first and label these users `Only_T6` or `Only_T7`. Only users found in both periods are compared. |
| **Leading zeros lost.** pandas read `user_id` as an integer. | 12,788 IDs were changed | Rebuild the data from the source logs and read IDs as strings |
| **Duplicate rows after a join.** One keyword appeared twice in the mapping. | 3 users would have been duplicated | Remove duplicate keywords before the join. The search ETL stops if any `user_id` is still duplicated. |

### Checks
- The search ETL fails on duplicate users, and the mart builder fails if its input contains more than one period.
- The search marts agree with the user table: 61,995 + 61,070 − 4,395 = **118,670**, the number of rows in `dim_user`. Users found in both periods are subtracted once because M1 counts them twice.

### Why not use more search days?

I tested seven days per period before deciding whether to load them:

| | 2 days per period (used) | 7 days per period (tested) |
|---|---|---|
| Users | 118,670 | 339,082 |
| Keywords missing from the mapping | 1 of 40,482 | 58,260 of 95,679 |
| Users in `Other` (`T6` / `T7`) | 14.6% / 14.6% | 28.6% / 31.3% |
| Category change rate, excluding `Other` | 66.7% of 3,157 users | 66.7% of 15,554 users |

**I kept the two-day version.** With seven days, the share of users in `Other` roughly doubled, and the missing keywords could bias comparisons between categories. For example, the two missing keywords with the most users were both about Vietnam U19 football matches, so Sports would be undercounted. The change rate was the same in both versions, but the seven-day result only covers keywords that were already in the mapping.

## 6. Access control

The rules are in [`db/access.sql`](db/access.sql). The password in that file is a placeholder.

| Client | Access |
|---|---|
| **Grafana** (`grafana_reader`) | Has been granted `SELECT` on the three marts only |
| **Website** (public `anon` key) | Can read the synthetic `dim_customer` table and all eight views. The site currently uses four of the views |

- **Row Level Security (RLS) is enabled on all six tables.** There are only two policies, and both are for `SELECT`: `anon` can read `dim_customer`, and `grafana_reader` can read M2. With the public key, the other five tables return no rows.
- **Grants and RLS work together.** A grant gives a role access to a table, while a policy controls which rows it can see. If a table has a grant but no matching policy, queries return zero rows **without an error**. This is why M2 needs its own policy for Grafana.
- **The views run with their owner's permissions**, so they can expose selected data without opening the tables behind them. Most return aggregates. `vw_customer_360` returns individual synthetic profiles with the behaviour records paired to them.
- **RLS on the tables did not protect writes through a view.** A permission review found that `anon` had write privileges on `vw_most_watch`. PostgreSQL can write through this view because it only selects columns from one table. Since the view runs with its owner's permissions, a write through it would have bypassed RLS on M2. I revoked write privileges from `anon` and `authenticated` on all tables and views, and changed the default privileges so that recreating them doesn't restore this access. I then checked the privileges again, and M2 still matched the locally built data.

## 7. How to run

The raw logs and the keyword mapping are not included, so **the pipeline can't be run from this repository alone**. The steps below are for an environment that has those files. The project uses Python 3.14 and Java 17.

**1. Install the dependencies and set the paths**

```bash
python -m venv .venv && source .venv/bin/activate
pip install pyspark==4.1.1 pandas==3.0.2 requests==2.33.1 psycopg2-binary==2.9.12 python-dotenv==1.2.2

cp .env.example .env                       # then set DATABASE_URL; only the loader reads .env
export LOG_SEARCH_PATH=/path/to/log_search
export LOG_CONTENT_PATH=/path/to/log_content
export OUTPUT_PATH="$PWD/data"
export PYSPARK_PYTHON="$(which python)"    # Spark's driver and workers must use the same Python version
```

**2. Build the data**

```bash
KEYWORD_MAPPING_CACHE=data/dim_keyword_category.csv python etl/etl_log_search.py
python etl/etl_log_content.py
python etl/build_marts.py
```

**3. Set up the database in the Supabase SQL Editor**

1. Run `db/schema.sql`. ⚠️ **This drops and recreates all the project's tables.**
2. Run `db/access.sql`. Replace the password placeholder in the editor only, never in the file. Recreating the tables removes their grants and policies, so run this file again each time you run `schema.sql`. Skip `CREATE ROLE` if the role already exists.

**4. Load the data**

```bash
python etl/load_to_supabase.py
```

**5. Run the website.** Create `frontend/.env.local` with `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`, then run:

```bash
cd frontend
npm ci
npm run dev
```

**6. Set up Grafana.** Import [`dashboards/customer360_grafana.json`](dashboards/customer360_grafana.json) and connect it to a PostgreSQL data source that uses `grafana_reader`. With Supabase's session pooler, the username is `grafana_reader.<project-ref>` and the port is 5432.

## 8. Limitations

- **Short search periods:** two days per period are not enough to identify trends. Differences between categories may reflect film releases or sports schedules.
- **Different dates:** the viewing logs are from April, while the search logs are from June and July.
- **Category labels:** about 87% of keyword labels were generated with Claude, and there is no labelled sample to measure their accuracy. `Other` still covers 14.6% of users in each period, and the overlapping `TV Channel` and `Truyền hình` categories have not been merged.
- **Viewing data:** one of the 1,709,079 rows has a blank contract ID. Another issue is that 8,898 contracts have more than 168 viewing hours in seven days, and together they account for 4.1% of all hours. Contracts with several devices could explain this, but I haven't confirmed it. These rows have not been removed.
- **Reproducibility:** the AI-generated labels can't be recreated exactly, so the pipeline reuses a saved mapping.
- **Operations:** the pipeline is run manually. It has data checks, but no scheduler or automated tests yet.

## Project structure

```
customer360/
├── etl/           PySpark ETL, keyword mapping, mart builder and loader
├── db/            Database schema, views and access rules
├── dashboards/    Grafana dashboard as JSON
├── data/          Synthetic profiles (generated data is not tracked in Git)
├── docs/          Architecture notes and dashboard screenshot
└── frontend/      React website, deployed on Vercel
```
