# Brief: angus-methods

Build a small Python CLI that turns 4 of Angus Sewell's "crazy" methods into working, legal, public-data tools. Repo: `/root/projects/angus-methods`.

## Constraints

- Python 3.14, stdlib only plus `duckdb` (already installed in the active venv).
- One file: `angus_methods.py`. Tests in `test_angus_methods.py` using `unittest`.
- No fake accounts, no order-ID enumeration, no unauthorized access, no spam, no auto-filing.
- No em dashes anywhere.
- Output must be readable as a table plus `--json` option.
- Do not invent data. Every command must hit a live public API or parse a live public page.
- Add short legal/eligibility warnings in output and README. The tools are research aids, not legal advice.

## Subcommands

### 1. `sbir --keyword TEXT [--limit N] [--json]`

Purpose: "Vibe-code the Treasury" is actually NSF SBIR/STTR, not Treasury. Find similar funded startups and grant amounts.

API:
`https://api.nsf.gov/services/v1/awards.json?keyword=<encoded>&rpp=100`

Response shape: `{"response":{"award":[...]}}`. Each award has `id`, `title`, `awardeeName`, `fundProgramName`, `startDate`, `estimatedTotalAmt`, `fundsObligatedAmt`, `awardeeCity`, `awardeeStateCode`, `abstractText`, `agency`, `program`.

Filter: keep only awards whose `fundProgramName` contains `SBIR` or `STTR`. Compute count, median, max, phase counts. Print top N awards with title, awardee, phase, amount, date, city/state, NSF URL (`https://www.nsf.gov/awardsearch/showAward?AWD_ID=<id>`).

Tested live: `keyword=restaurant` returned 7 SBIR/STTR awards in top 100. `keyword=robot` returned 3. `keyword=food waste` returned 1. Use `restaurant` for the smoke test.

Warning: NSF SBIR requires a U.S.-located for-profit small business, majority U.S.-owned/controlled, 500 or fewer employees, and a PI employed at least 51% by the company. Phase I max $305,000; Phase II max $1,250,000; NSF calls the combined package "about $2 million". A Project Pitch invitation is required before a full Phase I proposal. The tool does not submit anything.

### 2. `sam --keyword TEXT [--limit N] [--json]`

Purpose: "Vibe-code the Pentagon" is public federal contract opportunity search, not a hack.

API:
`https://sam.gov/api/prod/sgs/v1/search/?index=opp&q=<encoded>&page=0&size=<N>&sort=-modifiedDate`

Response shape: `{"_embedded":{"results":[...]}}`. Each result has `_id`, `title`, `solicitationNumber`, `type.value`, `isActive`, `isCanceled`, `publishDate`, `responseDate`, `organizationHierarchy` (nested; inspect live), `solicitation.setAside.value`, `descriptions[0].content` (HTML).

Filter: keep `isActive == true` and `isCanceled == false`. Print title, solicitation number, type, set-aside, response date, and link `https://sam.gov/opp/<_id>/view`. Also print the first 200 chars of description with HTML stripped.

Tested live: `q=toilet paper` with `sort=-modifiedDate` returned active opportunities such as `ERDC-CERL Pest Control Services` and `USS BATAAN (LHD-5) Emergency Feed and Transfer Pump Parts`.

Warning: bidding requires SAM.gov registration, UEI, representations and certifications, and usually past performance and working capital. The tool does not register, bid, or contact anyone. It is not affiliated with SAM.gov.

### 3. `medicaid --month YYYY-MM [--limit N] [--json]`

Purpose: "Bounty hunter fraud" starts from the public HHS Medicaid Provider Spending dataset. It finds outliers only. An outlier is not proof of fraud.

Data:
`https://stopendataprod.blob.core.windows.net/datasets/medicaid-provider-spending/2026-02-09/dataset/medicaid-provider-spending.parquet`

Schema: `BILLING_PROVIDER_NPI_NUM`, `SERVICING_PROVIDER_NPI_NUM`, `HCPCS_CODE`, `CLAIM_FROM_MONTH`, `TOTAL_PATIENTS`, `TOTAL_CLAIM_LINES`, `TOTAL_PAID` (DOUBLE).

