"""Bounded pilot transport. Fail closed unless provider explicitly confirms free model."""
import os,json,urllib.request,urllib.error
from pathlib import Path
from render_pilot import validate
P=Path(__file__).resolve().parent
BASE="https://developer.amd.com.cn/radeon/api/v1"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def main():
    report={"calls":0,"accepted":0,"status":"blocked"}
    output=[]
    try:
        key=os.environ.get("AMD_API_KEY")
        if not key: report["reason"]="missing secret"; return
        opener=urllib.request.build_opener(NoRedirect())
        def request(path,payload=None):
            req=urllib.request.Request(BASE+path,data=None if payload is None else json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
            with opener.open(req,timeout=45) as r:
                return json.loads(r.read(1048576))
        models=request("/models")
        candidates=[m for m in models.get("data",[]) if isinstance(m,dict) and "hy4-flash" in str(m.get("id","")).lower() and m.get("free") is True]
        if not candidates: report["reason"]="no explicitly free Hy4-flash model"; return
        # A free flag alone is not a verified no-overage entitlement.
        report["reason"]="provider no-overage entitlement not verified"
        return
    except (urllib.error.HTTPError,urllib.error.URLError,ValueError,TimeoutError) as e:
        report["reason"]=type(e).__name__
        if isinstance(e,urllib.error.HTTPError): report["http_status"]=e.code
    finally:
        (P/"api_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(json.dumps(report))
if __name__=="__main__": main()
