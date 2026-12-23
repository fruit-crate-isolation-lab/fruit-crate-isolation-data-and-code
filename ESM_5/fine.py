from pathlib import Path
import json,csv,itertools,multiprocessing as mp,os
os.environ['FRUITCRATE_ROUND']='3'
from fruitcrate import campaign as C
import fruitcrate.simulate as sim
original=sim.auto_step
sim.auto_step=lambda pp:original(pp)/2
settings=json.load(open('../ESM_3/results/campaign_r3/settings.json'))
def job(args):
 road,speed,fill,seed=args
 s=dict(stage='S2',road=road,speed=float(speed),payload=0.5,ripeness='FR',fill=fill,packing='loose',seed=seed,cases=['D','E'])
 rows=C.run_task((s,settings))+C.run_task(({**s,'guard_toggle':True,'cases':['E']},settings))
 return [[*args,c,*[row[k] for k in keys]] for c,row in zip(['D','E','off'],rows)]
keys='total_impact_energy n_impacts peak_accel rms_accel peak_travel n_bumpstop guard_fraction tire_liftoff_time_s'.split()
if __name__=='__main__':
 tasks=list(itertools.product('CDE',[40],['partial','full'],[3001]))
 with open('fine.csv','w') as f:
  w=csv.writer(f);w.writerow(['road','speed','fill','seed','case',*keys])
  w.writerows(job(tasks[0]));f.flush()
  with mp.Pool() as pool:
   for rows in pool.imap(job,tasks[1:]):w.writerows(rows);f.flush()
