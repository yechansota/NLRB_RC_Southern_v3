"""HUD USPS crosswalk type=2 (zip-county). Token from env HUD_TOKEN (never stored). Usage: hud_pull.py OUTDIR state|zip ..."""
import os,sys,json,time,urllib.request,urllib.parse,datetime
out=sys.argv[1]; mode=sys.argv[2]; tok=os.environ["HUD_TOKEN"]
def get(q,y,qt):
    u="https://www.huduser.gov/hudapi/public/usps?"+urllib.parse.urlencode(dict(type=2,query=q,year=y,quarter=qt))
    for a in range(5):
        try:
            r=urllib.request.urlopen(urllib.request.Request(u,headers={"Authorization":"Bearer "+tok,"Accept":"application/json"}),timeout=120)
            return r.read()
        except Exception as e:
            print("retry",q,y,qt,e,flush=True); time.sleep(5*(a+1))
    raise SystemExit("failed "+q)
log=open(os.path.join(out,"pull_log.csv"),"a")
if mode=="state":
    for y in sys.argv[3].split(","):
        for st in ["AL","GA","NC","SC","TN"]:
            p=os.path.join(out,f"hud_zip_county_{st}_{y}q4.json")
            if os.path.exists(p): continue
            b=get(st,y,4); open(p,"wb").write(b)
            log.write(f"{os.path.basename(p)},{datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')},type=2&query={st}&year={y}&quarter=4\n"); log.flush()
            print(p,len(b),flush=True); time.sleep(1)
