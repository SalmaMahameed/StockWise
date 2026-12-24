"""Dataset-independent tests for submission evidence checks (standard library only)."""
import importlib.util
from pathlib import Path
import unittest

FILE = Path(__file__).resolve().parents[1] / 'tools/submission_audit.py'
spec = importlib.util.spec_from_file_location('submission_audit', FILE)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class SubmissionAuditTests(unittest.TestCase):
    def fixture(self):
        return [{'fold': '3', 'model': 'lightgbm', 'product_id': 'P001', 'store_id': 'S001',
                 'actual': '10', 'prediction': '12'},
                {'fold': '3', 'model': 'lightgbm', 'product_id': 'P001', 'store_id': 'S001',
                 'actual': '20', 'prediction': '17'}]
    def test_aggregate_uses_volume_weighted_wape(self):
        totals = audit.aggregate(self.fixture(), {})
        audit.verify_metrics([{'fold':'3','model':'lightgbm','MAE':'2.5','Bias':'-0.5','WAPE':str(100*5/30),'n':'2'}], totals)
    def test_wrong_metric_is_rejected(self):
        with self.assertRaises(ValueError):
            audit.verify_metrics([{'fold':'3','model':'lightgbm','MAE':'0','Bias':'-0.5','WAPE':'0','n':'2'}], audit.aggregate(self.fixture(), {}))
    def test_non_finite_is_rejected(self):
        for value in ['NaN','inf','-inf']:
            with self.assertRaises(ValueError): audit.finite(value)
    def test_missing_group_is_rejected(self):
        with self.assertRaises(ValueError): audit.verify_metrics([], audit.aggregate(self.fixture(), {}))
    def test_category_comes_from_source_catalog(self):
        totals = audit.aggregate(self.fixture(), {'P001':{'category_he':'Source category'}}, 'category_he')
        self.assertEqual(set(totals), {('3','lightgbm','Source category')})
    def test_zero_volume_wape_is_not_zero(self):
        totals = {('3','lightgbm'):[1,1.0,1.0,0.0]}
        row={'fold':'3','model':'lightgbm','MAE':'1','Bias':'1','WAPE':'','n':'1'}
        audit.verify_metrics([row], totals)
        with self.assertRaises(ValueError): audit.verify_metrics([{**row,'WAPE':'0'}], totals)
    def test_empty_holdout_is_rejected(self):
        with self.assertRaises(ValueError): audit.verify_holdout([], [])

if __name__ == '__main__':
    unittest.main()
