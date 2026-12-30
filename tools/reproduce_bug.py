"""Compare original and corrected fallback deals under forced range exhaustion."""
import importlib.util
import json
from .demo import stress_fallback
from .support import ROOT,load_candidate

def run():
    report={}
    for variant in ('9d','9f'):
        path=ROOT/'history'/'originals'/f'bot_v{variant}.py'
        spec=importlib.util.spec_from_file_location('historical_'+variant,path)
        original=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(original)
        before=stress_fallback(original)
        after=stress_fallback(load_candidate(variant))
        assert before['distinct_cards']<before['cards_dealt']
        assert after['distinct_cards']==after['cards_dealt']
        report[variant]={'original':before,'corrected':after}
    return {'fixture':'Synthetic forced rejection, four opponents; not observed failure frequency.',
            'candidates':report}

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
