"""Exact checks and legal engine-generated state paths for the real bot."""
import random
import pytest
from tools.support import load_candidate
from tools.play import play
from tools.demo import run
from engine.cards import evaluate as engine_evaluate

@pytest.mark.parametrize('variant',['9d','9f'])
def test_smoothed_opponent_estimates_and_one_observed_hand(variant):
    mod=load_candidate(variant)
    agent=mod.Agent()
    agent.on_table_start({'seat':0,'num_players':8,'hands':1000})
    assert agent.opp(1).vpip_rate()==.4
    agent.on_hand_end({'history':[{'seat':1,'street':'preflop','action':'raise','amount':40},
                                  {'seat':2,'street':'preflop','action':'call','amount':40}],
                       'shown':{},'board':[]})
    assert agent.opp(1).hands==1 and agent.opp(1).vpip_rate()==.5
    assert agent.opp(2).vpip_rate()==.5
    assert agent.opp(3).vpip_rate()==pytest.approx(2/6)
    assert agent.opp(1).pfr_rate()==pytest.approx(2/7)

@pytest.mark.parametrize('variant',['9d','9f'])
def test_wheel_straight_flush_kicker_and_double_paired_turn(variant):
    mod=load_candidate(variant)
    def hand(cards): return [mod.card_int(c) for c in cards.split()]
    assert mod.evaluate(hand('As 2c 3d 4h 5s 9c Td'))[0]==4
    assert mod.evaluate(hand('As Ks Qs Js Ts 2c 3d'))[0]==8
    assert mod.evaluate(hand('Ac Ad Ah As Kc 2d 3h'))>mod.evaluate(hand('Ac Ad Ah As Qc 2d 3h'))
    assert mod.board_cat(hand('7c 7d 2h 2s'))==2

@pytest.mark.parametrize('variant',['9d','9f'])
def test_evaluator_order_agrees_with_supplied_kit_on_seeded_cases(variant):
    mod=load_candidate(variant)
    rng=random.Random(701)
    for length in (5,6,7):
        for _ in range(500):
            a=rng.sample(range(52),length);b=rng.sample(range(52),length)
            x,y=mod.evaluate(a),mod.evaluate(b)
            ex,ey=engine_evaluate(a),engine_evaluate(b)
            assert (x>y)-(x<y)==(ex>ey)-(ex<ey)

@pytest.mark.parametrize('variant',['9d','9f'])
@pytest.mark.parametrize('betting',['no_limit','pot_limit','fixed_limit'])
def test_engine_generated_states_have_legal_actions_and_conserve_chips(variant,betting):
    result=play(hands=30,seed=820,iterations=16,variant=variant,betting=betting)
    assert result['hands']==30 and result['decisions']>0
    assert result['internal_decision_exceptions']==result['illegal_returns']==0
    assert sum(result['chips_all_seats'])==0

def test_demo_is_repeatable_with_fixed_iterations():
    assert run()==run()
