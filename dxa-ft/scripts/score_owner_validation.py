"""Package explicit semantic judgments; never infer correctness from keywords."""
import argparse
from datetime import datetime, timezone
from semantic_context_qa import ROOT, read, save, sha
from resume_owner_approved import RUN, PRIOR, report


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--version',type=int,choices=[4,5],required=True)
    args=parser.parse_args()
    v=args.version
    out=ROOT/f'data/evaluation/validation_v{v}'
    decisions=read(RUN/f'validation_v{v}_review_decisions.json')
    evidence={r['case_id']:r for r in read(PRIOR/'validation_source_evidence.json')['records']}
    rubric=read(RUN/'evaluation_clarifications_v1.json')
    views={}
    for view,filename in [('original','validation_results.json'),('clarified','clarified_validation_results.json')]:
        results=read(out/filename)
        reviews=decisions[view]
        assert len(results)==len(reviews)==6
        assert {r['case_id'] for r in results}==set(reviews)==set(evidence)
        records=[]
        for row in results:
            cid=row['case_id']
            review=reviews[cid]
            assert all(isinstance(review[k],bool) for k in ['correct','serious_hallucination','broken_or_off_topic'])
            assert review['finding'].strip()
            if review['correct']:
                assert not review['serious_hallucination'] and not review['broken_or_off_topic']
            ev=evidence[cid]
            from pathlib import Path
            from semantic_context_qa import SOURCE
            source=Path(ev['source_path']).resolve()
            assert source.is_relative_to(SOURCE.resolve())
            assert sha(source)==ev['source_sha256']
            records.append({'case_id':cid,**review,'source_sha256':ev['source_sha256'],
                            'source_timestamps':rubric['records'][cid]['source_timestamps'],
                            'output_file':filename,'output_sha256':sha(out/filename),
                            'terminated_with_eos':row['terminated_with_eos'],'generated_tokens':row['generated_tokens']})
        correct=sum(r['correct'] for r in records)
        serious=sum(r['serious_hallucination'] for r in records)
        broken=sum(r['broken_or_off_topic'] for r in records)
        views[view]={'total':6,'correct':correct,'serious_hallucination_records':serious,
                     'broken_or_off_topic_records':broken,
                     'quality_status':'PASS' if correct==6 and serious==0 and broken==0 else 'FAIL',
                     'records':records}
    passed=all(r['quality_status']=='PASS' for r in views.values())
    result={'execution_status':'PASS','quality_status':'PASS' if passed else 'FAIL',
            'review_type':'Explicit source-grounded AI assessment; not independent expert verification',
            'acceptance':{'required_correct':6,'allowed_serious_hallucinations':0,'allowed_broken':0},
            'original_v3_scores_modified':False,'views':views,
            'cycle':v-2,'maximum_cycles':3,'stage_8_started':False,'test_used':False,
            'clarified_view_note':'Four unchanged prompts reuse original outputs; two use owner-approved questions, without answers in prompt.',
            'limitations':'Six validation cases do not establish production readiness. Both views reported; no replacement or retroactive change of original scores.'}
    save(out/'dual_semantic_scores.json',result)
    next_action=('Stop before Stage 8 for owner review.' if passed else
                 'Return to source-separated remediation; final permitted cycle remains.' if v==4 else
                 'Stop: all three remediation cycles used; owner review required before any further cycle. Stage 8 blocked.')
    summary='; '.join(f"{key}: {x['correct']}/6 accepted, {x['serious_hallucination_records']} serious, {x['broken_or_off_topic_records']} broken" for key,x in views.items())
    report(f'validation_v{v}_scoring',f'Stage 7 / V{v} dual validation scoring',result['quality_status'],
           '6 original and 6 clarified-view answers (8 unique generations)',summary,
           'Acceptance gate failed' if not passed else 'None within six-case evaluation',next_action,
           'Each output reviewed against full source context and the versioned rubric. Original and clarified scores separate.\n\n'+str(result))
    print(summary)


if __name__=='__main__': main()
