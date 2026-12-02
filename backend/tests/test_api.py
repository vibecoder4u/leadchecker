import json,tempfile,threading,unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from leadchecker import server
class ApiTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();server.DB_PATH=Path(self.tmp.name)/"test.sqlite3";server.connect().close()
  self.httpd=ThreadingHTTPServer(("127.0.0.1",0),server.Handler);self.thread=threading.Thread(target=self.httpd.serve_forever,daemon=True);self.thread.start();self.base=f"http://127.0.0.1:{self.httpd.server_port}";self.cookie="";self.csrf=""
  status,data=self.raw("POST","/api/register",{"email":"api@example.com","password":"api-test-password-123","workspace_name":"API Test","industry":"gym"})
  self.assertEqual(status,201);self.csrf=data["csrf_token"]
 def tearDown(self):self.httpd.shutdown();self.httpd.server_close();self.thread.join(timeout=2);self.tmp.cleanup()
 def raw(self,method,path,payload=None):
  data=None if payload is None else json.dumps(payload).encode();headers={}
  if data is not None:headers["Content-Type"]="application/json"
  if self.cookie:headers["Cookie"]=self.cookie
  req=Request(self.base+path,data=data,headers=headers,method=method)
  try:
   with urlopen(req) as r:
    c=r.headers.get("Set-Cookie","")
    if c.startswith("lc_session="):self.cookie=c.split(";",1)[0]
    return r.status,json.loads(r.read())
  except HTTPError as e:return e.code,json.loads(e.read())
 def get(self,path):return self.raw("GET",path)
 def post(self,path,payload):
  data=json.dumps(payload).encode();req=Request(self.base+path,data=data,headers={"Content-Type":"application/json","Cookie":self.cookie,"X-CSRF-Token":self.csrf})
  with urlopen(req) as r:return r.status,json.loads(r.read())
 def test_health_and_industries(self):
  self.assertTrue(self.get("/api/health")[1]["ok"]);self.assertEqual(len(self.get("/api/industries")[1]["industries"]),8)
 def test_create_and_list_lead_persists(self):
  status,created=self.post("/api/leads",{"industry":"gym","full_name":"Test Member","phone":"+919876543210","need":"membership","consent_status":"unknown"})
  self.assertEqual(status,201);self.assertEqual(created["lead"]["score"],35)
  listed=self.get("/api/leads?industry=gym")[1]["leads"];self.assertEqual(len(listed),1);self.assertEqual(listed[0]["name"],"Test Member");self.assertEqual(listed[0]["consent_status"],"unknown")
 def test_csv_import_and_analytics(self):
  status,result=self.post("/api/import",{"industry":"salon","csv_text":"full_name,phone,source,need,consent_status\nAnaya,+919876543210,website,haircut,granted\n"})
  self.assertEqual(status,200);self.assertEqual(result["imported"],1);self.assertEqual(self.get("/api/analytics?industry=salon")[1]["analysis"]["total_leads"],1)
 def test_invalid_lead_is_rejected(self):
  status,_=self.raw("POST","/api/leads",{"industry":"gym","full_name":""});self.assertEqual(status,403) # write without CSRF is denied before validation
  req=Request(self.base+"/api/leads",data=b'{"industry":"gym","full_name":""}',headers={"Content-Type":"application/json","Cookie":self.cookie,"X-CSRF-Token":self.csrf})
  with self.assertRaises(HTTPError) as e:urlopen(req)
  self.assertEqual(e.exception.code,400)
 def test_industry_data_is_isolated(self):
  self.post("/api/leads",{"industry":"gym","full_name":"Gym lead"});self.assertEqual(self.get("/api/leads?industry=salon")[1]["leads"],[])
if __name__=="__main__":unittest.main()
