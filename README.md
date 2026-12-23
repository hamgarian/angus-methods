# angus-methods

Read-only research tools for CPython 3.14. No legal advice or automated submissions.

## Install and run

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install duckdb
python3 -m unittest -q

python3 angus_methods.py sbir --keyword restaurant --limit 5
python3 angus_methods.py sam --keyword "toilet paper" --limit 5
python3 angus_methods.py medicaid --month 2024-12 --limit 5
python3 angus_methods.py shopify --domain theme-dawn-demo.myshopify.com --limit 5
python3 angus_methods.py ct --domain peakdesign.com
python3 angus_methods.py ads --from-year 1950 --to-year 1964 --limit 5 --json
```

Five searches require network access. DuckDB may download its httpfs extension on first use. Tests run offline. Add `--json` to any command for an object with rows, a warning and any summary fields. Default output is a table. Errors go to stderr with status 1. Limits default to 10; `ct` prints all names.

## Reading results

* **sbir** filters the first 100 NSF keyword results by program. Statistics cover all matches before limiting. Awards sort by estimated total, falling back to obligated funds. Missing amounts are excluded from dollar statistics.
* **sam** fetches up to 100 recently modified records, keeps active and uncanceled notices, then limits. Fewer than the requested number may remain. Search relevance is fuzzy.
* **medicaid** lists the highest `TOTAL_PAID` rows for one month. It is a shortlist, not a statistical outlier test. Scans can transfer substantial data.
* **shopify** checks robots.txt for both sort URLs first. It compares unique product links on the first page of each sort before limiting. Unknown means at least one page lacked product links.
* **ct** queries Cert Spotter for public certificate names and flags labels containing api, admin, staging, dev, test, internal, beta, corp, vpn, git, jenkins or dashboard. It only lists names.
* **ads** lists catalog metadata for an inclusive year range.

## Sources and legal limits

| Source | What to check |
| --- | --- |
| [NSF awards](https://api.nsf.gov/services/v1/awards.json) and [NSF funding](https://seedfund.nsf.gov/) | Verify current caps and eligibility. SBIR generally requires a US-based, majority US-owned and controlled for-profit small business with at most 500 employees and at least 51% PI employment. Full Phase I proposals require a Project Pitch invitation. |
| [SAM.gov](https://sam.gov/) | Bidders need registration, a UEI, representations and certifications, usually past performance and working capital. No affiliation, bidding or outreach. |
| [HHS Medicaid Parquet](https://stopendataprod.blob.core.windows.net/datasets/medicaid-provider-spending/2026-02-09/dataset/medicaid-provider-spending.parquet) | Aggregates may contain errors. Outliers alone do not establish fraud. False Claims Act cases require counsel, specific evidence and filing under seal. Nothing is reported. |
| [Shopify demo collection](https://theme-dawn-demo.myshopify.com/collections/all?sort_by=best-selling) | Respect robots.txt, terms and rate limits. Display order cannot establish revenue. No fake accounts or order enumeration. |
| [Certificate Transparency](https://certificate.transparency.dev/) and [Cert Spotter](https://sslmate.com/certspotter/) | Public records give no permission to probe or access hosts. This tool only lists names from CT logs. |
| [Internet Archive commercials](https://archive.org/details/classic_tv_commercials) and [US Copyright Office](https://www.copyright.gov/renewal/) | Age alone does not establish public domain status. Check publication, renewal, music rights, trademarks and advertising rules individually. No media download or license. |
