import sys; sys.path.insert(0,"../tt")
import kit; E,A=kit.variant("M")
import terrain3,terrain3_compare
sys.modules["terrain3.expect"]=E;terrain3.expect=E;terrain3_compare.area=A;sys.modules["terrain3_compare.area"]=A
import test_terrain3_checker as T
J=E.joints
def spy(r,s):
    for k,(p,z,b) in r.items(): print(k,z.buried,z.meets,p[:2].round(2).tolist(),p[-2:].round(2).tolist(),b[:3])
    return J(r,s)
E.joints=spy
for d in(.6,.9): print(d,[(p.route,p.detail) for p in T.HiddenFloors().underpass(d)["problems"]])
