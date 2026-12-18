import random
from .config import TACTICS

def clamp(v, lo=0, hi=100):
    return max(lo, min(hi, int(round(v))))

def player_ovr(p):
    if p["position"] == "G":
        return round((p["defense"] * .35 + p["physical"] * .20 + p["special"] * .20 + p["attack"] * .05 + p["playmaking"] * .20))
    return round(p["attack"]*.28 + p["defense"]*.20 + p["playmaking"]*.22 + p["physical"]*.18 + p["special"]*.12)

def team_strength(players):
    skaters=[p for p in players if p["position"]!="G"]
    goalies=[p for p in players if p["position"]=="G"]
    if not skaters or not goalies: return 45
    skater=sum(player_ovr(p) * (1-p["fatigue"]/250) * (.85+p["form"]/400) for p in skaters)/len(skaters)
    goalie=sum(player_ovr(p) * (1-p["fatigue"]/300) for p in goalies)/len(goalies)
    return skater*.78+goalie*.22

def train(players, kind):
    changed=[]
    for p in players:
        if kind=="recovery":
            p["fatigue"]=clamp(p["fatigue"]-12)
            continue
        key={"attack":"attack","defense":"defense","physical":"physical","special":"special"}[kind]
        gain=2 if p["age"]>28 else (3 if p["potential"]>=p["ovr"]+8 else 2)
        p[key]=clamp(p[key]+gain)
        p["fatigue"]=clamp(p["fatigue"]+(6 if kind=="physical" else 3))
        changed.append(p["name"])
    return changed

def simulate(home_players, away_strength, tactics, seed):
    rng=random.Random(seed)
    home=team_strength(home_players)
    tempo=TACTICS["tempo"][tactics["tempo"]]
    press=TACTICS["press"][tactics["press"]]
    risk=TACTICS["risk"][tactics["risk"]]
    attack_mod=tempo[1]+press[1]+risk[1]
    home += tempo[1]*.7 + press[1]*.6 + risk[1]*.7 + 2.0
    away=away_strength
    periods=[]; hs=as_=0; hshots=ashots=0
    for period in range(1,4):
        hshot=max(3, round(rng.gauss(away/7.2 + attack_mod*.18, 2.1)))
        ashot=max(3, round(rng.gauss(home/7.7 - attack_mod*.12, 2.1)))
        hprob=max(.035,min(.16,.075+(home-away)/950 + attack_mod*.002))
        aprob=max(.035,min(.16,.075+(away-home)/950 - attack_mod*.001))
        hg=sum(1 for _ in range(hshot) if rng.random()<hprob)
        ag=sum(1 for _ in range(ashot) if rng.random()<aprob)
        hs+=hg; as_+=ag; hshots+=hshot; ashots+=ashot
        periods.append((hg,ag,hshot,ashot))
    if hs==as_:
        if rng.random() < home/(home+away): hs+=1
        else: as_+=1
    return {"home":hs,"away":as_,"periods":periods,"home_shots":hshots,"away_shots":ashots,"seed":seed,
            "strength":round(home,1),"opponent_strength":round(away,1)}
