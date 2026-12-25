import json,re,html,time,urllib.request,sys,os
d=sys.argv[1]; j=json.load(open(f"{d}/ga_ajax.json")); os.makedirs(f"{d}/entries",exist_ok=True)
for r in j["data"]:
    c0=r["0"] if isinstance(r,dict) else r[0]; url=re.search(r'href="([^"]+)"',c0).group(1); eid=url.rstrip("/").split("/")[-1]
    p=f"{d}/entries/{eid}.html"
    if os.path.exists(p): continue
    for a in range(4):
        try: open(p,"wb").write(urllib.request.urlopen(url,timeout=60).read()); break
        except Exception as e: print("retry",eid,e,flush=True); time.sleep(5*(a+1))
    time.sleep(1)
print("done",len(os.listdir(f"{d}/entries")))
