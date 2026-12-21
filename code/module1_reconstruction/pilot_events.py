"""Module 1 pilot, side check: does radar help to notice a big NDVI change (>= 0.3) hidden in the gap?

Same artificial gaps as pilot.py, train folds 1-2, evaluate fold 4. Prints AUC (and AP = average precision)
with and without radar, overall and per gap length.   .venv/bin/python code/module1_reconstruction/pilot_events.py
"""

import numpy as np, pandas as pd
import pilot as P
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score, average_precision_score
cols=["patch","field","crop","fold","sensor","date","cloud_frac","ndvi","ndre","VV","VH"]
c=P.load_curves(columns=cols,folds=[1,2,3,4]); c["date"]=c.date.astype("datetime64[ns]")
r=pd.read_parquet(P.OUT/"rain.parquet",columns=["patch","date","rain_mm"]); r["date"]=pd.to_datetime(r.date).astype("datetime64[ns]")
q=P.artificial_gaps(c,np.random.default_rng(0)); d=pd.concat([q,P.past_features(c,r,q)],axis=1)
f=pd.read_parquet(P.OUT/"fields.parquet",columns=["patch","field","fold"]); d=d.merge(f,on=["patch","field"])
dy=d.truth-d.last_ndvi; k=np.where(dy>=.3,2,np.where(dy<=-.3,0,1)); tr,te=d.fold<=2,d.fold==4
b=pd.cut(d.age,P.BUCKETS,labels=P.BLAB).astype(str)
for n,x in {"optical+date":P.OPTICAL+P.CAL,"+radar":P.PAST}.items():
    m=RandomForestClassifier(200,min_samples_leaf=25,max_features=.4,n_jobs=-1,random_state=0).fit(d.loc[tr,x],k[tr]); p=m.predict_proba(d.loc[te,x])
    out={"any":roc_auc_score(k[te]!=1,1-p[:,1]),"AP":average_precision_score(k[te]!=1,1-p[:,1]),"drop":roc_auc_score(k[te]==0,p[:,0]),"rise":roc_auc_score(k[te]==2,p[:,2])}
    for l in P.BLAB:
        i=(b[te]==l).values; out[l]=roc_auc_score((k[te]!=1)[i],(1-p[:,1])[i])
    print(n,{a:round(v,3) for a,v in out.items()})
