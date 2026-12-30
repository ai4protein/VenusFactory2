"""Check sensitivity to balanced method positions. No terminal data are accepted."""
from copy import copy
import sys

from catalogue import HERE, need, pack, sha

STUDY=HERE.parent/"adaptive-audit"
saved=sys.path[:]
try:
    sys.path.insert(0,str(STUDY))
    import decision_tracks as t
    import independent_score
    import outcome_data
    import policy_contrasts as contrasts
    import rank_data as d
finally:
    sys.path[:]=saved

np=d.np
MASK=np.asarray([key[1]=="judge" for key in t.KEYS],dtype=bool)
OFFSETS=tuple(range(6))


def rotate(reference,k):
    need(type(reference) is d.Reference and type(k) is int and k in OFFSETS)
    rotated=copy(reference)
    rotated.fixed=reference.fixed[k:]+reference.fixed[:k]
    need(len(set(rotated.fixed))==6 and reference.fixed[0]==d.p.INITIAL.rank)
    return rotated


def original_ids(data,k):
    """Convert only indices from the fixed comparison. Leave the controller index unchanged."""
    need(type(k) is int and k in OFFSETS)
    values=data.copy()
    ids=data[MASK,:,:,1:4]
    values[MASK,:,:,1:4]=np.where(ids>=0,(ids+k)%6,-1)
    return values


def verify(z,n):
    need(z.shape==(6,t.COUNT,n,5,14) and z.dtype==np.int16)
    orders=np.array([d.fixed_order("evaluate",j) for j in range(n)],dtype=np.int16)
    for k,row in enumerate(z):
        t.check(row,n,7)
        order=(orders+k)%6
        expected=np.stack((order[:,:5],order[:,1:],np.column_stack((
            np.full(n,-1,dtype=np.int16),order[:,:4]))),axis=-1)
        need(np.all(row[MASK,:,:,1:4]==expected[None,:,:,:]))
        need(np.array_equal(row[~MASK],z[0,~MASK]))
    lo=np.arange(6,dtype=np.int16)[:,None,None]
    for col in (1,2,3):
        begin=1 if col==3 else 0
        values=z[:,0,:,begin:,col]
        need(np.all(np.sort(values,axis=0)==lo))


def runs(block,programs,reference,bank,scalar=False):
    need(type(bank) is d.Support and bank.pool==7)
    histories=[]
    for k in OFFSETS:
        ref=rotate(reference,k)
        actions=t.generate(block,programs,ref,bank,scalar)
        histories.append(original_ids(actions,k))
    z=np.stack(histories)
    verify(z,bank.n)
    return z


def commitment(group,block,k,plan):
    need(group in ("proteomics","classes") and k in OFFSETS)
    return sha(pack([group,block,k,plan]))


def encode(group,block,batch,plan):
    verify(batch,batch.shape[2])
    entries=[t.encode(block,z,commitment(group,block,k,plan),7) for k,z in enumerate(batch)]
    return dict(group=group,block=block,plan=plan,series=entries)


def decode(item,group,block,n,plan):
    need(set(item)=={"group","block","plan","series"} and len(item["series"])==6)
    need((item["group"],item["block"],item["plan"])==(group,block,plan))
    z=np.stack([t.decode(data,commitment(group,block,k,plan),block,n,7)
                for k,data in enumerate(item["series"])])
    verify(z,n)
    return z
