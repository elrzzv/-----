"""Independent recursive descent, stack evaluator, deterministic corpus and logs."""
from pathlib import Path
import argparse, hashlib, json, os, platform, random, subprocess, sys
from datetime import datetime, timezone

BASE=Path(__file__).resolve().parents[1]
RUNTIME=BASE/'среды'/'refal-bootstrap'
SNO=BASE/'среды/snobol4-windows/SNOBOL4/2.3.5/bin/snobol4.exe'
ATOMS='0123456789xy'

def parse(s):
    pos=0
    def expr():
        nonlocal pos
        if pos==len(s): raise ValueError('missing operand')
        c=s[pos]; pos+=1
        if c in ATOMS: return c
        if c!='(': raise ValueError('bad token')
        left=expr()
        if pos==len(s) or s[pos] not in '+*': raise ValueError('missing operator')
        op=s[pos]; pos+=1
        right=expr()
        if pos==len(s) or s[pos]!=')': raise ValueError('missing closing bracket')
        pos+=1
        return op,left,right
    t=expr()
    if pos!=len(s): raise ValueError('extra input')
    return t

def infix(t):
    return t if isinstance(t,str) else '('+infix(t[1])+t[0]+infix(t[2])+')'

def val(t,x,y):
    if isinstance(t,str): return {'x':x,'y':y}[t] if t in 'xy' else int(t)
    a,b=val(t[1],x,y),val(t[2],x,y)
    return a+b if t[0]=='+' else a*b

def stack_eval(s,x,y):
    st=[]
    for tok in s.split(' '):
        if tok in ['+','*']:
            if len(st)<2: raise ValueError('stack underflow')
            b,a=st.pop(),st.pop(); st.append(a+b if tok=='+' else a*b)
        elif len(tok)==1 and tok in ATOMS:
            st.append({'x':x,'y':y}[tok] if tok in 'xy' else int(tok))
        else: raise ValueError('bad postfix token')
    if len(st)!=1: raise ValueError('bad final stack')
    return st[0]

def postfix_tree(s):
    st=[]
    for tok in s.split(' '):
        if tok in ['+','*']:
            b,a=st.pop(),st.pop(); st.append((tok,a,b))
        else: st.append(tok)
    if len(st)!=1: raise ValueError('bad postfix tree')
    return st[0]

def reduced(t):
    if isinstance(t,str): return True
    op,a,b=t
    return reduced(a) and reduced(b) and (a!='0' and b!='0' if op=='+' else a not in ['0','1'] and b not in ['0','1'])

def corpus():
    fixed=['x','0','(x+0)','(0+x)','(x*1)','(1*x)','(x*0)','(0*x)',
           '((x+0)*(1*(2+3)))','((x*y)+(0*x))','(2+3)','((x+y)*0)','(1*0)',
           '', 'x+y','(x+)','(0*(x+))','(x+y','(x+y))','z','(x/y)','12','(x)','(x +y)','(x+y)z',
           '(0+0)','(0*1)','(1*1)','((0+0)*(x+y))','x\t','(x\x00+y)']
    by_n=[list('01xy')]
    for n in range(1,4):
        by_n.append(['('+a+op+b+')' for i in range(n) for a in by_n[i] for b in by_n[n-1-i] for op in '+*'])
    rng=random.Random(20261130)
    def randexpr(depth):
        if depth==0 or rng.random()<.32: return rng.choice(ATOMS)
        return '('+randexpr(depth-1)+rng.choice('+*')+randexpr(depth-1)+')'
    generated=[randexpr(rng.randrange(1,9)) for _ in range(1600)]
    mutated=[]
    for s in generated:
        p=rng.randrange(len(s)+1)
        mutated.extend([s[:p]+rng.choice('()+*/z ')+s[p:],s[:p]+s[p+1:]])
    deep=[]
    for n in [8,16,32,64,128]:
        left=right='x'
        for _ in range(n): left='('+left+'+0)'; right='(1*'+right+')'
        deep.extend([left,right])
    # Keep duplicates: groups document coverage, not a count of unique inputs.
    return [('fixed',s) for s in fixed]+[('exhaustive',s) for row in by_n for s in row]+[('random',s) for s in generated]+[('mutation',s) for s in mutated]+[('deep',s) for s in deep]

def commands():
    return {'refal':[str(BASE/'программы/transform.exe')],
            'snobol4':[str(SNO),'-b',str(BASE/'программы/transform.sno')]}

def run(cmd,lines,timeout=120):
    p=subprocess.run(cmd,input=('\n'.join(lines)+'\n').encode('ascii'),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,cwd=BASE)
    if p.returncode:
        diag=BASE/'служебное/runtime_diagnostics';diag.mkdir(exist_ok=True)
        (diag/'failed_stdout.bin').write_bytes(p.stdout)
        (diag/'failed_stderr.bin').write_bytes(p.stderr)
        n=len(p.stdout.splitlines())
        (diag/'failed.json').write_text(json.dumps({'command':cmd,'returncode':p.returncode,'hex':hex(p.returncode),'output_lines':n,'input_count':len(lines),'near_inputs':lines[max(0,n-2):n+3]},ensure_ascii=False,indent=2),encoding='utf-8')
        raise RuntimeError((p.returncode,n,p.stderr.decode(errors='replace')))
    out=p.stdout.decode('ascii').splitlines()
    if len(out)!=len(lines): raise AssertionError(f'{cmd}: expected {len(lines)} lines, got {len(out)}, stderr={p.stderr[:400]!r}, first={out[:5]}')
    return out,p.stderr.decode(errors='replace')

