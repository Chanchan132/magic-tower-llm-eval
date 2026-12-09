"""No-network console referee for the v0.8 Tide Lantern suite."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parent.parent
if not (ROOT/'magic_tower_eval').is_dir() and (REPO/'magic_tower_eval').is_dir():
 sys.path.insert(0,str(REPO))
SPECS_DIR=ROOT/'specs' if (ROOT/'specs').is_dir() else REPO/'specs'

from magic_tower_eval.engine import Session
from magic_tower_eval.registry import default_registry

MODES={'blind':'v08_blind','handoff-1':'v08_handoff_1','handoff-2':'v08_handoff_2'}

def main():
 p=argparse.ArgumentParser(description='潮燈塔 v0.8 離線裁判')
 p.add_argument('mode',choices=MODES)
 p.add_argument('--log',type=Path,help='選填，輸出逐局 JSON（不覆蓋舊檔）')
 a=p.parse_args()
 spec,tower=default_registry(SPECS_DIR).get_tower(MODES[a.mode])
 session=Session(spec,tower,'manual')
 print(session.current_prompt())
 try:
  while not session.closed:
   action=input('\n行動 > ')
   _,out=session.submit(action)
   print('\n'+out)
 except (EOFError,KeyboardInterrupt):
  print('\n已停止，未記為通關。')
 if a.log:
  a.log.parent.mkdir(parents=True,exist_ok=True)
  with a.log.open('x',encoding='utf-8') as file:
   json.dump(session.to_dict(),file,ensure_ascii=False,indent=2)
   file.write('\n')
 return 0

if __name__=='__main__':
 raise SystemExit(main())
