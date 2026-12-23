"""Read-only public research tools."""
import argparse
from collections import Counter
from html.parser import HTMLParser
import json
from math import isfinite
import re
from statistics import median
import sys
import textwrap
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

PARQUET = ("https://stopendataprod.blob.core.windows.net/datasets/"
           "medicaid-provider-spending/2026-02-09/dataset/medicaid-provider-spending.parquet")
WARNINGS = {
    "sbir": "NSF SBIR requires a US-based for-profit small business, majority US ownership "
            "and control, at most 500 employees and at least 51% PI employment by the company. "
            "Verify current limits (Phase I $305,000, Phase II $1,250,000, combined package "
            "described as about $2 million). A full Phase I proposal requires a Project Pitch "
            "invitation. Nothing is submitted.",
    "sam": "Bidding requires SAM.gov registration, a UEI, representations and certifications, "
           "usually past performance and working capital. Unaffiliated with SAM.gov. "
           "No registration, bids or contact.",
    "medicaid": "Aggregated data may contain errors. Outliers are not evidence of fraud. "
                "False Claims Act relators may receive 15-25% of recovery with US intervention "
                "or 25-30% if declined. A case requires counsel, specific evidence and filing "
                "under seal. No filing, reporting or contact.",
    "shopify": "Respect robots.txt, store terms and rate limits. Stores may disable product JSON. "
               "No order-ID enumeration. Display order does not establish sales volume.",
    "ct": "CT logs are public. Do not probe, brute-force or access hosts without authorization.",
    "ads": "Pre-1964 US works are not automatically public domain. Check each work and "
           "renewals for 1929-1963 publications. Music rights, trademarks and false-advertising "
           "rules may apply. No license, download or editing.",
}


def fetch(url, html=False, **params):
    req = Request(url + '?' + urlencode(params, doseq=True),
                  headers={'User-Agent': 'angus-methods/1.0'})
    with urlopen(req, timeout=45) as response:
        if html:
            return response.read().decode(response.headers.get_content_charset() or 'utf-8',
                                          errors='replace')
        return json.load(response)


def fetch_text(url):
    req = Request(url, headers={'User-Agent': 'angus-methods/1.0'})
    with urlopen(req, timeout=45) as response:
        return response.read().decode(response.headers.get_content_charset() or 'utf-8',
                                     errors='replace')


def robots_allows(host, path):
    try:
        lines = fetch_text(f'https://{host}/robots.txt').splitlines()
    except Exception:
        return True
    star, rules = False, []
    for raw in lines:
        line = raw.split('#', 1)[0].strip()
        if ':' not in line:
            continue
        key, value = (part.strip() for part in line.split(':', 1))
        key, value = key.lower(), value.lower()
        if key == 'user-agent':
            star = value == '*'
        elif star and key in ('allow', 'disallow') and value:
            rules.append((key == 'allow', value))
    for allow, pattern in rules:
        regex = re.escape(pattern).replace(r'\*', '.*')
        regex = regex[:-2] + '$' if pattern.endswith('$') else regex
        if re.match(regex, path):
            return allow
    return True


def amount(award):
    for key in ('estimatedTotalAmt', 'fundsObligatedAmt'):
        try:
            value = float(str(award.get(key)).replace(',', '').replace('$', ''))
            if isfinite(value):
                return value
        except ValueError:
            continue
    return None


def nsf_rows(awards):
    for a in awards:
        program = str(a.get('fundProgramName') or '')
        if not re.search('SBIR|STTR', program, re.I):
            continue
        phase = re.search(r'\bphase\s*([123]|III|II|I)\b', program + ' ' + str(a.get('title')), re.I)
        label = phase[1].upper() if phase else 'Unknown'
        yield dict(title=a.get('title'), awardee=a.get('awardeeName'),
                   phase={'1': 'I', '2': 'II', '3': 'III'}.get(label, label),
                   amount=amount(a), date=a.get('startDate'),
                   location=', '.join(filter(None, [a.get('awardeeCity'), a.get('awardeeStateCode')])),
                   url=f"https://www.nsf.gov/awardsearch/showAward?AWD_ID={a['id']}")