def main():
    out=BASE/'результаты'; out.mkdir(exist_ok=True)
    rows=corpus(); inputs=[s for _,s in rows]
    (out/'inputs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    parsed=[]
    for s in inputs:
        try: parsed.append(parse(s))
        except ValueError: parsed.append(None)
    results={}; errors={}
    for name,cmd in commands().items(): results[name],errors[name]=run(cmd,inputs)
    failures=[]; logs=[]
    environments=[(-2,3),(0,0),(1,-1),(4,2),(7,-5)]
    golden={'x':'x\tx','0':'0\t0','(x+0)':'x\tx','(0+x)':'x\tx',
            '(x*1)':'x\tx','(1*x)':'x\tx','(x*0)':'0\t0','(0*x)':'0\t0',
            '((x+0)*(1*(2+3)))':'(x*(2+3))\tx 2 3 + *',
            '((x*y)+(0*x))':'(x*y)\tx y *','(2+3)':'(2+3)\t2 3 +',
            '((x+y)*0)':'0\t0','(1*0)':'0\t0'}
    for i,((group,s),t) in enumerate(zip(rows,parsed)):
        outputs={n:r[i] for n,r in results.items()}
        problems=[]
        if len(set(outputs.values()))!=1: problems.append('implementations disagree')
        for name,a in outputs.items():
            try:
                if s in golden and a!=golden[s]: raise ValueError('manual oracle mismatch')
                if t is None:
                    if a!='ERROR': raise ValueError('invalid input accepted')
                else:
                    normalized,post=a.split('\t')
                    u=parse(normalized)
                    if infix(u)!=normalized: raise ValueError('noncanonical printing')
                    if not reduced(u): raise ValueError('reduction rule remains')
                    if postfix_tree(post)!=u: raise ValueError('postfix describes different tree')
                    for x,y in environments:
                        if val(t,x,y)!=val(u,x,y) or val(u,x,y)!=stack_eval(post,x,y): raise ValueError('value mismatch')
            except Exception as e: problems.append(f'{name}: {e}')
        rec={'id':i,'group':group,'input':s,'valid':t is not None,'outputs':outputs,'issues':problems}
        logs.append(rec)
        if problems: failures.append(rec)
    # Idempotence is verified by another actual batch execution of each language.
    valid_outputs=[results['refal'][i].split('\t')[0] for i,t in enumerate(parsed) if t is not None]
    for name,cmd in commands().items():
        repeated,_=run(cmd,valid_outputs)
        expected=[results[name][i] for i,t in enumerate(parsed) if t is not None]
        if repeated!=expected: failures.append({'idempotence':name})
    date_cases = [
        ('08.01.2026', '2026, 01, 08'),
        ('31.06.2026', 'ERROR'),
        ('29.02.1900', 'ERROR'),
        ('29.02.2000', '2000, 02, 29'),
        ('29.02.2024', '2024, 02, 29'),
        ('29.02.2026', 'ERROR'),
        ('00.00.0000', 'ERROR'),
        ('01.01.0000', 'ERROR'),
        ('01.01.0001', '0001, 01, 01'),
        ('31.12.9999', '9999, 12, 31'),
        ('30.04.2026', '2026, 04, 30'),
        ('31.04.2026', 'ERROR'),
        ('01.13.2026', 'ERROR'),
        ('00.01.2026', 'ERROR'),
        ('8.01.2026', 'ERROR'),
        ('08.1.2026', 'ERROR'),
        ('08/01/2026', 'ERROR'),
        ('08.01.2026x', 'ERROR'),
        ('', 'ERROR'),
        (' 08.01.2026', 'ERROR'),
        ('08.01.2026 ', 'ERROR'),
    ]
    dates = [s for s, _ in date_cases]
    date_expected = [a for _, a in date_cases]
    date_out,_=run([str(SNO),'-b',str(BASE/'программы/dates.sno')],dates)
    if date_out!=date_expected: raise AssertionError(('date oracle mismatch',date_out))
    (out/'dates.json').write_text(json.dumps(list(zip(dates,date_out)),ensure_ascii=False,indent=2),encoding='utf-8')
    assignment=subprocess.run([str(SNO),'-b',str(BASE/'программы/assignments.sno')],capture_output=True,timeout=10)
    if assignment.stdout.decode('ascii').splitlines()!=['conditional=old','immediate=a']: raise AssertionError('assignment example')
    (out/'assignments.txt').write_bytes(assignment.stdout)
    with (out/'checks.jsonl').open('w',encoding='utf-8') as f:
        for r in logs: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    groups={g:{'total':sum(k==g for k,s in rows),'valid':sum(k==g and t is not None for (k,s),t in zip(rows,parsed))} for g,_ in rows}
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (BASE/'программы').glob('*') if p.suffix in ['.ref','.sno','.exe','.dll']}
    summary={'utc':datetime.now(timezone.utc).isoformat(),'python':sys.version,'os':platform.platform(),
             'groups':groups,'total':len(rows),'unique_inputs':len(set(inputs)),
             'valid':sum(t is not None for t in parsed),'invalid':sum(t is None for t in parsed),
             'semantic_assignments_per_valid':len(environments),'idempotence_per_language':len(valid_outputs),
             'failures':len(failures),'failure_examples':failures[:10],'stderr':errors,'sha256':hashes}
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:summary[k] for k in ['groups','total','valid','invalid','failures']},ensure_ascii=False,indent=2))
    if failures: raise SystemExit(1)

if __name__=='__main__': main()
