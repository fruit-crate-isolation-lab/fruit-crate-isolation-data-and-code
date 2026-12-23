from compare import *
assert L.index.equals(N.index) and len(N)==60 and len(r)==1080
assert np.isclose(gm(r),0.76067678831606)
assert ((r<0)&(a<=1.1)).sum()==443 and (a>1.1).sum()==305
assert (q.E>0).sum()==1040
assert np.isclose(gm(ratios(N).ED),0.663485,atol=1e-6)
assert ((ratios(N).ED*ratios(L).ED)<0).sum()==10
fine=pivot(pd.read_csv('fine.csv'))
x=N.total_impact_energy.loc[fine.index]
y=fine.total_impact_energy
assert len(fine)==6 and (fine.n_impacts==N.n_impacts.loc[fine.index]).all().all()
print('Largest relative change for positive energy',((x-y).abs()/x).max().max())
print('Maximum absolute change in J',(x-y).abs().max().max())
print('Event count',fine.n_impacts.sum().sum())
print('Original and half-step ratios',gm(ratios(N).loc[fine.index].ED),gm(ratios(fine).ED))
print('All comparisons passed')
