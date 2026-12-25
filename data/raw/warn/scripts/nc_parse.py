import pdfplumber,re,sys,pandas as pd
d=sys.argv[1]; out=[]; tot={}
for y in range(2014,2026):
    with pdfplumber.open(f"{d}/nc_{y}.pdf") as p:
        if y<=2017:
            txt="\n".join(pg.extract_text() or "" for pg in p.pages)
            for ln in txt.split("\n"):
                m=re.match(r"^(\d{1,2}/\d{1,3}/\d{3,4})\s+(\S+)\s+(.+?)\s+([\d,]+(?:/[\d,]+)*)\s+((?:Layoff|Closure|Temporary|Permanent).*)$",ln)
                if m:
                    out.append(dict(year_file=y,county=None,warn_no=None,notice_date=m[1],received_date=None,effective_date=m[2],company_city=m[3],affected=sum(int(x.replace(",","")) for x in m[4].split("/")),type=m[5]))
                elif re.search(r"\d{1,2}/\d{1,2}/\d{4}",ln[:12]): out.append(dict(year_file=y,unparsed=ln))
            tl=[l for l in txt.split("\n") if re.search(r"total",l,re.I)]
            tot[y]=tl[-3:]
        else:
            rows=[]
            for pg in p.pages:
                for tb in pg.extract_tables(): rows+=tb
            hdr=None
            for r in rows:
                c=[(x or "").replace("\n"," ").strip() for x in r]
                if any(x in("County/Parish","County") for x in c): hdr=c; continue
                if hdr is None: continue
                rec=dict(zip(hdr,c))
                wn=rec.get("WARN No.") or rec.get("Warn Number") or ""
                if re.fullmatch(r"\d{8,9}",wn):
                    g=lambda *ks: next((rec[k] for k in rec if any(k.startswith(x) for x in ks)),None)
                    out.append(dict(year_file=y,county=rec.get("County/Parish") or rec.get("County"),warn_no=wn,
                        notice_date=g("Notice Date","Date of Notice"),received_date=g("Received Date","Date Received"),
                        effective_date=g("Effective Date"),company_city=g("Company","WARN Notice: WARN Notice"),
                        affected=int(g("No. Of Employees","Number affected").replace(",","")),type=(g("Layoff/","WARN notice type") or "")+" "+(g("Type of layoff") or "")))
                elif any("Total" in x for x in c): tot.setdefault(y,[]).append(c)
df=pd.DataFrame(out); df.to_csv(f"{d}/nc_parsed.csv",index=False)
print(df.groupby("year_file").agg(n=("affected","size"),unparsed=("unparsed","count") if "unparsed" in df else ("affected","size"),emp=("affected","sum")))
for y,v in tot.items(): print(y,[ [x for x in r if x] if isinstance(r,list) else r for r in v][:3])
