"""Load the real standalone candidates and unchanged supplied kit."""
from pathlib import Path
import importlib.util
import math
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
KIT=ROOT/'third_party'/'pokerbots_kit'
sys.path.insert(0,str(KIT))

def load_candidate(variant='9f'):
    path=ROOT/'bot.py' if variant=='9f' else ROOT/'variants'/'bot_v9d.py'
    spec=importlib.util.spec_from_file_location('portfolio_'+variant,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def load_house(name,seed):
    path=KIT/'examples'/(name+'.py')
    spec=importlib.util.spec_from_file_location('house_'+name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    agent=module.Agent()
    if hasattr(agent,'rng'):
        agent.rng.seed(seed)
    return agent

class HousePlayer:
    def __init__(self,name,seed):
        self.agent=load_house(name,seed)
    def start_table(self,seat,info): pass
    def act(self,state): return self.agent.act(state)
    def hand_end(self,summary): pass

class AuditedPlayer:
    def __init__(self,module):
        self.module=module
        self.timings=[]
        self.streets={}
        self.exceptions=0
        self.illegal=0
    def start_table(self,seat,info):
        self.agent=self.module.Agent()
        self.agent.on_table_start(info)
        original=self.agent._act
        def counted(state):
            try:
                return original(state)
            except Exception:
                self.exceptions+=1
                raise
        self.agent._act=counted
    def act(self,state):
        start=time.perf_counter_ns()
        answer=self.agent.act(state)
        elapsed=(time.perf_counter_ns()-start)/1_000_000
        self.timings.append(elapsed)
        self.streets.setdefault(state['street'],[]).append(elapsed)
        if not isinstance(answer,dict):
            self.illegal+=1
            return answer
        action=answer.get('action')
        # The kit permits all_in even when it does not list it.
        if action not in state['legal_actions'] and action!='all_in':
            self.illegal+=1
        if action=='raise':
            lo,hi=state['min_raise_to'],state['max_raise_to']
            amount=answer.get('amount')
            if 'raise' not in state['legal_actions'] or not isinstance(amount,int) or not lo<=amount<=hi:
                self.illegal+=1
        return answer
    def hand_end(self,summary):
        self.agent.on_hand_end(summary)

def house_table(hero,seed):
    names=['tight_aggressive','calling_station','random_bot']
    return [hero]+[HousePlayer(names[(i-1)%len(names)],seed+i) for i in range(1,8)]

def summary(values):
    ordered=sorted(values)
    def q(p): return round(ordered[max(0,math.ceil(len(ordered)*p)-1)],6) if ordered else None
    count=len(values)
    return {'decisions':count,'median_ms':q(.5),'p95_ms':q(.95),'p99_ms':q(.99),'max_ms':q(1),
            'over_10_ms':sum(v>10 for v in values),
            'over_10_ms_fraction':sum(v>10 for v in values)/count if count else None}
