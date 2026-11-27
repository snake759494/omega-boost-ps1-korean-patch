from nav import *
def go(tag,keys,wait=150,base='kmenu.state'):
    e(cmd='load',path=st(base)); e.run(30)
    for k in keys:
        if isinstance(k,int): e.run(k)
        else: e.tap(k,4,wait)
    e.run(60); shot(tag)
