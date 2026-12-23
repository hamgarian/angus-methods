import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from types import SimpleNamespace
from unittest.mock import patch

import duckdb
import angus_methods as cli


class Tests(unittest.TestCase):
    @patch.object(cli, 'fetch')
    def test_nsf(self, fetch):
        fetch.return_value = {'response': {'award': [
            dict(id='a', title='Phase II', fundProgramName='SBIR', estimatedTotalAmt='100'),
            dict(id='b', fundProgramName='sttr Phase 1', fundsObligatedAmt='50'),
            dict(id='c', title='SBIR', fundProgramName='Other')]}}
        report = cli.sbir(SimpleNamespace(keyword='test', limit=1))
        self.assertEqual(report['median'], 75)
        self.assertEqual(report['phases'], {'II': 1, 'I': 1})
        self.assertEqual([r['amount'] for r in report['rows']], [100])

    def test_strip(self):
        self.assertEqual(cli.strip_html('<p>A &amp; B</p><script>x</script> C'), 'A & B C')

    def test_sam(self):
        item = dict(_id='a', isActive=True, isCanceled=False,
                    descriptions=[dict(content='<b>' + 'a'*250 + '</b>')])
        rows = list(cli.sam_rows([item, dict(item, isActive=False), dict(item, isCanceled=True), {}]))
        self.assertEqual([r['description'] for r in rows], ['a'*200])

    @patch.object(cli, 'robots_allows', return_value=True)
    @patch.object(cli, 'fetch')
    def test_shopify(self, fetch, _robots):
        a = '<a href="/collections/all/products/a?variant=2">A</a>'
        b = '<a href="https://example.org/products/b">B</a>'
        fetch.side_effect = [b+b+a, a+b]
        report = cli.shopify(SimpleNamespace(domain='example.org', limit=2))
        self.assertTrue(report['orders_differ'])
        self.assertEqual([r['url'].split('/')[-1] for r in report['rows']], ['b', 'a'])

    def test_certificate(self):
        entries = [('DNS', s) for s in ['example.org', 'A.example.org.', 'a.example.org',
                                        'badexample.org', 'example.org.invalid']]
        self.assertEqual(cli.certificate_names(entries, 'example.org'), ['a.example.org', 'example.org'])

    @patch.object(cli, 'fetch')
    def test_ads_json(self, fetch):
        fetch.return_value = {'response': {'docs': [{'identifier': 'a b'}]}}
        with patch('sys.argv', 'cli ads --from-year 1950 --to-year 1964 --json'.split()), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(), 0)
        self.assertTrue(json.loads(out.getvalue())['rows'][0]['url'].endswith('/a%20b'))

    def test_error(self):
        with patch('sys.argv', ['cli', 'medicaid', '--month', '2024-13']), redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(), 1)
        self.assertIn('YYYY-MM', err.getvalue())

    def test_medicaid(self):
        with tempfile.TemporaryDirectory() as folder, duckdb.connect() as db:
            path = folder + '/data.parquet'
            db.execute("""COPY (
                SELECT i BILLING_PROVIDER_NPI_NUM, 'A' HCPCS_CODE, '2024-12' CLAIM_FROM_MONTH,
                       1 TOTAL_PATIENTS, 2 TOTAL_CLAIM_LINES, 10::DOUBLE TOTAL_PAID
                FROM range(20) t(i)
                UNION ALL VALUES (0,'A','2024-12',1,2,90), (NULL,'A','2024-12',1,2,999),
                                 (1,'A','2024-11',1,2,999), (2,'B','2024-12',1,2,999)
            ) TO ? (FORMAT PARQUET)""", [path])
            rows = cli.medicaid(SimpleNamespace(month='2024-12', limit=30), path)['rows']
            self.assertEqual(len(rows), 22)
            self.assertEqual((rows[0]['npi'], rows[0]['total_paid']), (2, 999))
            self.assertEqual(rows[1]['paid_per_line'], 45)


if __name__ == '__main__':
    unittest.main()
