import sys,os,json
d,f=sys.argv[1],sys.argv[2]
os.chdir(d); src=open(f).read(); cut=src.index("LINE_T =")
ns={"__file__":os.path.abspath(f)}; exec(src[:cut],ns)
L=ns["LINES"]; C=json.load(open("timing.json")); S=C["starts"]; BAR=C["bar"]
seg=[]
for i,l in enumerate(L):
    e=S[i]+l["n"]*BAR
    if seg and seg[-1][0]==l["sec"]: seg[-1][2]=e; seg[-1][4]+=1
    else: seg.append([l["sec"],S[i],e,l["text"][:45],1])
for s in seg: print(f"{s[0]:6s} {s[1]:6.1f}-{s[2]:6.1f} ({s[4]}) {s[3]}")
print("dur",C["dur"])
