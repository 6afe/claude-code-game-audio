"""Attach real artifacts to each required check. No default acceptance or empty cells."""
import argparse,json,hashlib,tempfile
from pathlib import Path

def evidence_rows(root):
    lines=(root/'README.md').read_text('utf8').split('### Required evidence',1)[1].splitlines()
    return [l.split('|')[1].strip() for l in lines if l.endswith('| pending | pending |')]

def verify(record,names):
    base=record.parent.resolve()
    data=json.loads(record.read_text('utf8'))
    if set(data)!=set(names) or not names:raise ValueError('missing or unexpected evidence row')
    for k in names:
        row=data[k]
        value=row.get('measured')
        if not isinstance(value,str) or value.strip().lower() in {'','pending','tbd','n/a','pass','ok','none','unknown'} or row.get('accepted') is not True:
            raise ValueError(k+' unresolved')
        p=(base/row['artifact']).resolve()
        if not p.is_relative_to(base) or not p.is_file() or p.stat().st_size<8 or p==record.resolve():
            raise ValueError(k+' invalid artifact')
        if hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:raise ValueError(k+' stale evidence')
    return len(names)

def main():
    a=argparse.ArgumentParser()
    a.add_argument('record',type=Path,nargs='?')
    a.add_argument('--init',action='store_true')
    a.add_argument('--self-test',action='store_true')
    args=a.parse_args()
    names=evidence_rows(Path(__file__).resolve().parents[1])
    if not names:raise ValueError('no contract found')
    if args.self_test:
        with tempfile.TemporaryDirectory() as temp:
            f=Path(temp)/'fixture.txt'
            f.write_bytes(b'test-data-only')
            record=f.with_suffix('.json')
            d={n:dict(measured='fixture 1',accepted=True,artifact=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for n in names}
            record.write_text(json.dumps(d))
            verify(record,names)
            for invalid in [{}, {**d,names[0]:{**d[names[0]],'measured':' '}},{**d,names[0]:{**d[names[0]],'accepted':False}},d]:
                if invalid is d:f.write_bytes(b'tampered-data')
                record.write_text(json.dumps(invalid))
                try:verify(record,names)
                except ValueError:continue
                raise RuntimeError('invalid evidence accepted')
        print('PASS missing, blank, refused, stale')
    elif args.init:
        with args.record.open('x',encoding='utf8') as file:
            json.dump({k:dict(measured='',artifact='',sha256='',accepted=False) for k in names},file,indent=2)
    elif args.record:
        print(verify(args.record,names),'rows intact. Human review and domain tests remain required.')
    else:a.error('supply record')
if __name__=='__main__':main()
