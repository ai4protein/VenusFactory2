"""Binomial planning scenarios, conditional on equal independent exposure."""
from math import comb


def shortfall(n,p):
    return sum(comb(n,k)*p**k*(1-p)**(n-k) for k in range(6))


if __name__=="__main__":
    for n in (60,120,180,240,300,360,420,480):
        print(n,*[f"{shortfall(n,p):.6f}" for p in (0.025,0.05,0.10)])
