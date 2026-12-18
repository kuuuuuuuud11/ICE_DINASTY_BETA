import os, logging
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
from . import db
from .config import TACTICS, TRAINING, LEAGUE_NAME, OWNER_ID, ADMIN_IDS
from .engine import player_ovr

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log=logging.getLogger(__name__)

MAIN=[[("🏠 Главная","home"),("🏒 Мой клуб","club")],[("⚔️ Матчи","matches"),("📅 Турнирная таблица","table")],[("📈 Развитие","training"),("🔄 Рынок","market")],[("📊 Профиль","profile"),("❓ Помощь","help")]]
def kb(rows): return InlineKeyboardMarkup([[InlineKeyboardButton(t,callback_data=d) for t,d in row] for row in rows])
def main_kb(): return kb(MAIN)
def access_role(uid):
    if uid == OWNER_ID: return "Владелец"
    if uid in ADMIN_IDS: return "Администратор"
    return None

async def admin_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id; role=access_role(uid)
    if not role:
        return await update.effective_message.reply_text("⛔ Доступ запрещён.")
    st=db.admin_stats()
    text=(f"🛡 <b>ICE DYNASTY • Панель доступа</b>\n\nРоль: {role}\n"
          f"Клубов: {st['clubs']}\nМенеджеров: {st['managers']}\nМатчей зафиксировано: {st['matches']}\n\n"
          "Панель Beta: просмотр системной статистики. Критические операции и массовые изменения пока отключены.")
    await update.effective_message.reply_text(text,parse_mode="HTML")
def esc(s): return str(s).replace("<","&lt;").replace(">","&gt;")

def dashboard(uid):
    m=db.manager(uid); c=db.club(m['club_id']); ps=db.players(c['id']); ready=round(sum(100-p['fatigue'] for p in ps)/len(ps))
    rt=db.real_team(m.get('real_team_id')) if m.get('real_team_id') else None
    league_label=f"{rt['league']} • сезон 2026/27" if rt else LEAGUE_NAME
    return (f"🏒 <b>ICE DYNASTY</b>\n<i>{esc(rt['name'] if rt else c['name'])}</i> • {league_label}\n\n"
      f"Менеджер: {esc(m['name'])}\nРепутация: {m['reputation']}/100 • Рейтинг: {m['rating']}\n"
      f"Баланс: {c['budget']:,} ₽\nСезон: {c['wins']}–{c['losses']} • Очки: {c['points']}\n"
      f"Готовность состава: {ready}%\n\n<i>Твоя задача — построить хоккейную династию.</i>\n\n/roster — реальные игроки • /story — сюжет • /trade — обмены").replace(","," ")

async def send_home(update,context,edit=False):
    uid=update.effective_user.id; txt=dashboard(uid)
    if edit and update.callback_query:
        await update.callback_query.edit_message_text(txt,reply_markup=main_kb(),parse_mode="HTML")
    else: await update.effective_message.reply_text(txt,reply_markup=main_kb(),parse_mode="HTML")

async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    if db.manager(uid):
        db.set_telegram_identity(uid, update.effective_user.username)
        return await send_home(update,context)
    clubs=db.get_clubs()
    await update.message.reply_text("🏒 <b>Добро пожаловать в ICE DYNASTY!</b>\n\nВыбери реальную лигу, а затем клуб, которым будешь руководить в сезоне 2026/27.",parse_mode="HTML",reply_markup=kb([[('🇷🇺 КХЛ','rl:KHL'),('🇷🇺 ВХЛ','rl:VHL'),('🇺🇸 НХЛ','rl:NHL')]]))


async def leagues_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    rows=db.real_teams(); counts={r['league']:r['count'] for r in rows}
    await update.effective_message.reply_text("🏒 <b>Реальные лиги • сезон 2026/27</b>\n\n"+"\n".join(f"{k}: {v} клубов" for k,v in counts.items())+"\n\nВыбор клуба: /realclub. Список клубов по лиге: /teams NHL|KHL|VHL",parse_mode='HTML')

async def teams_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    league=(context.args[0].upper() if context.args else '')
    if league not in ('NHL','KHL','VHL'): return await update.effective_message.reply_text('Формат: /teams NHL или /teams KHL или /teams VHL')
    teams=db.real_teams(league)
    txt=f"<b>{league} • 2026/27</b>\n"+"\n".join(f"{t['id']}. {esc(t['name'])} — {esc(t['city'] or '')}" for t in teams)
    await update.effective_message.reply_text(txt,parse_mode='HTML')

