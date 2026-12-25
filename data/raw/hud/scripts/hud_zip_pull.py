"""Per-ZIP HUD type=2 pulls for Q4 of a year (pre-2021). Token from env HUD_TOKEN. Resumable; stops after max_sec."""
import os,sys,json,time,urllib.request,urllib.parse,csv,concurrent.futures as cf
out,lst,max_sec=sys.argv[1],sys.argv[2],int(sys.argv[3]); tok=os.environ["HUD_TOKEN"]; os.makedirs(out,exist_ok=True); t0=time.time()
todo=[(r["zip"],r["year"]) for r in csv.DictReader(open(lst)) if not os.path.exists(f"{out}/{r['zip']}_{r['year']}q4.json")]
def one(zy):
    if time.time()-t0>max_sec: return "skip"
    z,y=zy; u="https://www.huduser.gov/hudapi/public/usps?"+urllib.parse.urlencode(dict(type=2,query=z,year=y,quarter=4))
    for a in range(4):
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={"Authorization":"Bearer "+tok}),timeout=60).read()
            open(f"{out}/{z}_{y}q4.json","wb").write(b); return "ok"
        except urllib.error.HTTPError as e:
            if e.code==404: open(f"{out}/{z}_{y}q4.json","wb").write(e.read() or b'{"error":"404"}'); return "404"
            time.sleep(3*(a+1))
        except Exception: time.sleep(3*(a+1))
    return "fail"
with cf.ThreadPoolExecutor(4) as ex: res=list(ex.map(one,todo))
from collections import Counter; print("todo",len(todo),Counter(res))
