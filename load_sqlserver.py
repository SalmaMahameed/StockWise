"""Optional import to the team SQL Server. Use a dedicated empty database."""
import os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/'src'))
from stockwise.data import load_data
from stockwise.database import create_database
url=os.environ.get('STOCKWISE_DATABASE_URL')
if not url or not url.startswith('mssql+pyodbc://'):
 raise SystemExit('Set STOCKWISE_DATABASE_URL to an mssql+pyodbc connection URL for a dedicated empty database. Never store credentials in code.')
try:create_database(load_data(ROOT),ROOT,url=url)
except Exception as e:raise SystemExit(f'Import failed: {type(e).__name__}. Check connectivity, permissions, the driver, and an empty database. Do not publish connection strings or passwords.')
print('Data import completed; review the row-count report.')
