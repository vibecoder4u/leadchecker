import json,tempfile,threading,unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from leadchecker import server
class AuthTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();server.DB_PATH=Path(self.tmp.name)/"test.db";server.connect().close();self.cookies={}
  self.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler);self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start();self.base="http://127.0.0.1:"+str(self.http.server_port)
 def tearDown(self):self.http.shutdown();self.http.server_close();self.thread.join();self.tmp.cleanup()
 def req(self,m,p,x=None,csrf=None):
  data=None if x is None else json.dumps(x).encode();h={}
  if data is not None:h["Content-Type"]="application/json"
  if self.cookies:h["Cookie"]="; ".join(k+"="+v for k,v in self.cookies.items())
  if csrf:h["X-CSRF-Token"]=csrf
  try:
   with urlopen(Request(self.base+p,data=data,headers=h,method=m)) as r:
    c=r.headers.get("Set-Cookie","")
    if c.startswith("lc_session="):self.cookies["lc_session"]=c.split(";",1)[0].split("=",1)[1]
    return r.status,json.loads(r.read())
  except HTTPError as e:return e.code,json.loads(e.read())
 def reg(self,email):return self.req("POST","/api/register",{"email":email,"password":"long-password-test-123","workspace_name":email+" workspace","industry":"gym"})
 def test_anonymous_blocked(self):self.assertEqual(self.req("GET","/api/leads")[0],401)
 def test_register_me_and_csrf(self):
  n,x=self.reg("a@example.com");self.assertEqual(n,201);self.assertEqual(self.req("GET","/api/me")[1]["user"]["email"],"a@example.com")
  self.assertEqual(self.req("POST","/api/leads",{"industry":"gym","full_name":"Test"})[0],403)
  self.assertEqual(self.req("POST","/api/leads",{"industry":"gym","full_name":"Test"},x["csrf_token"])[0],201)
 def test_workspace_isolation(self):
  _,x=self.reg("a@example.com");self.req("POST","/api/leads",{"industry":"gym","full_name":"Private"},x["csrf_token"])
  self.cookies={};self.reg("b@example.com");self.assertEqual(self.req("GET","/api/leads?industry=gym")[1]["leads"],[])
 def test_duplicate_and_login(self):
  self.reg("a@example.com");self.cookies={};self.assertEqual(self.reg("a@example.com")[0],409)
  self.assertEqual(self.req("POST","/api/login",{"email":"a@example.com","password":"incorrect-password"})[0],401)
  self.assertEqual(self.req("POST","/api/login",{"email":"a@example.com","password":"long-password-test-123"})[0],200)
if __name__=="__main__":unittest.main()
