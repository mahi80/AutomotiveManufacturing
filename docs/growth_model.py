# Illustrative 3-year model. All inputs are assumptions to be validated in the pilot.
sc = {
 "Conservative": dict(tasks=[500,3000,10000], price=[500,600,700], reuse=[1.0,1.5,2.0], cost=[400,350,300], opex=[0.8,3.0,8.0], sw=[0,0,0.5]),
 "Base":         dict(tasks=[1000,6000,20000], price=[800,900,1000], reuse=[1.2,2.0,2.5], cost=[350,300,250], opex=[1.2,5.0,15.0], sw=[0,0.3,2.0]),
 "Aggressive":   dict(tasks=[2000,12000,40000], price=[1000,1200,1300], reuse=[1.5,2.5,3.0], cost=[300,250,200], opex=[2.0,10.0,30.0], sw=[0,0.5,5.0]),
}
share=0.10  # partner revenue share on licence revenue
out={}
for n,a in sc.items():
    rows=[]
    for y in range(3):
        lic=a["tasks"][y]*a["price"][y]*a["reuse"][y]/1e6
        rev=lic+a["sw"][y]
        cogs=a["tasks"][y]*a["cost"][y]/1e6 + lic*share
        gm=rev-cogs
        ebitda=gm-a["opex"][y]
        rows.append((y+1,a["tasks"][y],a["price"][y],a["reuse"][y],round(lic,2),a["sw"][y],round(rev,2),round(gm,2),round(100*gm/rev) if rev else 0,a["opex"][y],round(ebitda,2)))
    out[n]=rows
    print(n)
    for r in rows: print(" Y%d tasks=%d price=$%d reuse=%.1f lic=$%.2fM sw=$%.1fM rev=$%.2fM GM=$%.2fM (%d%%) opex=$%.1fM EBITDA=$%.2fM"%r)
import json; json.dump(out,open("/home/claude/model/out.json","w"))
