import os
import pandas as pd, glob, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from brandmatch import same
R = os.environ.get('PE_RESULTS', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'results')) + os.sep
d=pd.concat([pd.read_csv(f) for f in [R+'pi_p4190_0.csv',R+'pi_p4190_1.csv',R+'pi_p4190_1b.csv']]).drop_duplicates('scr_path')
d['corr']=[p==1 and same(a,b) for p,a,b in zip(d.phish,d.pred,d.true_brand)]
d['stage2']=d.stage
d.loc[(d.stage=='no_brand_match_or_same_domain')&(d.conf>=0.83),'stage2']='same_domain_or_ignored'
d.loc[(d.stage=='no_brand_match_or_same_domain')&(d.conf<0.83),'stage2']='no_brand_match'
print('N',len(d),'flag',d.phish.sum(),round(d.phish.mean(),4),'corr',d['corr'].sum(),round(d['corr'].mean(),4),'brand acc among flagged',round(d['corr'].sum()/d.phish.sum(),4))
print(d.stage2.value_counts().to_dict())
print('crp via html',d.crp_html.sum(),'crp total',d.crp.sum())
tb=d.groupby('true_brand').agg(n=('phish','size'),flag=('phish','mean'),corr=('corr','mean')).sort_values('n',ascending=False).head(12).round(2)
print(tb.to_string())
# same-domain cases: which urls
sd=d[d.stage2=='same_domain_or_ignored']; print('same-domain examples',sd[['domain','true_brand']].head(12).to_string())
d.to_csv(R+'pi_p4190_all.csv',index=False)
# overlap with PZ
pz=pd.read_csv(R+'pz_p4190_all.csv')[['scr_path','phish','corr2']].rename(columns={'phish':'pz_phish','corr2':'pz_corr'})
m=d.merge(pz,on='scr_path'); print('both flag',((m.phish==1)&(m.pz_phish==1)).sum(),'PI only',((m.phish==1)&(m.pz_phish==0)).sum(),'PZ only',((m.phish==0)&(m.pz_phish==1)).sum(),'neither',((m.phish==0)&(m.pz_phish==0)).sum())
print('brand right: both',(m['corr']&m.pz_corr).sum(),'PI only',(m['corr']&~m.pz_corr).sum(),'PZ only',(~m['corr']&m.pz_corr).sum())
# PI correct + PZ with brand agreement
print('PI flag & PZ same brand', ((m.phish==1)).sum())
