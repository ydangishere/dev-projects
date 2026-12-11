"""Run original six validation prompts plus only the two changed owner prompts.

Reuse the four identical original generations in the clarified six-case view.
No prompt includes answers, evidence, retrieval or other few-shot material.
"""
import argparse
import copy
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from semantic_context_qa import ROOT, read, save, sha
from resume_owner_approved import RUN, report


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--version', type=int, choices=[4,5], required=True)
    args=parser.parse_args()
    v=args.version
    out=ROOT/f'data/evaluation/validation_v{v}'
    assert not out.exists()
    training=read(ROOT/f'outputs/dxa-ft-v{v}/training_summary.json')
    assert training['execution_status']=='PASS'
    dataset=ROOT/f'data/splits/dataset_v{v}'
    manifest=read(dataset/'build_manifest.json')
    assert manifest['quality_status']=='PASS' and manifest['training_authorized']
    assert sha(dataset/'train.jsonl')==manifest['train_sha256']
    assert sha(dataset/'validation.jsonl')==manifest['held_out_hashes']['validation']
    decisions=read(RUN/'evaluation_clarifications_v1.json')['owner_decisions']
    for d in decisions.values(): assert sha(ROOT/d['owner_file'])==d['sha256']
    rows=[json.loads(l) for l in (dataset/'validation.jsonl').read_text(encoding='utf-8-sig').splitlines()]
    assert len(rows)==6 and len({r['case_id'] for r in rows})==6
    out.mkdir(exist_ok=False)
    save(out/'evaluation_protocol.json', {'owner_rubric':str((RUN/'evaluation_clarifications_v1.json').relative_to(ROOT)),
         'original_prompts_unchanged':True,'clarified_prompt_ids':['C59','C77'],
         'identical_prompt_outputs_reused':['C64','C79','C40','C117'],
         'decoding':{'do_sample':False,'max_new_tokens':512},'test_used':False,
         'training_answers_in_prompt':False,'source_retrieval':False,'stage_8_started':False})
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
    from peft import PeftModel
    started=time.perf_counter()
    adapter=ROOT/f'outputs/dxa-ft-v{v}/best_adapter'
    tok=AutoTokenizer.from_pretrained(adapter,local_files_only=True,trust_remote_code=False)
    quant=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_compute_dtype=torch.bfloat16,bnb_4bit_use_double_quant=True)
    base=AutoModelForCausalLM.from_pretrained(ROOT/'models/Qwen2.5-3B-Instruct',quantization_config=quant,
          device_map={'':0},torch_dtype=torch.bfloat16,local_files_only=True,trust_remote_code=False)
    model=PeftModel.from_pretrained(base,adapter,is_trainable=False)
    model.eval()
    model.config.use_cache=True
    assert not any(p.requires_grad for p in model.parameters())
    torch.cuda.reset_peak_memory_stats()

    def generate(row, question, reference, mode):
        messages=copy.deepcopy(row['messages'][:-1])
        assert [m['role'] for m in messages]==['system','user']
        messages[-1]['content']=question
        prompt=tok.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
        inp=tok(prompt,return_tensors='pt',add_special_tokens=False).to('cuda')
        torch.cuda.synchronize()
        start=time.perf_counter()
        with torch.inference_mode():
            output=model.generate(**inp,max_new_tokens=512,do_sample=False,pad_token_id=tok.eos_token_id)
        torch.cuda.synchronize()
        tokens=output[0,inp['input_ids'].shape[1]:]
        answer=tok.decode(tokens,skip_special_tokens=True).strip()
        assert answer and len(tokens)>0
        result={'case_id':row['case_id'],'question':question,'ground_truth':reference,
                'fine_tuned_answer':answer,'generated_tokens':len(tokens),'terminated_with_eos':int(tokens[-1])==tok.eos_token_id,
                'latency_seconds':time.perf_counter()-start,'mode':mode}
        save(out/f'{mode}_{row["case_id"]}.json',result)
        print(json.dumps(result,ensure_ascii=False),flush=True)
        return result

    originals=[generate(r,r['question'],r['answer'],'original') for r in rows]
    save(out/'validation_results.json',originals)
    clarified=[]
    for row,original in zip(rows,originals):
        cid=row['case_id']
        if cid in decisions:
            d=decisions[cid]
            clarified.append(generate(row,d['approved_question'],d['approved_answer'],'clarified'))
        else:
            reused=copy.deepcopy(original)
            reused['mode']='clarified_view_identical_original_prompt'
            reused['reused_from']=f'original_{cid}.json'
            clarified.append(reused)
    save(out/'clarified_validation_results.json',clarified)
    save(out/'inference_summary.json',{'execution_status':'PASS','original_records':6,'clarified_records':6,
        'new_generations':8,'identical_prompt_outputs_reused':4,'test_used':False,
        'best_epoch':training['best_epoch'],'duration_seconds':time.perf_counter()-started,
        'peak_allocated_vram_gib':torch.cuda.max_memory_allocated()/1024**3,'semantic_quality':'NOT SCORED'})
    report(f'validation_v{v}_inference',f'Stage 7 / V{v} validation','NOT VERIFIED - SEMANTIC SCORING PENDING',
           '6 original prompts; 2 owner-clarified prompts','8 generations; 6 original and 6 clarified-view results',
           'Semantic acceptance pending','Score both six-case views against source evidence; retain original scores.',
           'Four clarified-view prompts are identical and reuse their original deterministic outputs. Two changed prompts use owner-approved question only, never answer. Evaluation used the best validation-loss adapter; no held-out test.')


if __name__=='__main__': main()
