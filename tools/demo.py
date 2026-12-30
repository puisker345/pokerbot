"""One fixed-iteration synthetic decision and an impossible-range stress case."""
import json
from .support import load_candidate

def run():
    mod=load_candidate()
    mod.FIXED_ITERS=128
    agent=mod.Agent()
    agent.on_table_start({'seat':0,'num_players':8,'hands':1000})
    opp=agent.opp(1)
    opp.hands,opp.vpip=40,12
    opp.post_aggr,opp.post_pass=8,16
    history=[{'seat':0,'street':'preflop','action':'small_blind','amount':10},
             {'seat':1,'street':'preflop','action':'big_blind','amount':20}]
    history += [{'seat':s,'street':'preflop','action':'fold','amount':0} for s in range(2,8)]
    history += [{'seat':0,'street':'preflop','action':'raise','amount':40},
                {'seat':1,'street':'preflop','action':'call','amount':20}]
    state={'hole_cards':['Ah','Kd'],'board':['7c','8d','9s'],'street':'flop','seat':0,'button':7,
           'stacks':[1960,1960]+[2000]*6,'bets':[0]*8,'folded':[False,False]+[True]*6,
           'pot':80,'to_call':0,'min_raise_to':20,'max_raise_to':1960,
           'legal_actions':['fold','check','raise'],'small_blind':10,'big_blind':20,
           'hand_number':41,'history':history}
    estimates=[]
    original=agent.equity
    def observed(*args,**kwargs):
        value=original(*args,**kwargs)
        estimates.append(value)
        return value
    agent.equity=observed
    action=agent._act(state)

    fallback=stress_fallback(load_candidate())
    assert fallback['cards_dealt']==fallback['distinct_cards']==15 and fallback['hero_showdown_share']==1.0
    return {'mode':'fixed-iteration synthetic illustration; not tournament performance',
            'decision':{'hole':state['hole_cards'],'board':state['board'],'opponent_vpip':round(14/45,6),
                        'equity_iterations':128,'equity':estimates[0],'action':action},
            'exhausted_range':fallback}

def stress_fallback(mod):
    """Force range exhaustion through the real equity method; inspect every deal."""
    # A royal flush forces every opponent to be scored, making duplicates visible.
    mod.FIXED_ITERS=1
    mod.eq_threshold=lambda value:2.0
    class Reject:
        def sample(self,population,k): return list(population)[:k]
        def random(self): return 1.0
    agent=mod.Agent()
    agent.rng=Reject()
    hole=[mod.card_int(c) for c in ('As','Ks')]
    board=[mod.card_int(c) for c in ('Qs','Js','Ts')]
    scored=[]
    evaluate=mod.evaluate
    def capture(cards):
        if len(cards)==7:
            scored.append(list(cards))
        return evaluate(cards)
    mod.evaluate=capture
    value=agent.equity(hole,board,[1,2,3,4],.001)
    complete_board=scored[0][2:]
    cards=hole+complete_board+[c for hand in scored[1:] for c in hand[:2]]
    assert len(scored)==5
    return {'opponents':4,'cards_dealt':len(cards),'distinct_cards':len(set(cards)),
            'hero_showdown_share':value}

def main():
    print(json.dumps(run(),indent=2))

if __name__=='__main__':
    main()
