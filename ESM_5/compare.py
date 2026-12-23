from data import *
base=d.query("ripeness=='FR' and payload==0.5 and speed in [20,40] and case in ['D','E']")
off=pd.read_csv(p+'S2G.csv').query('payload==0.5 and speed in [20,40]').assign(case='off')
def pivot(x): return x.set_index(['road','speed','fill','seed','case']).select_dtypes(include='number').unstack('case').sort_index()
L=pivot(pd.concat([base,off]))
N=pivot(pd.read_csv('contact.csv'))
def ratios(x):
 u=x.total_impact_energy+f
 return pd.DataFrame(dict(ED=np.log(u.E/u.D),guard=np.log(u.E/u.off),peak=np.log(x.peak_accel.E/x.peak_accel.D),stop=x.n_bumpstop.E>0))
if __name__=='__main__':
 for x in [L,N]:
  y=ratios(x)
  print(len(y),np.exp(y.mean()),(y.ED<0).sum(),(y.ED==0).sum(),y.stop.sum(),x.total_impact_energy.sum())
  print(np.exp(y.groupby(level='road').mean()),np.exp(y.groupby(level='fill').mean()))
 print('seed peak',np.exp(np.log(a[t]).groupby(level='seed').mean()))
 print('zero',((U.D==0)&(U.E==0)&t).sum())