async def realclub_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not db.manager(update.effective_user.id): return await update.effective_message.reply_text('Сначала создай профиль: /start')
    await update.effective_message.reply_text('Выбери лигу:',reply_markup=kb([[('🇷🇺 КХЛ','rl:KHL'),('🇷🇺 ВХЛ','rl:VHL'),('🇺🇸 НХЛ','rl:NHL')]]))

async def roster_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id; m=db.manager(uid)
    if not m: return await update.effective_message.reply_text('Сначала /start')
    team=db.real_team(m.get('real_team_id')) if m.get('real_team_id') else None
    if not team: return await update.effective_message.reply_text('Сначала выбери реальный клуб: /realclub')
    ps=db.manager_real_roster(uid)
    txt=f"🏒 <b>{esc(team['name'])}</b> • {team['league']} • 2026/27\n"
    txt+=(f"Эмблема: <a href='{team['logo_url']}'>официальный логотип клуба</a>\n\n" if team['logo_url'] else 'Эмблема: официальный файл логотипа ещё не подключён.\n\n')
    if not ps: txt+='В стартовой базе пока нет подтверждённых карточек игроков этого клуба.'
    else:
        for p in ps:
            txt+=f"<b>{esc(p['name'])}</b>  ·  {p['position'] or '—'}  ·  ID {p['id']}\n"
            txt+=f"Сезон: {p['season']} | Возраст: {p['age'] or '—'}\nИсточник: {esc(p['source'])}\n"
            txt+='━━━━━━━━━━━━━━\n'
    await update.effective_message.reply_text(txt,parse_mode='HTML')

STORY=[
(1,'ПЕРВЫЙ ДЕНЬ В ОФИСЕ','Утро. Ты входишь в кабинет генерального менеджера. На столе лежат три папки: бюджет, ростер и письмо от владельца. Спортивный директор предупреждает: клубу нужен понятный план на сезон, а раздевалка ждёт первого решения.','plan','Презентовать спортивный план владельцу','trust','Сначала поговорить с капитанами','room'),
(2,'ПЕРВЫЙ ТРАНСФЕРНЫЙ ЗВОНОК','Скаут сообщает о доступном игроке на рынке. Главный тренер просит усилить глубину состава, но финансовый директор напоминает о зарплатной нагрузке. Одновременно журналисты уже спрашивают, будет ли громкая сделка.','scout','Поручить скауту полный отчёт','scout','Обсудить приоритеты с тренером','coach')]
async def story_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    if not db.manager(uid): return await update.effective_message.reply_text('Сначала /start')
    done={x['chapter'] for x in db.story_state(uid)}
    ch=next((x for x in STORY if x[0] not in done),None)
    if not ch: return await update.effective_message.reply_text('📖 Первые две главы завершены. Продолжение кампании будет добавлено в следующем обновлении.')
    n,title,body,a,at,b,bt=ch
    await update.effective_message.reply_text(f"📖 <b>ГЛАВА {n}. {title}</b>\n\n{body}\n\nКак поступишь?",parse_mode='HTML',reply_markup=kb([[(a,f'story:{n}:{a}')],[(b,f'story:{n}:{b}')]]))

async def trade_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    if not db.manager(uid): return await update.effective_message.reply_text('Сначала /start')
    if len(context.args)<2: return await update.effective_message.reply_text('Формат: /trade @username ТВОЙ_PLAYER_ID [ИХ_PLAYER_ID]. Один ID — предложение игрока; два ID — обмен 1 на 1. ID смотри в /roster.')
    target=db.find_manager_username(context.args[0])
    if not target: return await update.effective_message.reply_text('Менеджер не найден. Он должен запустить бота и иметь публичный @username.')
    try:
        pid=int(context.args[1]); receive_pid=int(context.args[2]) if len(context.args)>2 else None
    except ValueError: return await update.effective_message.reply_text('ID игроков должны быть числами.')
    ok,offer=db.propose_trade(uid,target['user_id'],pid,receive_pid)
    if not ok: return await update.effective_message.reply_text('Нельзя провести сделку: проверь, что первый игрок в твоём ростере, а второй (если указан) — в ростере адресата.')
    await update.effective_message.reply_text(f'🤝 Предложение №{offer} отправлено менеджеру @{target.get("telegram_username")}. Он может проверить его командой /tradeinbox.')

