import sys,os,json,re
d,f=sys.argv[1],sys.argv[2]
os.chdir(d); src=open(f).read()
cut=src.index("LINE_T =")
ns={"__file__":os.path.abspath(f)}
try: exec(src[:cut],ns)
except Exception as e: print("ERR",e); sys.exit()
L=ns["LINES"]; C=json.load(open("timing.json")); S=C["starts"]; BAR=C["bar"]
segs=[]
for i,l in enumerate(L):
    sec=l["sec"] if isinstance(l,dict) else l[3]
    n=l["n"] if isinstance(l,dict) else l[1]
    if segs and segs[-1][0]==sec: segs[-1][2]=S[i]+n*BAR
    else: segs.append([sec,S[i],S[i]+n*BAR,(l["text"] if isinstance(l,dict) else l[2])[:40]])
for s in segs: print(f"{s[0]:8s} {s[1]:6.1f}-{s[2]:6.1f}  {s[3]}")
