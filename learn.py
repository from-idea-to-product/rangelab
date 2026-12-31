"""Offline counterexample-guided program synthesis. Only the development split is opened."""
from pathlib import Path
from collections import defaultdict,Counter
from copy import deepcopy
import argparse, csv, difflib, hashlib, json, sys
import numpy as np
from bench import GROUPS, dataset, record, run, rank, show, summarize
from hybrid import predict,proposals,resolve
from programs import LEVELS,NEEDS,SEEDS,source,compile_policy,size

def write(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')

def targeted_edits(parent,failures):
    """Invert the current program on false positives, then recover missed events.
    Generate removals as well so a patch must earn every extra condition."""
    for i,(role,terms) in enumerate(parent):
        if len(parent)>1:
            yield 'delete clause',parent[:i]+parent[i+1:]
        for key,v in terms.items():
            if key!=NEEDS[role]:
                child=deepcopy(parent);del child[i][1][key]
                yield 'remove redundant feature',child
        if i:
            child=deepcopy(parent);child[i-1],child[i]=child[i],child[i-1]
            yield 'change which timing wins',child
    for kind,example in failures:
        x=example.values
        for i,(role,terms) in enumerate(parent):
            if kind=='fp':
                if not all(x[k]>=v for k,v in terms.items()):continue
                for k,levels in LEVELS.items():
                    if k not in terms and len(terms)>=4:continue
                    stricter=[q for q in levels if q>x[k]]
                    if not stricter:continue
                    child=deepcopy(parent)
                    child[i][1][k]=stricter[0]
                    yield 'reject a false activation via '+k,child
                break
            if getattr(example,role) is None:continue
            weak={k for k,v in terms.items() if x[k]<v}
            if len(weak)!=1:continue
            k=next(iter(weak));looser=[q for q in LEVELS[k] if q<=x[k]]
            if looser:
                child=deepcopy(parent);child[i][1][k]=looser[-1]
                yield 'recover a miss via '+k,child
        if kind!='fp' and len(parent)<6:
            for role,req in NEEDS.items():
                if getattr(example,role) is None:continue
                base=[a for a in LEVELS[req] if a<=x[req]]
                if not base:continue
                for k in ('shape','attack','focus','native','body_peak','detail','prominence'):
                    choices=[a for a in LEVELS[k] if a<=x[k]]
                    if not choices or req==k:continue
                    new=(role,{req:base[-1],k:choices[-1]})
                    yield 'new '+role+' rescue rule via '+k,[new]+parent

class Lab:
    def __init__(self,samples):
        self.samples=samples
        self.events=[proposals(s.obs) for s in samples]
        self.cache={}
    def evaluate(self,program):
        decide=compile_policy(program)
        rec={};problems=defaultdict(list)
        for i,(s,events) in enumerate(zip(self.samples,self.events)):
            chosen=resolve(events,decide)
            pred=tuple(t for t,_,_ in chosen)
            if (i,pred) not in self.cache:self.cache[i,pred]=record(s,pred)
            row=rec[s.tag]=self.cache[i,pred]
            fp={e['pred'] for e in row['false_positives']}
            for t,role,e in chosen:
                if t in fp:problems[s.group].append(('fp',e))
            for target in row['targets']:
                if target['matched'] and abs(target['error'])<=2:continue
                for e in events:
                    if any(t is not None and abs(t-target['truth'])<=12 for t in [e.swing,e.tee,e.native]):
                        problems[s.group].append(('miss' if not target['matched'] else 'late',e))
        summary=summarize(rec)
        priority=sorted(GROUPS,key=lambda g:(summary[g]['f1'],summary[g]['usable_f1'],summary[g]['tight_recall']))
        failures=[e for g in priority for e in problems[g]]
        return rank(summary,size(program)),summary,failures

def learn(root,out,steps):
    if (out/'lock.json').exists():raise ValueError('Use a fresh run directory')
    out.mkdir(parents=True,exist_ok=True)
    folder=out/'programs';folder.mkdir(exist_ok=True)
    samples=dataset('dev',root)
    lab=Lab(samples)
    seen=set();best=None;history=[];checkpoints=[]
    journal=(out/'experiments.jsonl').open('w')
    for stage in range(1,steps+1):
        if stage<=len(SEEDS):
            edits=[SEEDS[stage-1]]
        else:
            errors=best['failures']
            edits=targeted_edits(best['program'],errors)
        old=best
        origin=old['id'] if old and stage>len(SEEDS) else None
        for reason,config in edits:
            code=source(config)
            if code in seen:continue
            seen.add(code)
            trial=f'p{len(seen):04d}'
            (folder/(trial+'.py')).write_text(code)
            score,metrics,examples=lab.evaluate(config)
            low=min(GROUPS,key=lambda g:(metrics[g]['f1'],metrics[g]['usable_f1']))
            summary=dict(id=trial,stage=stage,parent=origin,hypothesis=reason,rank=score,worst=low,
                         groups={g:[metrics[g][k] for k in ('true','matched','fp','usable','within2','f1')] for g in GROUPS})
            history.append(summary)
            journal.write(json.dumps(summary)+'\n');journal.flush()
            if not best or score>best['rank']:
                best=dict(id=trial,program=config,rank=score,metrics=metrics,failures=examples)
        batch=[r for r in history if r['stage']==stage]
        if not batch:break
        top=max(batch,key=lambda x:x['rank'])
        checkpoints.append(dict(round=stage,trials=len(batch),best_trial=top['id'],trial_min=top['rank'][0],
                    trial_worst=top['worst'],winner=best['id'],incumbent_min=best['rank'][0],
                    improvement=best!=old if old is not None else True,reason=top['hypothesis']))
        print(checkpoints[-1],flush=True)
        if old and stage>len(SEEDS) and old is best:break
    journal.close()
    write(out/'rounds.json',checkpoints)
    write(out/'strategy.json',best['program'])
    write(out/'dev.json',best['metrics'])
    (out/'policy.py').write_text(source(best['program']))
    diff=difflib.unified_diff(source(SEEDS[0][1]).splitlines(True),source(best['program']).splitlines(True),'union.py','policy.py')
    (out/'policy.patch').write_text(''.join(diff))
    # No proposal cache in the replay. Compare the full metrics again.
    decide=compile_policy(best['program'])
    replay,rows=run(samples,lambda f:predict(f,decide))
    assert replay==best['metrics']
    write(out/'dev-events.json',rows)
    print('Winning source',best['id'],len(history),'measured programs')
    print(source(best['program']))
    show('DEVELOPMENT',replay)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path('work'))
    p.add_argument('--out',type=Path,default=Path('runs/local'));p.add_argument('--rounds',type=int,default=8)
    a=p.parse_args();learn(a.root,a.out,a.rounds)