def sbir(args):
    data = fetch('https://api.nsf.gov/services/v1/awards.json', keyword=args.keyword, rpp=100)
    rows = list(nsf_rows(data['response'].get('award') or []))
    amounts = [r['amount'] for r in rows if r['amount'] is not None]
    rows.sort(key=lambda r: (r['amount'] is not None, r['amount']), reverse=True)
    return dict(count=len(rows), median=median(amounts) if amounts else None,
                max=max(amounts, default=None), phases=dict(Counter(r['phase'] for r in rows)),
                rows=rows[:args.limit])


class Page(HTMLParser):
    def __init__(self, domain=None):
        super().__init__()
        self.domain = domain
        self.handles = {}
        self.parts = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden = True
        if tag == 'a' and self.domain:
            link = urlsplit(dict(attrs).get('href') or '')
            if link.scheme not in ('', 'https', 'http') or (link.netloc and link.hostname != self.domain):
                return
            match = re.search(r'/products/([\w%-]+)/?$', link.path)
            if match:
                self.handles[match[1]] = None

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def strip_html(content):
    page = Page()
    page.feed(content or '')
    page.close()
    return ' '.join(' '.join(page.parts).split())


def sam_rows(results):
    for item in results:
        if item.get('isActive') is not True or item.get('isCanceled') is not False:
            continue
        desc = (item.get('descriptions') or [{}])[0] or {}
        aside = (item.get('solicitation') or {}).get('setAside') or {}
        yield dict(title=item.get('title'), number=item.get('solicitationNumber'),
                   type=(item.get('type') or {}).get('value'), set_aside=aside.get('value'),
                   response_date=item.get('responseDate'),
                   url=f"https://sam.gov/opp/{item['_id']}/view",
                   description=strip_html(desc.get('content'))[:200])


def sam(args):
    data = fetch('https://sam.gov/api/prod/sgs/v1/search/', index='opp', q=args.keyword,
                 page=0, size=100, sort='-modifiedDate')
    return dict(rows=list(sam_rows(data['_embedded']['results']))[:args.limit])


def medicaid(args, source=PARQUET):
    import duckdb
    with duckdb.connect() as db:
        result = db.execute("""
            SELECT BILLING_PROVIDER_NPI_NUM AS npi, HCPCS_CODE AS hcpcs,
                   CLAIM_FROM_MONTH AS mon, TOTAL_PATIENTS AS patients,
                   TOTAL_CLAIM_LINES AS claim_lines, TOTAL_PAID AS total_paid
            FROM read_parquet(?)
            WHERE CLAIM_FROM_MONTH = ? AND BILLING_PROVIDER_NPI_NUM IS NOT NULL
            ORDER BY TOTAL_PAID DESC LIMIT ?
        """, [source, args.month, args.limit])
        keys = [d[0] for d in result.description]
        rows = [dict(zip(keys, row)) for row in result.fetchall()]
        for row in rows:
            lines = row['claim_lines']
            row['paid_per_line'] = row['total_paid'] / lines if lines else None
        return dict(month=args.month, rows=rows)


def domain(value):
    name = value.lower().rstrip('.')
    if len(name) > 253 or '.' not in name or not all(
            re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part)
            for part in name.split('.')) or not name.split('.')[-1].isalpha():
        raise ValueError('expected a public domain name')
    return name


def shopify(args):
    base = 'https://' + args.domain
    for sort in ('best-selling', 'title-ascending'):
        if not robots_allows(args.domain, f'/collections/all?sort_by={sort}'):
            raise ValueError(f'robots.txt disallows sort_by={sort} on {args.domain}')

    def order(sort):
        page = Page(args.domain)
        page.feed(fetch(base + '/collections/all', html=True, sort_by=sort))
        page.close()
        return list(page.handles)

    best, alpha = order('best-selling'), order('title-ascending')
    return dict(orders_differ=best != alpha if best and alpha else None,
                rows=[dict(rank=i, url=base + '/products/' + handle)
                      for i, handle in enumerate(best[:args.limit], 1)])


