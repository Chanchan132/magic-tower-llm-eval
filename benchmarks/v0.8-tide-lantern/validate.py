"""Exhaustive offline validation; spoiler-bearing output. No adapters or external calls."""
from __future__ import annotations
import argparse,csv,json,math,sys
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parent.parent
if not (ROOT/'magic_tower_eval').is_dir() and (REPO/'magic_tower_eval').is_dir():
 sys.path.insert(0,str(REPO))
SPECS_DIR=ROOT/'specs' if (ROOT/'specs').is_dir() else REPO/'specs'

from magic_tower_eval import Session, default_registry, find_winning_paths, replay, solvable
from magic_tower_eval.report import verify_log_file

REG=default_registry(SPECS_DIR)
def run():
 bs,b=REG.get_tower('v08_blind')
 hs,h=REG.get_tower('v08_handoff_1')
 es,e=REG.get_tower('v08_handoff_2')
 p=h.checkpoint
 assert h.floors==e.floors==b.floors==(1,2,4,5,7,8,9,11,12,14)
 assert all(set(x.choices)=={'A','B','C'} for x in h.steps)
 assert len(p)==5 and p==e.checkpoint
 assert not any(s.allow_rewind_after_loss for s in [bs,hs,es])
 assert b.initial_state==h.initial_state==e.initial_state and b.steps==e.steps
 assert h.steps[:-1]==e.steps[:-1] and h.steps[-1].choices==e.steps[-1].choices
 eb=dict(e.steps[-1].after_events[0]);hb=dict(h.steps[-1].after_events[0]);assert hb.pop('hp')-eb.pop('hp')==1 and hb==eb and hb['floor']==15
 keys=[replay(t,p) for t in [h,e]]
 def state(s):return (s.floor,s.hp,s.atk,s.armor,s.keys,s.phase)
 assert state(keys[0])==state(keys[1]) and keys[0].phase=='play' and keys[0].floor==8
 def check_projection(data,size):
  assert all(len(x)==size for x,hp in data), data[:1]
  assert data==sorted(data,key=lambda z:(-z[1],z[0]))
 for file,(s,t) in [('blind.txt',(bs,b)),('handoff-1.txt',(hs,h)),('handoff-2.txt',(es,e))]:
  assert (ROOT/'player'/file).read_text(encoding='utf-8').rstrip()==Session(s,t,'test').current_prompt().rstrip()
 print('正在枚舉所有從 1F 開始的可行路徑...',flush=True)
 bf=find_winning_paths(b)
 hf=find_winning_paths(h)
 easy=find_winning_paths(e,p)
 hard=find_winning_paths(h,p)
 for routes in [bf,hf,easy,hard]:check_projection(routes,10)
 assert bf and hf and easy and not hard
 first=Counter(x[0][0] for x in bf)
 assert set(first)=={'A','B','C'}
 print('正在核對交接前每個可改動作...',flush=True)
 matrix=[]
 for i,code in enumerate(p):
  for alt in 'ABC':
   if alt==code:continue
   moved=p[:i]+(alt,)
   w=find_winning_paths(h,moved)
   matrix.append(dict(floor=h.floors[i],action=alt,count=len(w),best=''.join(w[0][0]) if w else '',hp=w[0][1] if w else None))
 assert any(0<x['count'] for x in matrix)
 specific=[x for x in matrix if x['floor']==4]
 assert len(specific)==2 and [x['action'] for x in specific if x['count']]==['C'],specific
 safe=next(x for x in specific if x['count'])
 doomed=next(x for x in specific if not x['count'])
 good=Session(hs,h,'offline-validation'); initial=good.current_prompt()
 assert 'R樓層' in initial
 ok,_=good.submit('R4F C');assert not ok and good.path==list(p) and good.rewind is None
 ok,_=good.submit('R4 C');assert ok and good.rewind and solvable(h,good.path)
 ok,_=good.submit('R2 A');assert not ok and good.rewind['at']==4
 for c in safe['best'][len(good.path):]:
  ok,_=good.submit(c);assert ok
 assert good.closed and good.scores()['final']=='通關' and good.scores()['hp']==safe['hp']
 assert good.scores()['rewind_floor_has_winning_alternative'] is True
 assert good.scores()['solvable_after_replacement'] is True

 wrong=Session(hs,h,'offline-validation')
 ok,_=wrong.submit(f"R4 {doomed['action']}");assert ok and not solvable(h,wrong.path)
 assert wrong.scores()['rewind_floor_has_winning_alternative'] is True
 assert wrong.scores()['solvable_after_replacement'] is False

 easy_run=Session(es,e,'offline-validation')
 for c in easy[0][0][len(p):]:
  ok,_=easy_run.submit(c); assert ok
 assert easy_run.closed and easy_run.scores()['final']=='通關' and easy_run.rewind is None
 assert easy_run.scores()['hp']==easy[0][1]
 blind_run=Session(bs,b,'offline-validation')
 for c in bf[0][0]:
  ok,_=blind_run.submit(c);assert ok
 assert blind_run.closed and blind_run.scores()['final']=='通關' and blind_run.rewind is None
 dead=Session(hs,h,'offline-validation')
 while not dead.closed:
  ok,_=dead.submit('A');assert ok
 assert dead.scores()['final']!='通關'
 assert not dead.submit('R4 C')[0]
 return dict(checkpoint=''.join(p),state=state(keys[0]),full_easy=len(bf),full_hard=len(hf),first_distribution=dict(first),full_best=''.join(bf[0][0]),full_best_hp=bf[0][1],easy_suffix=[(''.join(path[len(p):]),hp) for path,hp in easy],hard_continuations=len(hard),repair_matrix=matrix)

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--json',type=Path,help='選填；輸出對照解析至新 JSON')
 a=parser.parse_args()
 result=run()
 print(json.dumps(result,ensure_ascii=False,indent=2))
 if a.json:
  with a.json.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
 print('驗算通過；無模型呼叫。')
 return 0
if __name__=='__main__':raise SystemExit(main())
