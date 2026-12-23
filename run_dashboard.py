"""Run: python run_dashboard.py ; open http://127.0.0.1:8765 in a browser"""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse,parse_qs
import argparse,json,sys,csv,io
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from stockwise.webdata import DashboardData

def create_server(port=8765,root=ROOT):
 data=DashboardData(root)
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,format,*args):pass
  def send(self,status,payload,typ='application/json; charset=utf-8'):
   if isinstance(payload,(dict,list)):payload=json.dumps(payload,ensure_ascii=False,allow_nan=False).encode('utf8')
   if isinstance(payload,str):payload=payload.encode('utf8')
   self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(payload)));self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(payload)
  def do_GET(self):
   u=urlparse(self.path);q=parse_qs(u.query);store=q.get('store',[''])[0];product=q.get('product',[''])[0]
   try:
    if u.path=='/':return self.send(200,(root/'web/index.html').read_bytes(),'text/html; charset=utf-8')
    if u.path=='/api/meta':return self.send(200,data.meta())
    if u.path=='/api/inventory':return self.send(200,data.inventory(store,product))
    if u.path=='/api/forecast':return self.send(200,data.forecast(store,product))
    if u.path=='/api/performance':return self.send(200,data.performance())
    if u.path=='/api/export':
     rows=data.inventory(store,product);fields=['store_id','product_id','recommended_units','recommended_order_date','expected_arrival_date','reason_he','warnings_he']
     buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
     return self.send(200,('\ufeff'+buf.getvalue()).encode('utf8'),'text/csv; charset=utf-8')
    return self.send(404,{'error':'The requested page does not exist'})
   except ValueError as e:return self.send(400,{'error':str(e)})
   except Exception:return self.send(500,{'error':'Unable to read demonstration data. Check that the pipeline completed successfully.'})
 return ThreadingHTTPServer(('127.0.0.1',port),Handler)
if __name__=='__main__':
 p=argparse.ArgumentParser(description='Local StockWise inventory dashboard');p.add_argument('--port',type=int,default=8765);args=p.parse_args()
 try:
  server=create_server(args.port);print(f'Dashboard available at http://127.0.0.1:{server.server_port} ; stop with Ctrl+C',flush=True);server.serve_forever()
 except KeyboardInterrupt:print('Dashboard stopped')
 except (FileNotFoundError,OSError) as e:raise SystemExit(f'Startup error: {e}. Check that the output files and database exist.')