Use DuckDB `read_parquet(?)` with the URL. Query one month at a time. For each HCPCS code with at least 20 providers, compute median `TOTAL_PAID`, then rank providers by `TOTAL_PAID / median`. Exclude null billing NPI. Return top N with NPI, HCPCS, patients, claim lines, total paid, median, ratio. Print warning that data is aggregated, may contain errors, and is not evidence.

Tested live: `month=2024-12` scans in about 11-13 seconds. Top rows with non-null billing NPI include `1376609297 / T1019 / 23675 patients / 231138 lines / 25343138.59`.

Warning: qui tam relators can receive 15-25% of a recovery if the U.S. intervenes and 25-30% if it declines, under the False Claims Act. A case needs a lawyer, specific evidence, and is filed under seal. Public outliers alone are not enough. The tool does not file, report, or contact anyone.

### 4. `shopify --domain DOMAIN [--limit N] [--json]`

Purpose: public competitor merchandising signal. Fetch the public best-selling collection page and list product handles in order. Do not use fake accounts or order numbers.

URL:
`https://<domain>/collections/all?sort_by=best-selling`

Parse the HTML for product links matching `/products/<handle>`. Keep first occurrence, limit N. Print rank and product URL. Compare with `sort_by=title-ascending` and print whether the orders differ (sanity check that the sort parameter changes the page).

Tested live: `theme-dawn-demo.myshopify.com` returned different order for `best-selling` vs `title-ascending`.

Warning: public page, but respect robots.txt and the store's terms. Do not hammer. Some stores rate-limit or disable product JSON. No order-ID enumeration.

### 5. `ct --domain DOMAIN [--json]`

Purpose: public certificate transparency subdomain discovery.

API:
`https://api.certspotter.com/v1/issuances?domain=<domain>&include_subdomains=true&expand=dns_names`

Parse `dns_names` from every cert. Deduplicate, filter to names ending in the domain. Flag names containing: `api`, `admin`, `staging`, `stage`, `dev`, `test`, `internal`, `beta`, `corp`, `vpn`, `git`, `jenkins`, `dashboard`. Print all names and a "flagged" section.

Tested live: `peakdesign.com` returned 23 names including `pd-internal-tools.peakdesign.com`.

Warning: CT logs are public. Do not probe, brute-force, or access discovered hosts without authorization. This tool only lists names.

### 6. `ads --from-year 1950 --to-year 1964 [--limit N] [--json]`

Purpose: find old TV commercials on Internet Archive. This is a research list, not a license.

API:
`https://archive.org/advancedsearch.php?q=collection:classic_tv_commercials AND year:[<from> TO <to>]&fl[]=identifier&fl[]=title&fl[]=year&rows=<N>&output=json`

Print identifier, title, year, and `https://archive.org/details/<identifier>`.

Warning: pre-1964 U.S. works are not automatically public domain. Works published 1929-1963 needed renewal; many were not renewed, but each work must be checked. Music, trademarks, and false-advertising rules can still apply. This tool does not download or edit ads.

## Output

- Default: plain text table.
- `--json`: machine-readable JSON only.
- Errors: print to stderr, exit 1. No stack traces.

## Tests

- Offline parser tests for NSF filter, SAM filter, Shopify HTML parser, CT name filter, HTML strip.
- `python3 -m unittest -q` must pass.
- README with install, usage examples, legality table, and official source links.

## Done when

- All 6 subcommands run live.
- `python3 -m unittest -q` passes.
- `python3 angus_methods.py sbir --keyword restaurant --limit 5` works.
- `python3 angus_methods.py sam --keyword "toilet paper" --limit 5` works.
- `python3 angus_methods.py medicaid --month 2024-12 --limit 5` works.
- `python3 angus_methods.py shopify --domain theme-dawn-demo.myshopify.com --limit 5` works.
- `python3 angus_methods.py ct --domain peakdesign.com` works.
- `python3 angus_methods.py ads --from-year 1950 --to-year 1964 --limit 5` works.
