"""Read-only presentation data. No model, inventory-policy, or database writes."""
from pathlib import Path
import json
import sqlite3
import pandas as pd


class DashboardData:
    def __init__(self, root):
        self.root = root = Path(root)
        self.recommendations = pd.read_csv(root / 'outputs/recommendations.csv', encoding='utf-8-sig').fillna('')
        self.predictions = pd.read_csv(root / 'outputs/holdout_predictions.csv', encoding='utf-8-sig')
        self.metrics = pd.read_csv(root / 'reports/validation_metrics.csv', encoding='utf-8-sig')
        self.quality = pd.read_csv(root / 'reports/data_quality.csv', encoding='utf-8-sig')
        # Preserve compatibility with the original demonstration archive.
        if 'status' not in self.quality.columns and len(self.quality.columns) == 4:
            self.quality.columns = ['check', 'exceptions', 'status', 'details']
        self.simulation = pd.read_csv(root / 'reports/simulation_results.csv', encoding='utf-8-sig')
        self.insights = json.loads((root / 'reports/eda_insights.json').read_text(encoding='utf8'))
        self.selection = json.loads((root / 'reports/model_selection.json').read_text(encoding='utf8'))
        self.selected = self.selection['selected_model']
        self.stores = sorted(self.recommendations.store_id.unique())
        self.products = sorted(self.recommendations.product_id.unique())
        self.as_of = str(self.recommendations['as_of'].iloc[0])
        self.decision_date = str(self.recommendations['decision_date'].iloc[0])
        self.forecast_start = str(self.predictions.date.min())
        self.forecast_end = str(self.predictions.date.max())
        # These are display-only joins and aggregations, not a new forecast.
        catalog_path = root / 'data/raw/products.csv'
        self.categories = {}
        if catalog_path.is_file():
            catalog = pd.read_csv(catalog_path, encoding='utf-8-sig', usecols=['product_id', 'category_he'])
            self.categories = dict(zip(catalog.product_id, catalog.category_he))
        first_week = sorted(self.predictions.date.unique())[:7]
        self.weekly = self.predictions[self.predictions.date.isin(first_week)].groupby(
            ['store_id', 'product_id'])['predicted_units_sold'].sum().to_dict()

    def validate(self, store, product):
        if store and store not in self.stores:
            raise ValueError('Unknown store')
        if product and product not in self.products:
            raise ValueError('Unknown product')

    def inventory(self, store='', product=''):
        self.validate(store, product)
        data = self.recommendations
        if store:
            data = data[data.store_id == store]
        if product:
            data = data[data.product_id == product]
        records = data.to_dict('records')
        for row in records:
            row['category_he'] = self.categories.get(row['product_id'], 'Unspecified')
            row['forecast_7d'] = float(self.weekly.get((row['store_id'], row['product_id']), 0))
        return records

    def forecast(self, store, product):
        self.validate(store, product)
        if not store or not product:
            raise ValueError('Select both a product and a store')
        database = (self.root / 'database/stockwise.db').resolve().as_uri() + '?mode=ro'
        with sqlite3.connect(database, uri=True) as connection:
            history = pd.read_sql_query(
                'SELECT date, units_sold FROM sales WHERE store_id=? AND product_id=? AND date >= ? ORDER BY date',
                connection, params=(store, product, '2026-06-01'))
        prediction = self.predictions[(self.predictions.store_id == store) & (self.predictions.product_id == product)]
        return {'history': history.to_dict('records'),
                'forecast': prediction[['date', 'predicted_units_sold']].to_dict('records'),
                'as_of': self.as_of, 'model': self.selected}

    def meta(self):
        stores = self.recommendations[['store_id', 'city_he']].drop_duplicates().to_dict('records')
        products = self.recommendations[['product_id', 'product_name_he']].drop_duplicates().to_dict('records')
        return {'stores': stores, 'products': products, 'model': self.selected,
                'as_of': self.as_of, 'decision_date': self.decision_date,
                'forecast_start': self.forecast_start, 'forecast_end': self.forecast_end,
                'categories': sorted(set(self.categories.values())),
                'synthetic_data': True, 'authentication': False}

    def performance(self):
        assumptions_path = self.root / 'reports/simulation_assumptions.json'
        assumptions = json.loads(assumptions_path.read_text(encoding='utf8')) if assumptions_path.is_file() else {}
        return {'metrics': self.metrics.to_dict('records'), 'quality': self.quality.to_dict('records'),
                'simulation': self.simulation.to_dict('records'), 'insights': self.insights['insights'],
                'selection': self.selection, 'simulation_assumptions': assumptions}
