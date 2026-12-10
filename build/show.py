"""Print glyphs from a source file side by side: python3 build/show.py FILE name name ..."""
import sys
def load(path):
    gl={};cur=None
    for line in open(path):
        line=line.rstrip('\n')
        if line.startswith('@'):
            parts=line[1:].split();cur=parts[0];gl[cur]={'head':parts[1:],'rows':[]}
        elif cur and line and line[0] in ' _':
            gl[cur]['rows'].append(line)
    return gl
def show(gl,names,per=10):
    for i in range(0,len(names),per):
        grp=[n for n in names[i:i+per] if n in gl]
        tops=[];
        for n in grp:
            rows=gl[n]['rows'];b=[k for k,r in enumerate(rows) if r[0]=='_'][0];tops.append((b,len(rows)-b-1))
        up=max(t[0] for t in tops);dn=max(t[1] for t in tops)
        print('  '.join(n[:max(len(gl[n]['rows'][0])-1,1)].ljust(len(gl[n]['rows'][0])-1) for n in grp))
        for y in range(up,-dn-1,-1):
            out=[]
            for n,(b,d) in zip(grp,tops):
                rows=gl[n]['rows'];w=len(rows[0])-1;k=b-y
                r=rows[k][1:] if 0<=k<len(rows) else '.'*w
                out.append(r.replace('.',' ').replace('#','█') if '--raw' not in sys.argv else r)
            print(('|' if y==0 else ' ')+'  '.join(out))
        print()
if __name__=='__main__':
    gl=load(sys.argv[1]);names=[a for a in sys.argv[2:] if not a.startswith('--')]
    if names==['all']: names=list(gl)
    show(gl,names)
