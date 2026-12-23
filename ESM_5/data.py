import pandas as pd,numpy as np,json
p='../ESM_3/results/campaign_r3/'
d=pd.read_csv(p+'S2.csv').query('payload>0')
idx='road speed payload ripeness fill seed'.split()
w=d.set_index(idx+['case']).unstack().sort_index()
U=w.total_impact_energy
f=15e-6
r=np.log((U.E+f)/(U.D+f))
a=w.peak_accel.E/w.peak_accel.D
q=w.tire_liftoff_count
b=w.n_bumpstop
t=(r.index.get_level_values('ripeness')=='FR')&(r.index.get_level_values('fill')=='partial')
def gm(x):return np.exp(x.mean())
if __name__=='__main__':
 print(d.groupby('case').agg({'total_impact_energy':'sum','n_impacts':'sum','max_impact_energy':'max','n_gt_0.01J':'sum','peak_travel':'max','tire_liftoff_time_s':'mean'}).T.to_string())
 print((q>0).sum(),(b>0).sum())
 for i in [np.ones(len(r),bool),t,(q.D+q.E)==0,(b.D+b.E)==0]:
  h=r[i];print(len(h),gm(h),U.E[i].sum()/U.D[i].sum(),(h<0).sum(),(h==0).sum(),(h>0).sum(),(a[i]>1.1).sum(),((a[i]<=1.1)&(h<0)).sum());print(np.exp(h.groupby(level='seed').mean()).values)
 print(pd.crosstab(U.D>0,U.E>0));print(pd.DataFrame({'r':r,'loss':q.E>0,'stop':b.E>0,'peak':a>1.1}).groupby(level=['road','speed']).mean())
 print((U+f).apply(np.log).mean().apply(np.exp))
 print('floors',[(x,gm(np.log((U.E+x)/(U.D+x))),gm(np.log((U.E[t]+x)/(U.D[t]+x)))) for x in [1.5e-6,15e-6,150e-6,1.5e-3]])
 print('peaks',np.exp(np.log(a).mean()),'cost',d.groupby('case').control_energy.mean())
 print('sum by road',U.groupby(level='road').sum())
 print('stages',pd.read_csv(p+'table_computation.csv').runs.sum())