def certificate_names(entries, host):
    names = {value.lower().rstrip('.') for kind, value in entries if kind == 'DNS'}
    return sorted(name for name in names if name == host or name.endswith('.' + host))


SENSITIVE = ('api', 'admin', 'staging', 'stage', 'dev', 'test', 'internal',
             'beta', 'corp', 'vpn', 'git', 'jenkins', 'dashboard')


def ct(args):
    data = fetch('https://api.certspotter.com/v1/issuances', domain=args.domain,
                 include_subdomains='true', expand='dns_names')
    names = sorted({name.lower().rstrip('.') for item in data
                    for name in item.get('dns_names', [])
                    if name.lower().rstrip('.') == args.domain
                    or name.lower().rstrip('.').endswith('.' + args.domain)})
    flagged = [name for name in names if any(tok in name.split('.')[0] for tok in SENSITIVE)]
    return dict(count=len(names), flagged=', '.join(flagged) or 'none',
                rows=[dict(name=name, flagged=name in flagged) for name in names])


def ads(args):
    if not 1000 <= args.from_year <= args.to_year <= 9999:
        raise ValueError('expected ascending four-digit years')
    data = fetch('https://archive.org/advancedsearch.php',
                 q=f'collection:classic_tv_commercials AND year:[{args.from_year} TO {args.to_year}]',
                 rows=args.limit, output='json', **{'fl[]': ['identifier', 'title', 'year']})
    return dict(rows=[dict(identifier=d['identifier'], title=d.get('title'), year=d.get('year'),
                           url='https://archive.org/details/' + quote(d['identifier'], safe=''))
                      for d in data['response']['docs']])


def table(report):
    for key, value in report.items():
        if key not in ('rows', 'warning'):
            print(key, '=', value if value is not None else 'unknown')
    rows = report['rows']
    if rows:
        keys = list(rows[0])
        cells = [keys]
        for row in rows:
            line = []
            for key in keys:
                value = row[key]
                if isinstance(value, float):
                    value = f'{value:,.2f}'
                line.append(' '.join(str(value).split()) if value is not None else '-')
            cells.append(line)
        widths = [min(42 if k != 'url' else 85, max(map(len, col)))
                  for k, col in zip(keys, zip(*cells))]
        for line in cells:
            chunks = [textwrap.wrap(v, w) or [''] for v, w in zip(line, widths)]
            for i in range(max(map(len, chunks))):
                print('  '.join((c[i] if i < len(c) else '').ljust(w)
                                for c, w in zip(chunks, widths)).rstrip())
            if line is keys:
                print('  '.join('-' * w for w in widths))
    else:
        print('No matching rows.')
    print(report['warning'])


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main():
    parser = Parser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for func in (sbir, sam, medicaid, shopify, ct, ads):
        sub = commands.add_parser(func.__name__)
        sub.set_defaults(run=func)
        sub.add_argument('--json', action='store_true')
        if func != ct:
            sub.add_argument('--limit', type=int, default=10)
        if func in (sbir, sam):
            sub.add_argument('--keyword', required=True)
        elif func in (shopify, ct):
            sub.add_argument('--domain', required=True, type=domain)
        elif func == medicaid:
            sub.add_argument('--month', required=True)
        else:
            sub.add_argument('--from-year', required=True, type=int)
            sub.add_argument('--to-year', required=True, type=int)
    try:
        args = parser.parse_args()
        if getattr(args, 'limit', 1) < 1:
            raise ValueError('limit must be positive')
        if args.run == medicaid and not re.fullmatch(r'[0-9]{4}-(0[1-9]|1[0-2])', args.month):
            raise ValueError('expected month YYYY-MM')
        report = args.run(args)
        report['warning'] = 'Research only. No legal advice. ' + WARNINGS[args.run.__name__]
        if args.json:
            print(json.dumps(report, allow_nan=False))
        else:
            table(report)
    except Exception as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
