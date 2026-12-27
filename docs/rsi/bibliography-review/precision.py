"""Design arithmetic only. Never treats replay units as independent observations."""
from math import ceil, sqrt
from statistics import NormalDist


def maximum_se(m, effect=2.0):
    if type(m) is not int or m<1 or not 0<effect<=100:
        raise ValueError("design")
    z = NormalDist().inv_cdf
    return effect/(z(1-.025/m)+z(1-.10/m))


def scenarios(m):
    se = maximum_se(m)
    return dict(maximum_se=se, independent_units={str(s):ceil((s/se)**2) for s in (1,2,5,10,20)},
                maximum_sd={str(n):se*sqrt(n) for n in (1,6,12,24,48,80,160,640,1280)})


if __name__=="__main__":
    for m in (8,28,56):
        print(m,scenarios(m))
