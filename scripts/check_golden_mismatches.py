from pathlib import Path
import json
import sys
sys.path.insert(0, '.')
from stages.predicate_extraction import extract_predicate

GOLDEN = Path('data/golden_set.jsonl')
examples = [json.loads(l) for l in GOLDEN.read_text().splitlines() if l.strip()]
print('Total examples', len(examples))
mismatches=0
mismatch_examples=[]
for ex in examples:
    pred=extract_predicate(ex['query'])
    got=pred.intent.value
    expected=ex['expected_intent']
    if got!=expected:
        mismatches+=1
        if len(mismatch_examples)<20:
            mismatch_examples.append((ex['query'], expected, got))
print('mismatches', mismatches)
print('rate', mismatches/len(examples))
print('\nFirst mismatches:')
for q,e,g in mismatch_examples:
    print('-', q, 'expected', e, 'got', g)
