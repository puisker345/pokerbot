"""Protect original snapshots and the exact stated scope of the source fix."""
import ast
import hashlib
import json
from tools.support import ROOT

def test_original_and_vendor_files_match_recorded_fingerprints():
    record=json.loads((ROOT/'history'/'provenance.json').read_text())
    for entry in record['preserved_files']:
        assert hashlib.sha256((ROOT/entry['path']).read_bytes()).hexdigest()==entry['sha256']

def test_current_code_is_original_plus_documentation_and_distinct_card_fix():
    before='''                if not got:
                    a, b = pool[-2], pool[-1]
                    opp_hands.append((a, b))'''
    after='''                if not got:
                    blocked = dead | set(used)
                    for previous in opp_hands:
                        blocked.update(previous)
                    remaining = [card for card in deck if card not in blocked]
                    a, b = sample(remaining, 2)
                    opp_hands.append((a, b))'''
    for variant,path in [('9f',ROOT/'bot.py'),('9d',ROOT/'variants'/'bot_v9d.py')]:
        original=(ROOT/'history'/'originals'/f'bot_v{variant}.py').read_text(encoding='utf-8')
        assert original.count(before)==1
        expected=ast.parse(original.replace(before,after))
        actual=ast.parse(path.read_text(encoding='utf-8'))
        assert ast.dump(ast.Module(body=expected.body[1:],type_ignores=[]))==ast.dump(ast.Module(body=actual.body[1:],type_ignores=[]))
