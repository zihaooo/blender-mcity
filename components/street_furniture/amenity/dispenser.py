"""Newspaper dispenser of the town streets. Dimensions in metres."""


def dispenser(o):
    o.box('case','green_dark',(0,0,.503),(.491,.448,1.006))
    o.box('lid','slate',(0,0,1.028),(.506,.463,.055))
    o.box('door','iron',(0,.229,.643),(.411,.014,.614))
    o.box('display','trim',(0,.239,.164),(.377,.012,.191))
    o.box('handle','metal',(0,.257,.858),(.173,.046,.053))
    for verts,_ in o.parts.values():
        verts[:] = [(u,v,w*.91) for u,v,w in verts]
