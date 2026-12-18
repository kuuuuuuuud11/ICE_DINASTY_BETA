import sqlite3, json, random, time
from .config import DB_PATH, CLUBS, START_BUDGET, LEAGUE_NAME
from .engine import player_ovr

def connect():
    con=sqlite3.connect(DB_PATH)
    con.row_factory=sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    with connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS managers(user_id INTEGER PRIMARY KEY, name TEXT NOT NULL, club_id INTEGER UNIQUE, reputation INTEGER DEFAULT 50, rating INTEGER DEFAULT 1000, created_at INTEGER);
        CREATE TABLE IF NOT EXISTS clubs(id INTEGER PRIMARY KEY, name TEXT UNIQUE, budget INTEGER, wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0, points INTEGER DEFAULT 0, gf INTEGER DEFAULT 0, ga INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS players(id INTEGER PRIMARY KEY, club_id INTEGER, name TEXT, position TEXT, age INTEGER, attack INTEGER, defense INTEGER, playmaking INTEGER, physical INTEGER, special INTEGER, potential INTEGER, form INTEGER DEFAULT 70, morale INTEGER DEFAULT 70, fatigue INTEGER DEFAULT 10, salary INTEGER DEFAULT 500000, FOREIGN KEY(club_id) REFERENCES clubs(id));
        CREATE TABLE IF NOT EXISTS settings(user_id INTEGER PRIMARY KEY, tempo TEXT DEFAULT 'normal', press TEXT DEFAULT 'normal', risk TEXT DEFAULT 'balanced');
        CREATE TABLE IF NOT EXISTS matches(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, opponent_id INTEGER, home INTEGER, away INTEGER, periods TEXT, shots_for INTEGER, shots_against INTEGER, seed INTEGER, created_at INTEGER, UNIQUE(user_id, seed));
        CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, delta INTEGER, reason TEXT, created_at INTEGER);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, action TEXT, detail TEXT, created_at INTEGER);
        ''')
        if c.execute("SELECT COUNT(*) FROM clubs").fetchone()[0]==0:
            for n in CLUBS: c.execute("INSERT INTO clubs(name,budget) VALUES(?,?)",(n,START_BUDGET))
            rng=random.Random(44)
            first=c.execute("SELECT id FROM clubs ORDER BY id").fetchall()
            names=["Алексей Воронов","Максим Серов","Никита Громов","Илья Ковалёв","Даниил Миронов","Артём Белый","Егор Лебедев","Кирилл Орлов","Матвей Волков","Роман Зайцев","Павел Фомин","Тимур Егоров","Станислав Белов","Михаил Соколов","Денис Климов","Антон Морозов","Владислав Романов","Иван Петров","Сергей Котов","Ярослав Смирнов"]
            for club in first:
                cid=club["id"]
                for i in range(20):
                    pos="G" if i in (18,19) else ["LW","C","RW","LD","RD"][(i-1)%5]
                    base=rng.randint(65,84)
                    vals=[max(45,min(95,base+rng.randint(-8,8))) for _ in range(5)]
                    age=rng.randint(19,33)
                    c.execute("INSERT INTO players(club_id,name,position,age,attack,defense,playmaking,physical,special,potential,salary) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (cid,names[i],pos,age,*vals,rng.randint(75,95),rng.randint(300000,900000)))
        c.commit()

def rowdict(r): return dict(r) if r else None

def manager(uid):
    with connect() as c: return rowdict(c.execute("SELECT * FROM managers WHERE user_id=?",(uid,)).fetchone())

def create_manager(uid,name,club_id):
    with connect() as c:
        c.execute("INSERT INTO managers(user_id,name,club_id,created_at) VALUES(?,?,?,?)",(uid,name,club_id,int(time.time())))
        c.execute("INSERT OR IGNORE INTO settings(user_id) VALUES(?)",(uid,))
        c.execute("INSERT INTO audit(user_id,action,detail,created_at) VALUES(?,?,?,?)",(uid,"registration",f"club={club_id}",int(time.time())))
        c.commit()

def get_clubs():
    with connect() as c: return [rowdict(x) for x in c.execute("SELECT * FROM clubs ORDER BY name")]

def players(club_id):
    with connect() as c: return [rowdict(x) for x in c.execute("SELECT * FROM players WHERE club_id=? ORDER BY position, attack DESC",(club_id,))]

def club(cid):
    with connect() as c: return rowdict(c.execute("SELECT * FROM clubs WHERE id=?",(cid,)).fetchone())

def settings(uid):
    with connect() as c:
        r=c.execute("SELECT * FROM settings WHERE user_id=?",(uid,)).fetchone()
        return rowdict(r)

def set_setting(uid,key,value):
    if key not in ("tempo","press","risk"): return
    with connect() as c: c.execute(f"UPDATE settings SET {key}=? WHERE user_id=?",(value,uid)); c.commit()

def apply_training(uid,kind):
    from .engine import train
    m=manager(uid); ps=players(m["club_id"])
    train(ps,kind)
    with connect() as c:
        for p in ps:
            c.execute("UPDATE players SET attack=?,defense=?,playmaking=?,physical=?,special=?,fatigue=? WHERE id=?",
             (p["attack"],p["defense"],p["playmaking"],p["physical"],p["special"],p["fatigue"],p["id"]))
        c.execute("INSERT INTO audit(user_id,action,detail,created_at) VALUES(?,?,?,?)",(uid,"training",kind,int(time.time())))
        c.commit()
    return len(ps)

def table():
    with connect() as c: return [rowdict(x) for x in c.execute("SELECT * FROM clubs ORDER BY points DESC,(gf-ga) DESC,wins DESC,name")]

def simulate_for(uid,opponent_id):
    from .engine import simulate
    m=manager(uid); own=club(m["club_id"]); opp=club(opponent_id); ps=players(own["id"]); st=settings(uid)
    seed=int(time.time_ns()%(2**31-1))
    result=simulate(ps,random.Random(opponent_id*97+seed).randint(68,82),st,seed)
    with connect() as c:
        # Transaction + unique seed prevent accidental duplicate result commits.
        c.execute("BEGIN IMMEDIATE")
        c.execute("INSERT INTO matches(user_id,opponent_id,home,away,periods,shots_for,shots_against,seed,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
          (uid,opponent_id,result["home"],result["away"],json.dumps(result["periods"]),result["home_shots"],result["away_shots"],seed,int(time.time())))
        win=result["home"]>result["away"]
        pts=2 if win else 0
        c.execute("UPDATE clubs SET wins=wins+?,losses=losses+?,points=points+?,gf=gf+?,ga=ga+? WHERE id=?",
          (int(win),int(not win),pts,result["home"],result["away"],own["id"]))
        c.execute("UPDATE clubs SET gf=gf+?,ga=ga+? WHERE id=?",(result["away"],result["home"],opponent_id))
        reward=350000 if win else 150000
        c.execute("UPDATE clubs SET budget=budget+? WHERE id=?",(reward,own["id"]))
        c.execute("INSERT INTO ledger(user_id,delta,reason,created_at) VALUES(?,?,?,?)",(uid,reward,"match_reward",int(time.time())))
        c.execute("UPDATE managers SET reputation=MIN(100,reputation+?),rating=rating+? WHERE user_id=?",(2 if win else 0,15 if win else -8,uid))
        for p in ps:
            c.execute("UPDATE players SET fatigue=MIN(100,fatigue+8),form=MIN(100,form+?) WHERE id=?",(2 if win else -2,p["id"]))
        c.execute("INSERT INTO audit(user_id,action,detail,created_at) VALUES(?,?,?,?)",(uid,"match_completed",json.dumps(result),int(time.time())))
        c.commit()
    return result,own["name"],opp["name"]

def free_agents(exclude):
    with connect() as c:
        return [rowdict(x) for x in c.execute("SELECT * FROM players WHERE club_id IS NULL ORDER BY attack DESC LIMIT 10")]

def sign_player(uid,pid):
    m=manager(uid); own=club(m["club_id"])
    with connect() as c:
        p=c.execute("SELECT * FROM players WHERE id=? AND club_id IS NULL",(pid,)).fetchone()
        if not p: return False,"Игрок уже недоступен."
        if own["budget"] < p["salary"]*2: return False,"Недостаточно бюджета. Нужно не менее двух годовых зарплат."
        c.execute("BEGIN IMMEDIATE")
        c.execute("UPDATE players SET club_id=? WHERE id=? AND club_id IS NULL",(own["id"],pid))
        if c.total_changes==0: return False,"Игрок уже подписан другим менеджером."
        c.execute("UPDATE clubs SET budget=budget-? WHERE id=?",(p["salary"]*2,own["id"]))
        c.execute("INSERT INTO audit(user_id,action,detail,created_at) VALUES(?,?,?,?)",(uid,"signing",str(pid),int(time.time())))
        c.commit()
        return True,"Контракт подписан. Списана сумма двух годовых зарплат."
# Seed a small free-agent pool for the beta market.
def seed_free_agents():
    with connect() as c:
        if c.execute("SELECT COUNT(*) FROM players WHERE club_id IS NULL").fetchone()[0] == 0:
            pool=[("Андрей Соколов","C",24,81,73,82,78,75,90,650000),
                  ("Марк Ларионов","LW",22,84,66,74,85,72,93,720000),
                  ("Олег Кравцов","RD",27,68,84,76,80,78,88,610000),
                  ("Пётр Данилов","G",25,55,82,74,83,80,91,800000),
                  ("Глеб Назаров","RW",21,83,65,77,86,70,95,580000)]
            for name,pos,age,a,d,pm,ph,sp,pot,sal in pool:
                c.execute("INSERT INTO players(club_id,name,position,age,attack,defense,playmaking,physical,special,potential,salary) VALUES(NULL,?,?,?,?,?,?,?,?,?,?)",(name,pos,age,a,d,pm,ph,sp,pot,sal))
            c.commit()


def admin_stats():
    """Small operational snapshot for the private admin menu."""
    with connect() as c:
        managers = c.execute("SELECT COUNT(*) FROM managers").fetchone()[0]
        matches = c.execute("SELECT COUNT(*) FROM matches").fetchone()[0]
        clubs = c.execute("SELECT COUNT(*) FROM clubs").fetchone()[0]
        return {"managers": managers, "matches": matches, "clubs": clubs}

# --- Real leagues, verified season data, narrative and manager-to-manager market ---
def init_real_world():
    from .real_data import team_rows, PLAYERS, SEASON
    with connect() as c:
        cols={r[1] for r in c.execute('PRAGMA table_info(managers)')}
        if 'telegram_username' not in cols: c.execute('ALTER TABLE managers ADD COLUMN telegram_username TEXT')
        if 'real_team_id' not in cols: c.execute('ALTER TABLE managers ADD COLUMN real_team_id INTEGER')
        c.executescript('''
        CREATE TABLE IF NOT EXISTS real_teams(id INTEGER PRIMARY KEY AUTOINCREMENT, league TEXT NOT NULL, code TEXT NOT NULL, name TEXT NOT NULL, city TEXT, logo_url TEXT, source TEXT, season TEXT, UNIQUE(league,code));
        CREATE TABLE IF NOT EXISTS real_players(id INTEGER PRIMARY KEY AUTOINCREMENT, league TEXT NOT NULL, team_code TEXT NOT NULL, name TEXT NOT NULL, position TEXT, age INTEGER, source TEXT, season TEXT, status TEXT DEFAULT 'featured', UNIQUE(league,team_code,name));
        CREATE TABLE IF NOT EXISTS story_progress(user_id INTEGER NOT NULL, chapter INTEGER NOT NULL, choice TEXT, resolved_at INTEGER, PRIMARY KEY(user_id,chapter));
        CREATE TABLE IF NOT EXISTS manager_roster(user_id INTEGER NOT NULL, player_id INTEGER NOT NULL, PRIMARY KEY(user_id,player_id));
        CREATE TABLE IF NOT EXISTS trade_offers(id INTEGER PRIMARY KEY AUTOINCREMENT, from_user INTEGER NOT NULL, to_user INTEGER NOT NULL, player_id INTEGER NOT NULL, receive_player_id INTEGER, cash INTEGER DEFAULT 0, status TEXT DEFAULT 'pending', created_at INTEGER NOT NULL);
        ''')
        for league,code,name,city,logo,source in team_rows():
            c.execute('INSERT OR IGNORE INTO real_teams(league,code,name,city,logo_url,source,season) VALUES(?,?,?,?,?,?,?)',(league,code,name,city,logo,source,SEASON))
        for league,code,name,pos,age,source in PLAYERS:
            c.execute('INSERT OR IGNORE INTO real_players(league,team_code,name,position,age,source,season) VALUES(?,?,?,?,?,?,?)',(league,code,name,pos,age,source,SEASON))
        c.commit()

def set_telegram_identity(uid, username):
    with connect() as c:
        c.execute('UPDATE managers SET telegram_username=? WHERE user_id=?',(username.lower() if username else None,uid)); c.commit()

def find_manager_username(username):
    username=(username or '').lstrip('@').lower()
    with connect() as c: return rowdict(c.execute('SELECT * FROM managers WHERE lower(telegram_username)=?',(username,)).fetchone())

def real_teams(league=None):
    with connect() as c:
        if league: rows=c.execute('SELECT * FROM real_teams WHERE league=? ORDER BY name',(league,)).fetchall()
        else: rows=c.execute("SELECT league,COUNT(*) AS count FROM real_teams GROUP BY league ORDER BY league").fetchall()
        return [rowdict(x) for x in rows]

def real_team(team_id):
    with connect() as c: return rowdict(c.execute('SELECT * FROM real_teams WHERE id=?',(team_id,)).fetchone())

def featured_players(league=None,team_code=None):
    sql='SELECT * FROM real_players WHERE 1=1'; args=[]
    if league: sql+=' AND league=?'; args.append(league)
    if team_code: sql+=' AND team_code=?'; args.append(team_code)
    with connect() as c: return [rowdict(x) for x in c.execute(sql+' ORDER BY team_code,name',args)]

def choose_real_team(uid,team_id):
    with connect() as c:
        t=c.execute('SELECT * FROM real_teams WHERE id=?',(team_id,)).fetchone()
        if not t: return False
        c.execute('UPDATE managers SET real_team_id=? WHERE user_id=?',(team_id,uid));
        tcode=t['code']; league=t['league'];
        c.execute('INSERT OR IGNORE INTO manager_roster(user_id,player_id) SELECT ?,id FROM real_players WHERE league=? AND team_code=?',(uid,league,tcode));
        c.commit(); return True

def story_state(uid):
    with connect() as c: return [rowdict(x) for x in c.execute('SELECT * FROM story_progress WHERE user_id=? ORDER BY chapter',(uid,))]

def story_choose(uid,chapter,choice):
    import time
    with connect() as c:
        if c.execute('SELECT 1 FROM story_progress WHERE user_id=? AND chapter=?',(uid,chapter)).fetchone(): return False
        c.execute('INSERT INTO story_progress(user_id,chapter,choice,resolved_at) VALUES(?,?,?,?)',(uid,chapter,choice,int(time.time())))
        delta={('plan',1):3,('room',1):2,('scout',2):2,('coach',2):3}.get((choice,chapter),0)
        c.execute('UPDATE managers SET reputation=MIN(100,reputation+?) WHERE user_id=?',(delta,uid))
        c.execute('INSERT INTO audit(user_id,action,detail,created_at) VALUES(?,?,?,?)',(uid,'story_choice',f'chapter={chapter};choice={choice};reputation_delta={delta}',int(time.time())))
        c.commit(); return True

def propose_trade(from_uid,to_uid,player_id,receive_player_id=None,cash=0):
    import time
    if from_uid==to_uid: return False,None
    with connect() as c:
        p=c.execute('SELECT id FROM real_players WHERE id=?',(player_id,)).fetchone()
        if not p: return False,None
        if not c.execute('SELECT 1 FROM manager_roster WHERE user_id=? AND player_id=?',(from_uid,player_id)).fetchone(): return False,None
        if receive_player_id is not None and not c.execute('SELECT 1 FROM manager_roster WHERE user_id=? AND player_id=?',(to_uid,receive_player_id)).fetchone(): return False,None
        cur=c.execute("INSERT INTO trade_offers(from_user,to_user,player_id,receive_player_id,cash,status,created_at) VALUES(?,?,?,?,?,'pending',?)",(from_uid,to_uid,player_id,receive_player_id,max(0,int(cash)),int(time.time())))
        c.commit(); return True,cur.lastrowid

def pending_trades(uid):
    with connect() as c:
        return [rowdict(x) for x in c.execute("SELECT t.*,p.name AS player_name,m.name AS sender_name FROM trade_offers t JOIN real_players p ON p.id=t.player_id JOIN managers m ON m.user_id=t.from_user WHERE t.to_user=? AND t.status='pending' ORDER BY t.id DESC",(uid,))]

def resolve_trade(uid,offer_id,accept):
    import time
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        o=c.execute("SELECT * FROM trade_offers WHERE id=? AND to_user=? AND status='pending'",(offer_id,uid)).fetchone()
        if not o: return False,'Предложение не найдено или уже закрыто.'
        c.execute('UPDATE trade_offers SET status=? WHERE id=?',('accepted' if accept else 'rejected',offer_id))
        if accept:
            if o['receive_player_id'] is not None and not c.execute('SELECT 1 FROM manager_roster WHERE user_id=? AND player_id=?',(uid,o['receive_player_id'])).fetchone():
                c.execute("UPDATE trade_offers SET status='rejected' WHERE id=?",(offer_id,)); c.commit(); return False,'Обмен отменён: второй игрок больше не принадлежит твоему ростеру.'
            c.execute('DELETE FROM manager_roster WHERE user_id=? AND player_id=?',(o['from_user'],o['player_id']))
            c.execute('INSERT OR IGNORE INTO manager_roster(user_id,player_id) VALUES(?,?)',(uid,o['player_id']))
            if o['receive_player_id'] is not None:
                c.execute('DELETE FROM manager_roster WHERE user_id=? AND player_id=?',(uid,o['receive_player_id']))
                c.execute('INSERT OR IGNORE INTO manager_roster(user_id,player_id) VALUES(?,?)',(o['from_user'],o['receive_player_id']))
        c.execute('INSERT INTO audit(user_id,action,detail,created_at) VALUES(?,?,?,?)',(uid,'trade_response',f'offer={offer_id};accepted={accept}',int(time.time())))
        c.commit()
        return True,('Обмен проведён. Права на игроков обновлены у обоих менеджеров.' if accept else 'Предложение отклонено.')


def manager_real_roster(uid):
    with connect() as c:
        return [rowdict(x) for x in c.execute("SELECT p.* FROM manager_roster r JOIN real_players p ON p.id=r.player_id WHERE r.user_id=? ORDER BY p.position,p.name",(uid,))]

def create_real_manager(uid,name,team_id,username=None):
    import time
    with connect() as c:
        t=c.execute('SELECT * FROM real_teams WHERE id=?',(team_id,)).fetchone()
        if not t: raise ValueError('Unknown real team')
        local_name=f"{t['name']} • {uid}"
        cur=c.execute('INSERT INTO clubs(name,budget) VALUES(?,?)',(local_name,START_BUDGET))
        cid=cur.lastrowid
        c.execute('INSERT INTO managers(user_id,name,club_id,created_at,telegram_username,real_team_id) VALUES(?,?,?,?,?,?)',(uid,name,cid,int(time.time()),username.lower() if username else None,team_id))
        c.execute('INSERT OR IGNORE INTO settings(user_id) VALUES(?)',(uid,))
        c.execute('INSERT INTO audit(user_id,action,detail,created_at) VALUES(?,?,?,?)',(uid,'real_world_registration',f'team={team_id}',int(time.time())))
        c.execute('INSERT OR IGNORE INTO manager_roster(user_id,player_id) SELECT ?,id FROM real_players WHERE league=? AND team_code=?',(uid,t['league'],t['code']))
        c.commit()
