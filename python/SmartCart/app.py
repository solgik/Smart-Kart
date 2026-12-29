
import os
import sqlite3
from contextlib import contextmanager
from functools import wraps
from threading import RLock
from route_planner import plan_route, build_graph

from flask import Flask, render_template, request, session, jsonify, redirect
from flask_socketio import join_room
from services.accounts import AccountService
from services.localization import migrate_korean
from services.mission import MissionService
import time
from pairing import PairingManager
import secrets
from flask_socketio import SocketIO, emit


# =====================================
# 1. Flask 서버
# =====================================

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SMARTCART_SECRET_KEY") or secrets.token_hex(32)

socketio = SocketIO(app)
update_lock = RLock()


# =====================================
# 2. 데이터베이스 경로
# =====================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATABASE_DIR = os.path.join(BASE_DIR, "database")
os.makedirs(DATABASE_DIR, exist_ok=True)

DATABASE_PATH = os.path.join(DATABASE_DIR, "cart.db")


# =====================================
# 3. 데이터베이스 연결
# =====================================

@contextmanager
def get_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


pairing = PairingManager(app, socketio, get_db, update_lock)


# =====================================
# 4. 데이터베이스 초기화
# =====================================

def init_db():
    with get_db() as conn:
        migrate_korean(conn)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS shopping_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                purchased INTEGER NOT NULL DEFAULT 0
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS cart_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                mode TEXT NOT NULL DEFAULT 'manual',
                paused INTEGER NOT NULL DEFAULT 0
            )
        """)

        conn.execute("""
            INSERT OR IGNORE INTO cart_state
                (id, mode, paused)
            VALUES (1, 'manual', 0)
        """)



        # V0.2: 위치 테이블 추가, 기존 목록과 카트 상태 유지.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS supermarket_shelves (
                shelf_code TEXT PRIMARY KEY,
                area TEXT NOT NULL,
                map_x INTEGER NOT NULL,
                map_y INTEGER NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS product_locations (
                product_name TEXT PRIMARY KEY COLLATE NOCASE,
                shelf_code TEXT NOT NULL,
                FOREIGN KEY (shelf_code) REFERENCES supermarket_shelves(shelf_code)
            )
        """)
        # 재시작 시 누락된 예시만 추가, 기존 위치 설정 유지.
        conn.executemany("""
            INSERT OR IGNORE INTO supermarket_shelves
                (shelf_code, area, map_x, map_y) VALUES (?, ?, ?, ?)
        """, [
            ("A01", "과일 코너", 35, 65), ("A02", "과일 코너", 230, 65),
            ("B01", "유제품 코너", 425, 65), ("B02", "유제품 코너", 35, 185),
            ("C01", "정육 코너", 230, 185), ("C02", "정육 코너", 425, 185),
            ("D01", "식품 코너", 35, 305), ("D02", "식품 코너", 230, 305),
            ("E01", "음료 코너", 425, 305), ("E02", "음료 코너", 35, 425),
            ("F01", "생활용품 코너", 230, 425), ("F02", "생활용품 코너", 425, 425),
            ("G01", "장난감 코너", 620, 65), ("G02", "장난감 코너", 815, 65),
            ("H01", "디지털 코너", 620, 185), ("H02", "디지털 코너", 815, 185),
            ("I01", "여행용품 코너", 620, 305), ("I02", "여행용품 코너", 815, 305),
            ("J01", "스포츠·아웃도어 코너", 620, 425), ("J02", "스포츠·아웃도어 코너", 815, 425),
        ])
        conn.executemany("""
            INSERT OR IGNORE INTO product_locations
                (product_name, shelf_code) VALUES (?, ?)
        """, [
            ("사과", "A01"), ("바나나", "A01"), ("오렌지", "A02"), ("포도", "A02"),
            ("요거트", "B01"), ("치즈", "B01"), ("우유", "B02"), ("흰 우유", "B02"),
            ("소고기", "C01"), ("돼지고기", "C02"), ("닭고기", "C02"),
            ("빵", "D01"), ("비스킷", "D02"), ("감자칩", "D02"),
            ("주스", "E01"), ("콜라", "E01"), ("생수", "E02"),
            ("세탁세제", "F01"), ("주방세제", "F01"), ("티슈", "F02"),
            ("블록", "G01"), ("퍼즐", "G01"), ("장난감 자동차", "G02"), ("봉제인형", "G02"),
            ("블루투스 이어폰", "H01"), ("보조배터리", "H01"), ("충전 케이블", "H02"), ("휴대폰 거치대", "H02"),
            ("캐리어", "I01"), ("여행 배낭", "I01"), ("여행용 파우치", "I02"), ("목베개", "I02"),
            ("스포츠 물병", "J01"), ("요가매트", "J01"), ("캠핑 랜턴", "J02"), ("접이식 의자", "J02"),
        ])
        # 2단계에서 가상 위치와 버전만 추가, 기존 쇼핑 및 모드 상태 유지.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS navigation_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                current_node TEXT NOT NULL DEFAULT 'entrance',
                revision INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            INSERT OR IGNORE INTO navigation_state (id, current_node, revision)
            VALUES (1, 'entrance', 0)
        """)

        pairing.init_schema(conn)
        accounts.init_schema(conn)
        missions.init_schema(conn)
    missions.load()


def get_navigation_state():
    with get_db() as conn:
        return dict(conn.execute('SELECT current_node, revision FROM navigation_state WHERE id=1').fetchone())


def get_shelves():
    """지도와 상품 목록은 동일한 진열대 설정을 사용.좌표는 가상 지도 단위."""
    with get_db() as conn:
        return [dict(row) for row in conn.execute("""
            SELECT shelf_code, area, map_x, map_y
            FROM supermarket_shelves ORDER BY map_y, map_x
        """).fetchall()]


# MVP: 개인 계정/개인 목록과 연결된 카트 작업 분리.
accounts=AccountService(get_db)
app_sids={}


screen_control_sids=set()


def link_info():
    state=pairing.state()
    paired=bool(state['bound_hash'] and state['bound_expires']>time.time())
    online=any(info['role']=='mobile' and info['digest']==state['bound_hash'] for info in pairing.sids.values())
    return {'paired':paired,'online':online,'screen_online':any(sid in screen_control_sids and info['role']=='screen' for sid,info in pairing.sids.items())}


missions=MissionService(get_db,accounts,get_shelves,link_info)


def get_shopping_list():return missions.items()


def get_route_plan(items=None):return missions.route(items)


def get_cart_state():return {'mode':missions.data['mode'],'paused':missions.data['status']=='PAUSED'}


def owned_pair(user_id):
    return bool(user_id and pairing.mobile_allowed() and pairing.state()['bound_user_id']==user_id)


def personal_snapshot(user_id):
    profile=accounts.profile(user_id);items=accounts.items(user_id)
    return {'profile':profile,'items':items,'preview_route':missions.route(items),'source':'SIMULATION',
            'bound_to_account':pairing.state()['bound_user_id']==user_id and link_info()['paired']}


def broadcast_system():
    socketio.emit('system_updated',missions.snapshot(),to=pairing.CART_ROOM)


missions.notify=broadcast_system
def before_phone_claim():
    if missions.data and missions.data.get('shopping_source')=='screen' and missions.data['running_task']:
        raise ValueError('화면에서 쇼핑이 진행 중입니다, 진행 중인 작업을 먼저 종료한 후, QR 코드를 스캔해 가져오세요 App 목록.')
    return accounts.ensure_demo()['id']


pairing.before_claim=before_phone_claim
pairing.after_bound=lambda user_id:missions.bind(user_id)
pairing.binding_lost=lambda:missions.detach()
pairing.on_qr=lambda:missions.wait_for_pairing()


def presence_changed():
    if not missions.data:return
    if link_info()['online']:missions.heartbeat()
    else:missions.link_lost()


pairing.presence_changed=presence_changed


def notify_personal(user_id):
    socketio.emit('app_updated',personal_snapshot(user_id),to='user:'+user_id)
    missions.items_changed(user_id)


def http_guard(function):
    @wraps(function)
    def wrapped(*args,**kwargs):
        with update_lock:
            pairing._expire()
            if request.method in ('POST','PATCH','DELETE'):
                origin=request.headers.get('Origin')
                if not request.is_json or (origin and origin.rstrip('/')!=request.host_url.rstrip('/')):
                    return jsonify(error='요청 출처가 올바르지 않습니다.'),403
                if not isinstance(request.get_json(silent=True),dict):return jsonify(error='요청 형식이 올바르지 않습니다.'),400
            try:return function(*args,**kwargs)
            except PermissionError as error:return jsonify(error=str(error)),401
            except ValueError as error:return jsonify(error=str(error)),400
    return wrapped


def current_user():
    profile=accounts.profile()
    if not profile:raise PermissionError('먼저 로컬 체험 계정으로 접속하세요.')
    return profile


def task_permission(role):
    if role=='screen':return pairing.screen_allowed()
    profile=accounts.profile()
    return bool(profile and owned_pair(profile['id']))


@app.get('/')
def home():
    accounts.ensure_demo()  # Browsing never requires login or QR pairing.
    with update_lock:
        state=pairing.state();profile=accounts.profile()
        if pairing.mobile_allowed(state) and not state['bound_user_id']:
            with get_db() as conn:conn.execute('UPDATE pairing_state SET bound_user_id=? WHERE id=1',(profile['id'],))
            missions.bind(profile['id'])
    return render_template('mobile.html',shelves=get_shelves())


@app.get('/pair')
def pair_mobile():
    accounts.ensure_demo()
    return render_template('pair.html')


@app.get('/cart')
def cart():
    pairing.authorize_screen_page()
    return render_template('cart_screen.html',shelves=get_shelves())


@app.get('/simulator')
def simulator_page():
    pairing.authorize_screen_page()
    return render_template('simulator.html')


@app.post('/api/account/demo')
@http_guard
def demo_login():
    data=request.get_json()
    if data.get('new') and pairing.mobile_allowed():return jsonify(error='작업을 종료하고 카트 연결을 해제하세요.'),409
    inherit=request.remote_addr in pairing.local_addresses or pairing.mobile_allowed()
    profile=accounts.create_demo(data.get('name') or '체험 사용자',inherit=inherit,new=data.get('new') is True)
    return jsonify(profile=profile)


@app.post('/api/account/logout')
@http_guard
def demo_logout():
    if pairing.mobile_allowed():return jsonify(error='먼저 카트 연결을 해제한 후, 체험 계정에서 로그아웃하세요.'),409
    profile=accounts.profile()
    if profile:
        with get_db() as conn:
            local_credentials_table(conn)
            registered=conn.execute('SELECT 1 FROM local_credentials WHERE user_id=?',(profile['id'],)).fetchone()
        if registered:session.pop('last_demo_user_id',None)
        else:session['last_demo_user_id']=profile['id']
        for sid,user_id in list(app_sids.items()):
            if user_id==profile['id']:
                app_sids.pop(sid,None);socketio.server.disconnect(sid,namespace='/')
    session.pop('demo_user_id',None)
    return jsonify(ok=True)


def local_credentials_table(conn):
    conn.execute('CREATE TABLE IF NOT EXISTS local_credentials(username TEXT PRIMARY KEY COLLATE NOCASE,user_id TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,FOREIGN KEY(user_id) REFERENCES demo_users(id))')


@app.post('/api/account/<action>')
@http_guard
def local_account(action):
    from werkzeug.security import generate_password_hash, check_password_hash
    import re
    if action not in ('register','login'):return jsonify(error='지원하지 않는 계정 작업입니다.'),404
    if pairing.mobile_allowed():return jsonify(error='먼저 카트 연결을 해제한 후, 계정을 전환하세요.'),409
    data=request.get_json();username=data.get('username');password=data.get('password')
    if not isinstance(username,str) or not re.fullmatch(r'[A-Za-z0-9_]{3,32}',username):return jsonify(error='아이디 길이 3–32 자 영문、숫자 또는 밑줄.'),400
    if not isinstance(password,str) or not 8<=len(password)<=128:return jsonify(error='비밀번호 길이 8–128 자.'),400
    with get_db() as conn:
        local_credentials_table(conn)
        row=conn.execute('SELECT user_id,password_hash FROM local_credentials WHERE username=?',(username,)).fetchone()
        if action=='login':
            if not check_password_hash(row['password_hash'] if row else generate_password_hash('invalid-local-password'),password) or not row:return jsonify(error='아이디 또는 비밀번호가 올바르지 않습니다.'),401
            uid=row['user_id']
        else:
            if row:return jsonify(error='이미 사용 중인 아이디입니다, 로그인해 주세요.'),409
            uid=secrets.token_hex(16)
            conn.execute('INSERT INTO demo_users VALUES(?,?,?)',(uid,username,int(time.time())))
            conn.execute('INSERT INTO local_credentials VALUES(?,?,?)',(username,uid,generate_password_hash(password)))
    old=session.get('demo_user_id')
    for sid,user_id in list(app_sids.items()):
        if user_id==old:
            app_sids.pop(sid,None);socketio.server.disconnect(sid,namespace='/')
    session['demo_user_id']=uid;session.pop('last_demo_user_id',None);session.permanent=True
    return jsonify(profile=accounts.profile())


@app.get('/api/account/session')
def account_session():return jsonify(profile=accounts.profile(),logged_in=bool(accounts.profile()))


@app.get('/api/catalog')
@http_guard
def catalog_api():
    current_user()
    return jsonify(products=accounts.catalog(request.args.get('q','')))


@app.route('/api/items',methods=['GET','POST'])
@http_guard
def personal_items():
    profile=current_user()
    if request.method=='POST':
        data=request.get_json();accounts.add(profile['id'],data.get('name'),data.get('product_id'),data.get('quantity',1));notify_personal(profile['id'])
    return jsonify(items=accounts.items(profile['id']))


@app.route('/api/items/<item_id>',methods=['PATCH','DELETE'])
@http_guard
def personal_item(item_id):
    profile=current_user()
    if request.method=='DELETE':accounts.delete(profile['id'],item_id)
    else:accounts.update(profile['id'],item_id,request.get_json())
    notify_personal(profile['id']);return jsonify(items=accounts.items(profile['id']))


@app.get('/api/mvp/state')
@http_guard
def state_api():
    if request.args.get('role')=='screen':
        if not pairing.screen_allowed():return jsonify(error='카트 화면에서만 사용할 수 있습니다.'),403
        return jsonify(cart=missions.snapshot())
    profile=current_user();snapshot=personal_snapshot(profile['id'])
    snapshot['cart']=missions.snapshot() if owned_pair(profile['id']) else None
    return jsonify(snapshot)


def do_action(action,data):
    if action=='start' and missions.data.get('shopping_source')=='screen' and pairing.state()['pending_hash']:
        raise ValueError('대기 중인 휴대폰 연결을 먼저 승인하거나 거절한 후, 안내를 시작하세요.')
    if action=='start':missions.start()
    elif action=='pause':missions.pause()
    elif action=='resume':missions.resume()
    elif action=='stop':missions.finish()
    elif action=='finish':
        if not missions.data['running_task']:raise ValueError('진행 중인 작업이 없습니다.')
        missions.finish(completed=True)
    elif action=='mode':missions.set_mode(data.get('mode'))
    elif action=='taken':
        owner=missions.data['owner_id'];missions.taken();notify_personal(owner)
    elif action=='later':missions.later()
    else:raise ValueError('지원하지 않는 쇼핑 작업입니다.')


@app.post('/api/task/action')
@http_guard
def task_action():
    data=request.get_json()
    if not task_permission(data.get('role','app')):return jsonify(error='먼저 QR 코드를 스캔해 카트를 연결하세요.'),403
    do_action(data.get('action'),data)
    return jsonify(cart=missions.snapshot())


def screen_owner(create=False):
    state=pairing.state()
    if state['pending_hash']:raise ValueError('대기 중인 휴대폰 요청을 승인하거나 거절하세요.')
    if state['bound_hash']:
        if not state['bound_user_id'] or missions.data['owner_id']!=state['bound_user_id']:
            raise ValueError('휴대폰 목록이 아직 준비되지 않았습니다, 다시 연결해 주세요.')
        return state['bound_user_id']
    if missions.data.get('shopping_source')=='screen' and missions.data['owner_id']:
        return missions.data['owner_id']
    if not create:raise ValueError('화면의 쇼핑 목록이 없습니다.')
    uid=secrets.token_hex(16)
    with get_db() as conn:
        conn.execute('INSERT INTO demo_users VALUES(?,?,?)',(uid,'화면 임시 쇼핑',int(time.time())))
    missions.bind(uid,source='screen');missions.screen_heartbeat()
    return uid


@app.get('/api/screen/catalog')
@http_guard
def screen_catalog():
    if not pairing.screen_allowed():return jsonify(error='카트 화면에서만 사용할 수 있습니다.'),403
    return jsonify(products=accounts.catalog(request.args.get('q','')),store={'name':'캠퍼스 생활마트','simulation':True})


@app.route('/api/screen/items',methods=['POST'])
@app.route('/api/screen/items/<item_id>',methods=['PATCH','DELETE'])
@http_guard
def screen_items(item_id=None):
    if not pairing.screen_allowed():return jsonify(error='카트 화면에서만 사용할 수 있습니다.'),403
    uid=screen_owner(create=item_id is None)
    data=request.get_json()
    # Editing the list from the cart screen always requires a manual resume.
    if missions.data['running_task']:missions.pause()
    if item_id is None:
        product_id=data.get('product_id')
        if type(product_id) is not int:raise ValueError('매장 상품 목록에서 선택하세요.')
        accounts.add(uid,product_id=product_id,quantity=data.get('quantity',1))
    elif request.method=='DELETE':accounts.delete(uid,item_id)
    else:accounts.update(uid,item_id,data)
    notify_personal(uid)
    return jsonify(cart=missions.snapshot())


@app.post('/api/screen/new-session')
@http_guard
def new_screen_session():
    if not pairing.screen_allowed():return jsonify(error='카트 화면에서만 사용할 수 있습니다.'),403
    state=pairing.state()
    if state['bound_hash'] or state['pending_hash']:return jsonify(error='휴대폰 연결 요청을 처리하거나 연결을 해제하세요.'),409
    if missions.data['running_task']:return jsonify(error='진행 중인 쇼핑을 먼저 종료하세요.'),409
    if missions.data.get('shopping_source')=='screen':missions.detach()
    screen_owner(create=True)
    return jsonify(cart=missions.snapshot())


@app.route('/api/simulation',methods=['GET','POST'])
@http_guard
def simulation_api():
    if not pairing.screen_allowed():return jsonify(error='이 컴퓨터의 시뮬레이션 콘솔에서만 사용할 수 있습니다.'),403
    if request.method=='POST':
        data=request.get_json()
        if data.get('reset') is True:missions.reset_simulation()
        else:missions.set_inputs(data)
    return jsonify(cart=missions.snapshot())


@socketio.on('connect')
def on_connect(auth=None):
    with update_lock:
        pairing._expire();role=auth.get('role') if isinstance(auth,dict) else None
        if role=='app':
            profile=accounts.profile()
            if not profile:return False
            app_sids[request.sid]=profile['id'];join_room('user:'+profile['id'])
            if owned_pair(profile['id']):
                if not pairing.connect({'role':'mobile'}):return False
                emit('system_updated',missions.snapshot())
            emit('app_updated',personal_snapshot(profile['id']))
            return
        if not pairing.connect(auth):return False
        if role=='screen':emit('system_updated',missions.snapshot())


@socketio.on('disconnect')
def on_disconnect(reason=None):
    with update_lock:
        app_sids.pop(request.sid,None);screen_control_sids.discard(request.sid);pairing.disconnect();missions.link_lost()


@socketio.on('screen_heartbeat')
def screen_heartbeat():
    with update_lock:
        info=pairing.sids.get(request.sid)
        if info and info['role']=='screen' and pairing.screen_allowed():
            screen_control_sids.add(request.sid);missions.screen_heartbeat()


@socketio.on('app_heartbeat')
def app_heartbeat():
    with update_lock:
        info=pairing.sids.get(request.sid)
        if info and info['role']=='mobile' and pairing.mobile_allowed():missions.heartbeat()


@socketio.on('mission_action')
def mission_action(data):
    with update_lock:
        if not pairing.require_socket():return
        try:
            if not isinstance(data,dict):raise ValueError('작업 형식이 올바르지 않습니다.')
            do_action(data.get('action'),data)
        except ValueError as error:emit('action_error',{'message':str(error)})


def simulation_loop():
    previous=time.monotonic()
    while True:
        socketio.sleep(.2);now=time.monotonic();dt=now-previous;previous=now
        with update_lock:
            pairing._expire();missions.tick(dt);broadcast_system()


if __name__=='__main__':
    if os.environ.get('SMARTCART_DRIVER','simulation')!='simulation':raise RuntimeError('이 MVP 지원 항목 SIMULATION, 실제 모터 구동은 포함되지 않습니다.')
    init_db();socketio.start_background_task(simulation_loop)
    socketio.run(app,host=os.environ.get('SMARTCART_HOST','0.0.0.0'),port=int(os.environ.get('SMARTCART_PORT','5000')),
                 debug=False,allow_unsafe_werkzeug=True)
