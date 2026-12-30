"""Play a seeded offline example without transport deadlines."""
import argparse
import json
from .support import AuditedPlayer,house_table,load_candidate
from engine.game import FixedHandsTable

def play(hands=100,seed=42,iterations=64,variant='9f',betting='no_limit'):
    mod=load_candidate(variant)
    mod.FIXED_ITERS=iterations
    hero=AuditedPlayer(mod)
    result=FixedHandsTable(house_table(hero,seed),hands=hands,seed=seed,config={'betting':betting}).play()
    assert sum(result['chips'])==0
    if hero.exceptions or hero.illegal:
        raise RuntimeError('Candidate raised an internal exception or returned an illegal action')
    return {'variant':variant,'mode':'fixed-iteration in-process; no deadline enforcement',
            'seed':seed,'hands':result['hands'],'equity_iterations':iterations,'betting':betting,
            'decisions':len(hero.timings),'internal_decision_exceptions':hero.exceptions,
            'illegal_returns':hero.illegal,'chips_all_seats':result['chips'],
            'interpretation':'Synthetic smoke example against house bots; not a strength estimate.'}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hands',type=int,default=100)
    parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--fixed-iters',type=int,default=64)
    parser.add_argument('--variant',choices=['9d','9f'],default='9f')
    args=parser.parse_args()
    if args.hands<1 or args.fixed_iters<1:
        parser.error('hands and fixed iterations must be positive')
    print(json.dumps(play(args.hands,args.seed,args.fixed_iters,args.variant),indent=2))

if __name__=='__main__':
    main()