async def tradeinbox_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    offers=db.pending_trades(update.effective_user.id)
    if not offers: return await update.effective_message.reply_text('Новых предложений обмена нет.')
    for o in offers:
        await update.effective_message.reply_text(f"🤝 <b>Предложение №{o['id']}</b>\nОт: {esc(o['sender_name'])}\nИгрок: {esc(o['player_name'])}\nВзамен: {esc(o.get('requested_player_name') or 'не запрошен')}\nСумма: {o['cash']}\n",parse_mode='HTML',reply_markup=kb([[('✅ Принять',f"tradeok:{o['id']}"),('❌ Отклонить',f"tradeno:{o['id']}")]]))

async def callback(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer(); uid=q.from_user.id; data=q.data
    m=db.manager(uid)
    if data.startswith("choose:"):
        if m: return await send_home(update,context,True)
        cid=int(data.split(":")[1]); club=db.club(cid)
        context.user_data['choosing_club']=cid
        await q.edit_message_text(f"Ты выбрал <b>{esc(club['name'])}</b>. Как будет называться твой менеджер? Отправь имя одним сообщением.",parse_mode="HTML")
        return
    if not m and not (data.startswith('rl:') or data.startswith('realteam:')):
        await q.edit_message_text("Сначала зарегистрируйся: /start"); return
    if data.startswith('rl:'):
        league=data.split(':')[1]; teams=db.real_teams(league)
        return await q.edit_message_text(f"Выбери клуб {league} • сезон 2026/27:",reply_markup=kb([[(t['name'],f"realteam:{t['id']}")] for t in teams]+[[('⬅️ Назад','home')]]))
    if data.startswith('realteam:'):
        tid=int(data.split(':')[1]); t=db.real_team(tid)
        if not m:
            context.user_data['pending_real_team']=tid
            return await q.edit_message_text(f"Ты выбрал <b>{esc(t['name'])}</b>. Теперь отправь имя менеджера одним сообщением.",parse_mode='HTML')
        db.choose_real_team(uid,tid)
        return await q.edit_message_text(f"🏒 <b>{esc(t['name'])}</b> выбран как реальный клуб менеджера.\nСостав: /roster\nСюжет: /story\nЛиги: /leagues",parse_mode='HTML')
    if data.startswith('story:'):
        _,num,choice=data.split(':'); num=int(num)
        ok=db.story_choose(uid,num,choice)
        return await q.edit_message_text('✅ Решение записано. Последствия сохранены в истории кампании.' if ok else 'Эта глава уже завершена.')
    if data.startswith('tradeok:') or data.startswith('tradeno:'):
        accept=data.startswith('tradeok:'); oid=int(data.split(':')[1]); ok,msg=db.resolve_trade(uid,oid,accept)
        return await q.edit_message_text(('✅ ' if ok else '⚠️ ')+msg)
    if data=='home': return await send_home(update,context,True)
    if data=="club":
        c=db.club(m['club_id']); ps=db.players(c['id']);
        txt=f"🏒 <b>{esc(c['name'])}</b>\nБюджет: {c['budget']:,} ₽\nСостав: {len(ps)} хоккеистов\n\n"
        txt+="\n".join(f"{p['position']} · {esc(p['name'])} — OVR {player_ovr(p)} | форма {p['form']} | усталость {p['fatigue']}" for p in ps[:16])
        return await q.edit_message_text(txt,reply_markup=kb([[('⬅️ Главное меню','home')]]),parse_mode="HTML")
    if data=="profile":
        c=db.club(m['club_id']); return await q.edit_message_text(f"📊 <b>Профиль менеджера</b>\n{esc(m['name'])}\nКлуб: {esc(c['name'])}\nРейтинг: {m['rating']}\nРепутация: {m['reputation']}/100\nМатчи: {c['wins']} побед / {c['losses']} поражений",reply_markup=kb([[('⬅️ Главное меню','home')]]),parse_mode="HTML")
    if data=="help":
        return await q.edit_message_text("❓ <b>Как играть</b>\n1. Изучи состав клуба.\n2. Выбери тренировку.\n3. Настрой тактику и сыграй матч.\n4. Следи за таблицей и бюджетом.\n5. Подпиши свободного агента, если это нужно.\n\nМатч симулируется автоматически по выбранной тактике. Результат после фиксации не пересчитывается.",reply_markup=kb([[('⬅️ Главное меню','home')]]),parse_mode="HTML")
    if data=="training":
        rows=[[(v[0],f"train:{k}")] for k,v in TRAINING.items()]
        rows.append([("⬅️ Главное меню","home")])
        return await q.edit_message_text("📈 <b>Развитие состава</b>\nВыбери командную тренировку. Она влияет на навыки или усталость всех игроков.",reply_markup=kb(rows),parse_mode="HTML")
    if data.startswith("train:"):
        kind=data.split(":")[1]; count=db.apply_training(uid,kind); title=TRAINING[kind][0]
        return await q.edit_message_text(f"📈 Тренировка «{title}» завершена.\nОбработано игроков: {count}.",reply_markup=kb([[('К тренировкам','training'),('Главное меню','home')]]),parse_mode="HTML")
    if data=="matches":
        clubs=[c for c in db.get_clubs() if c['id']!=m['club_id']]
        return await q.edit_message_text("⚔️ <b>Подготовка к матчу</b>\nВыбери соперника. Перед запуском проверь тактику.",reply_markup=kb([[(c['name'],f"opponent:{c['id']}")] for c in clubs]+[[('🎯 Тактика','tactics'),('⬅️ Меню','home')]]),parse_mode="HTML")
    if data=="tactics":
        s=db.settings(uid); rows=[]
        for field,title in [('tempo','Темп'),('press','Прессинг'),('risk','Риск')]:
            rows.append([(f"{title}: {TACTICS[field][s[field]][0]}",f"noop:{field}")])
            rows.append([(v[0],f"set:{field}:{k}") for k,v in TACTICS[field].items()])
        rows.append([('⬅️ К матчам','matches')])
        return await q.edit_message_text("🎯 <b>Тактическая установка</b>\nНастройки влияют на силу атаки, броски и риск.",reply_markup=kb(rows),parse_mode="HTML")
    if data.startswith("noop:"):
        return await q.answer("Выбери один из вариантов ниже",show_alert=False)
    if data.startswith("set:"):
        _,field,val=data.split(":"); db.set_setting(uid,field,val)
        return await q.edit_message_text("✅ Тактика сохранена.",reply_markup=kb([[('Продолжить настройку','tactics'),('К матчам','matches'),('Меню','home')]]))
    if data.startswith("opponent:"):
        oid=int(data.split(":")[1]); context.user_data['opponent']=oid; context.user_data['match_confirmation']=oid
        op=db.club(oid); own=db.club(m['club_id'])
        return await q.edit_message_text(f"⚔️ <b>Предматчевый отчёт</b>\n{esc(own['name'])} — {esc(op['name'])}\n\nТвоя тактика: {db.settings(uid)}\nМатч состоит из трёх периодов. После старта результат фиксируется.",reply_markup=kb([[('🎯 Изменить тактику','tactics')],[('▶️ Подтвердить и сыграть',f"play:{oid}")],[('⬅️ Назад','matches')]]),parse_mode="HTML")
    if data.startswith("play:"):
        oid=int(data.split(":")[1])
        if context.user_data.pop('match_confirmation',None) != oid:
            return await q.edit_message_text("Эта кнопка устарела или матч уже обработан. Открой раздел «Матчи» и создай новое подтверждение.",reply_markup=kb([[('⚔️ Матчи','matches'),('🏠 Меню','home')]]))
        result,own,opp=db.simulate_for(uid,oid)
        per="\n".join(f"{i+1}-й период: {a}:{b} (броски {x}:{y})" for i,(a,b,x,y) in enumerate(result['periods']))
        win=result['home']>result['away']; outcome="ПОБЕДА" if win else "ПОРАЖЕНИЕ"
        return await q.edit_message_text(f"🏁 <b>{outcome}</b>\n{esc(own)} {result['home']} : {result['away']} {esc(opp)}\n\n{per}\n\nБроски за матч: {result['home_shots']} : {result['away_shots']}\nSeed: <code>{result['seed']}</code>\n\nРезультат сохранён. Игроки получили нагрузку.",reply_markup=kb([[('📅 Турнирная таблица','table'),('🏒 Мой клуб','club')],[('⚔️ Ещё матч','matches'),('🏠 Меню','home')]]),parse_mode="HTML")
    if data=="table":
        rows=db.table(); txt=f"🏆 <b>{LEAGUE_NAME}</b>\n\n"
        for i,c in enumerate(rows,1): txt+=f"{i}. {esc(c['name'])} — {c['points']} очк. | {c['wins']}В-{c['losses']}П | {c['gf']}:{c['ga']}\n"
        return await q.edit_message_text(txt,reply_markup=kb([[('⬅️ Главное меню','home')]]),parse_mode="HTML")
    if data=="market":
        agents=db.free_agents(m['club_id'])
        if not agents: return await q.edit_message_text("На рынке пока нет свободных агентов.",reply_markup=kb([[('⬅️ Меню','home')]]))
        rows=[]
        txt="🔄 <b>Свободные агенты</b>\nЦена подписания — две годовые зарплаты.\n\n"
        for p in agents:
            txt+=f"{esc(p['name'])} · {p['position']} · OVR {player_ovr(p)} · зарплата {p['salary']:,} ₽\n".replace(","," ")
            rows.append([(f"Подписать: {p['name']}",f"sign:{p['id']}")])
        rows.append([('⬅️ Главное меню','home')])
        return await q.edit_message_text(txt,reply_markup=kb(rows),parse_mode="HTML")
    if data.startswith("sign:"):
        ok,msg=db.sign_player(uid,int(data.split(":")[1]))
        return await q.edit_message_text(("✅ " if ok else "⚠️ ")+msg,reply_markup=kb([[('🔄 Рынок','market'),('🏠 Меню','home')]]))

async def text_message(update:Update,context:ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    db.set_telegram_identity(uid, update.effective_user.username)
    pending_team=context.user_data.get('pending_real_team')
    if pending_team:
        name=update.message.text.strip()[:32]
        if len(name)<2: return await update.message.reply_text('Имя должно содержать хотя бы два символа.')
        db.create_real_manager(uid,name,pending_team,update.effective_user.username)
        context.user_data.pop('pending_real_team',None)
        return await send_home(update,context)
    cid=context.user_data.get('choosing_club')
    if cid:
        name=update.message.text.strip()[:32]
        if len(name)<2: return await update.message.reply_text("Имя должно содержать хотя бы два символа.")
        try: db.create_manager(uid,name,cid)
        except Exception as e:
            log.exception("registration failed")
            return await update.message.reply_text("Не удалось создать профиль. Попробуй /start ещё раз.")
        context.user_data.pop('choosing_club',None)
        return await send_home(update,context)
    await update.message.reply_text("Используй кнопки меню или команду /start.")

async def error_handler(update,context):
    log.exception("Unhandled bot error",exc_info=context.error)
    if update and update.effective_message:
        await update.effective_message.reply_text("Произошла техническая ошибка. Попробуй ещё раз — незавершённое действие не должно списать ресурсы повторно.")

def main():
    load_dotenv(); token=os.getenv("BOT_TOKEN")
    if not token: raise SystemExit("BOT_TOKEN не задан. Скопируй .env.example в .env и добавь токен BotFather.")
    db.init_db(); db.init_real_world(); db.seed_free_agents()
    app=Application.builder().token(token).build()
    app.add_handler(CommandHandler("start",start)); app.add_handler(CommandHandler("menu",send_home)); app.add_handler(CommandHandler("admin",admin_command)); app.add_handler(CommandHandler('leagues',leagues_command)); app.add_handler(CommandHandler('teams',teams_command)); app.add_handler(CommandHandler('realclub',realclub_command)); app.add_handler(CommandHandler('roster',roster_command)); app.add_handler(CommandHandler('story',story_command)); app.add_handler(CommandHandler('trade',trade_command)); app.add_handler(CommandHandler('tradeinbox',tradeinbox_command))
    app.add_handler(CallbackQueryHandler(callback)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text_message))
    app.add_error_handler(error_handler)
    log.info("ICE DYNASTY beta bot started")
    app.run_polling(allowed_updates=Update.ALL_TYPES)
