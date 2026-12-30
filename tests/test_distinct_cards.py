"""Check the actual equity method under exhausted and ordinary ranges."""
from pathlib import Path
import importlib.util
import random

import pytest


from tools.support import load_candidate

def module(version):
    return load_candidate(version)

@pytest.mark.parametrize('version',['9d','9f'])
@pytest.mark.parametrize('board_size',[3,4,5])
@pytest.mark.parametrize('opponents',[1,2,3,4])
@pytest.mark.parametrize('exhausted',[True,False])
def test_equity_deals_disjoint_hands_and_excludes_hero_and_board(version,board_size,opponents,exhausted):
    mod=module(version)
    agent=mod.Agent()
    hole=[mod.card_int(c) for c in ('As','Ks')]
    board=[mod.card_int(c) for c in ('Qs','Js','Ts','2c','3d')][:board_size]
    if exhausted:
        class Reject:
            def sample(self,population,k): return list(population)[:k]
            def random(self): return 1.0
        agent.rng=Reject()
        mod.eq_threshold=lambda value:2.0
    else:
        agent.rng=random.Random(8121)
    scored=[]
    original=mod.evaluate
    def evaluate(cards):
        if len(cards)==7:
            scored.append(list(cards))
        return original(cards)
    mod.evaluate=evaluate
    mod.FIXED_ITERS=1
    equity=agent.equity(hole,board,list(range(1,opponents+1)),0.001)
    assert equity==1.0  # Hero already holds a royal flush.
    assert len(scored)==opponents+1
    future_board=scored[0][2:]
    all_cards=hole+future_board
    for hand in scored[1:]:
        assert hand[2:]==future_board
        all_cards.extend(hand[:2])
    assert len(all_cards)==len(set(all_cards))


@pytest.mark.parametrize('version',['9d','9f'])
def test_fixed_iteration_replay_remains_deterministic(version):
    mod=module(version)
    mod.FIXED_ITERS=32
    hole=[mod.card_int(c) for c in ('Ah','Kd')]
    board=[mod.card_int(c) for c in ('7c','8d','9s')]
    values=[]
    for _ in range(2):
        agent=mod.Agent()
        agent.rng=random.Random(119)
        values.append(agent.equity(hole,board,[1,2,3,4],0.001))
    assert values[0]==values[1]
