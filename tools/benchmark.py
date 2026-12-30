"""Measure local decision latency at two separate timing boundaries."""
import argparse
import hashlib
import json
import os
import platform
import random
from pathlib import Path
from .support import ROOT,KIT,AuditedPlayer,house_table,load_candidate,summary
from engine.game import FixedHandsTable
from engine.players import SubprocessPlayer

class TimedSubprocess(SubprocessPlayer):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.measured=[]
    def act(self,state):
        before=self.stats.total_ms
        answer=super().act(state)
        elapsed=self.stats.total_ms-before
        if elapsed>0:
            self.measured.append(elapsed)
        return answer

def measure(args):
    report={'mode':args.mode,'python':platform.python_version(),'platform':platform.platform(),
            'processor':platform.processor(),'logical_cpus':os.cpu_count(),
            'hardware_note':args.hardware,'hands_per_round':args.hands,'rounds':args.rounds,
            'first_seed':args.seed,'variant':args.variant,'deadline_ms':10,'candidates':{}}
    for variant in ([args.variant] if args.variant else ['9d','9f']):
        times=[];streets={};errors=illegal=bank_out=decisions=timeouts=0;dead=False
        if args.mode=='in-process':
            mod=load_candidate(variant)
            FixedHandsTable(house_table(AuditedPlayer(mod),args.seed-1),hands=args.warmup,seed=args.seed-1).play()
            for seed in range(args.seed,args.seed+args.rounds):
                hero=AuditedPlayer(mod)
                FixedHandsTable(house_table(hero,seed),hands=args.hands,seed=seed).play()
                times.extend(hero.timings)
                errors+=hero.exceptions;illegal+=hero.illegal
                for street,values in hero.streets.items():
                    streets.setdefault(street,[]).extend(values)
            candidate=summary(times)
            candidate.update({'internal_decision_exceptions':errors,'illegal_returns':illegal,
                              'by_street':{s:summary(v) for s,v in streets.items()}})
        else:
            for seed in range(args.seed,args.seed+args.rounds):
                rng=random.Random(seed)
                path=ROOT/'bot.py' if variant=='9f' else ROOT/'variants'/'bot_v9d.py'
                houses=[KIT/'examples'/(name+'.py') for name in ('tight_aggressive','calling_station','random_bot')]
                paths=[path]+[rng.choice(houses) for _ in range(7)]
                rng.shuffle(paths)
                players=[TimedSubprocess(p,timeout_ms=10,bank_ms=10000) for p in paths]
                hero=players[paths.index(path)]
                try:
                    FixedHandsTable(players,hands=args.hands,seed=rng.random()).play()
                finally:
                    for player in players:
                        player.close()
                times.extend(hero.measured)
                errors+=hero.stats.errors;bank_out+=hero.stats.bank_out;timeouts+=hero.stats.timeouts
                decisions+=hero.stats.decisions
                dead=dead or hero.dead or bool(hero.load_error)
            candidate=summary(times)
            candidate.update({'decisions_requested':decisions,'kit_timeouts':timeouts,'kit_errors':errors,
                              'bank_out_calls':bank_out,'dead_or_load_error':dead})
        report['candidates'][variant]=candidate
        source=ROOT/'bot.py' if variant=='9f' else ROOT/'variants'/'bot_v9d.py'
        candidate['source_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
    report['warmup_hands']=args.warmup if args.mode=='in-process' else 0
    report['scope']=('Agent.act only; excludes setup, transport and hand-end learning. No hard deadline enforced.'
                     if args.mode=='in-process' else
                     'Unmodified kit JSON/pipe/queue path at 10 ms and 10 s per table; setup separate. House RNGs are not seeded in the child.')
    report['interpretation']='Machine/load-dependent functional latency sample; no universal compliance, speedup or win-rate claim.'
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode',choices=['in-process','subprocess'],default='in-process')
    parser.add_argument('--hands',type=int,default=1000)
    parser.add_argument('--rounds',type=int,default=2)
    parser.add_argument('--warmup',type=int,default=50)
    parser.add_argument('--seed',type=int,default=1901)
    parser.add_argument('--variant',choices=['9d','9f'])
    parser.add_argument('--hardware',default='')
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if min(args.hands,args.rounds,args.warmup)<1:
        parser.error('hands, rounds and warmup must be positive')
    report=measure(args)
    text=json.dumps(report,indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(text+'\n',encoding='utf-8')
    print(text)
    if any(c.get('internal_decision_exceptions',0) or c.get('illegal_returns',0) or
           c.get('kit_errors',0) or c.get('dead_or_load_error',False) for c in report['candidates'].values()):
        raise SystemExit(1)

if __name__=='__main__':
    main()
