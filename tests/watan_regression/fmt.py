import json,sys
d=json.load(open(sys.argv[1]))
o=[]
for x in d['results']:
    o.append('%s | %s | %ss | %s | %s\n  Q: %s\n  A: %s\n'%(x['id'],x['code'],x['sec'],x['model'],x['src'],x['q'][:90],' '.join((x['answer'] or '').split())[:520]))
o.append('--- ROBUSTNESS')
for x in d['robust']:
    o.append('%s | %s | code=%s | %ss'%(x['id'],x['desc'],x['code'],x['sec']))
o.append('--- CONSISTENCY identical: %s'%(len(set(d['consistency']))==1))
o.append('--- CONCURRENCY '+json.dumps(d['concurrency']))
o.append('--- LATENCY '+json.dumps(d['latency']))
o.append('--- LEAKS '+json.dumps(d['leak']))
open(sys.argv[2],'w').write('\n'.join(o))
