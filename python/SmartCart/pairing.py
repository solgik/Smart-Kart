"""카트 한 대의 QR 연결: 일회용 QR 코드、화면 확인、세션 검증 및 Socket.IO 룸."""
from datetime import timedelta
from functools import wraps
from hashlib import sha256
from ipaddress import ip_address
from urllib.parse import urlsplit
import hmac
import os
import secrets
import socket
import time

import qrcode
from flask import abort, jsonify, request, session
from flask_socketio import emit, join_room


class PairingManager:
    CART_ID = 'SC-001'
    CART_ROOM = 'cart:SC-001:authorized'
    SCREEN_ROOM = 'cart:SC-001:display'
    QR_TTL = 300
    REQUEST_TTL = 120
    SESSION_TTL = 7 * 24 * 60 * 60

    def __init__(self, app, socketio, get_db, lock):
        self.app, self.socketio, self.get_db, self.lock = app, socketio, get_db, lock
        self.sids = {}
        self.before_claim = lambda: None
        self.after_bound = lambda user_id: None
        self.binding_lost = lambda: None
        self.presence_changed = lambda: None
        self.on_qr = lambda: None
        self.clock = time.time
        self.local_addresses = {'127.0.0.1', '::1'}
        try:
            self.local_addresses.update(socket.gethostbyname_ex(socket.gethostname())[2])
        except OSError:
            pass
        app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                          PERMANENT_SESSION_LIFETIME=timedelta(seconds=self.SESSION_TTL))
        self.register_routes()

    @staticmethod
    def digest(value):
        return sha256(value.encode('utf-8')).hexdigest() if isinstance(value, str) and value else ''

    def init_schema(self, conn):
        conn.execute('''CREATE TABLE IF NOT EXISTS pairing_settings (
            id INTEGER PRIMARY KEY CHECK(id=1), signing_secret TEXT NOT NULL)''')
        conn.execute('INSERT OR IGNORE INTO pairing_settings(id,signing_secret) VALUES(1,?)',
                     (os.environ.get('SMARTCART_SECRET_KEY') or secrets.token_hex(32),))
        self.app.config['SECRET_KEY'] = os.environ.get('SMARTCART_SECRET_KEY') or conn.execute(
            'SELECT signing_secret FROM pairing_settings WHERE id=1').fetchone()[0]
        conn.execute('''CREATE TABLE IF NOT EXISTS pairing_state (
            id INTEGER PRIMARY KEY CHECK(id=1), generation INTEGER NOT NULL DEFAULT 0,
            qr_hash TEXT NOT NULL DEFAULT '', qr_expires INTEGER NOT NULL DEFAULT 0,
            pending_hash TEXT NOT NULL DEFAULT '', pending_id TEXT NOT NULL DEFAULT '',
            pending_name TEXT NOT NULL DEFAULT '', pending_expires INTEGER NOT NULL DEFAULT 0,
            bound_hash TEXT NOT NULL DEFAULT '', bound_name TEXT NOT NULL DEFAULT '',
            bound_expires INTEGER NOT NULL DEFAULT 0)''')
        columns={row['name'] for row in conn.execute('PRAGMA table_info(pairing_state)')}
        for column in ('pending_user_id','bound_user_id'):
            if column not in columns:conn.execute('ALTER TABLE pairing_state ADD COLUMN '+column+' TEXT')
        conn.execute('INSERT OR IGNORE INTO pairing_state(id) VALUES(1)')

    def state(self):
        with self.get_db() as conn:
            return dict(conn.execute('SELECT * FROM pairing_state WHERE id=1').fetchone())

    def screen_allowed(self):
        return session.get('screen_authorized') is True

    def authorize_screen_page(self):
        # 서버 컴퓨터에서만 화면 권한을 처음 부여할 수 있습니다, 전달된 헤더를 신뢰하지 않음.
        if not self.screen_allowed() and request.remote_addr not in self.local_addresses:
            abort(403, description='실행 중인 SmartCart 컴퓨터에서 카트 화면을 열어 주세요.휴대폰은 QR 코드로 연결하세요.')
        session['screen_authorized'] = True
        session.permanent = True

    def mobile_allowed(self, state=None):
        state = state or self.state()
        digest = self.digest(session.get('mobile_key'))
        return bool(digest and state['bound_hash'] and state['bound_expires'] > self.clock()
                    and hmac.compare_digest(digest, state['bound_hash']))

    def _expire(self):
        state = self.state()
        now = int(self.clock())
        with self.get_db() as conn:
            if state['qr_hash'] and state['qr_expires'] <= now:
                conn.execute("UPDATE pairing_state SET qr_hash='' WHERE id=1")
            if state['pending_hash'] and state['pending_expires'] <= now:
                conn.execute("""UPDATE pairing_state SET pending_hash='',pending_id='',
                    pending_name='',pending_expires=0 WHERE id=1""")
            if state['bound_hash'] and state['bound_expires'] <= now:
                conn.execute("""UPDATE pairing_state SET bound_hash='',bound_name='',
                    bound_expires=0,generation=generation+1 WHERE id=1""")
        if state['bound_hash'] and state['bound_expires'] <= now:
            self.binding_lost()
            self._revoke('연결 세션이 만료되었습니다, QR 코드를 다시 스캔하세요.')

    def public_status(self, screen=False):
        state = self.state()
        now = int(self.clock())
        result = {'cart_id':self.CART_ID, 'server_time':now}
        if screen:
            online = sum(info['role']=='mobile' and info['digest']==state['bound_hash'] for info in self.sids.values())
            result.update(bound=bool(state['bound_hash']), device_name=state['bound_name'],
                          mobile_online=online > 0, qr_expires=state['qr_expires'],
                          pending=({'id':state['pending_id'], 'name':state['pending_name'],
                                    'expires_at':state['pending_expires']} if state['pending_hash'] else None))
        else:
            digest = self.digest(session.get('mobile_key'))
            pending = bool(digest and state['pending_hash'] and hmac.compare_digest(digest, state['pending_hash']))
            result.update(paired=self.mobile_allowed(state), pending=pending,
                          pending_expires=state['pending_expires'] if pending else 0)
        return result

    def notify_screen(self):
        self.socketio.emit('pairing_status', self.public_status(screen=True), to=self.SCREEN_ROOM)

    def _revoke(self, reason):
        for sid, info in list(self.sids.items()):
            if info['role'] == 'mobile':
                self.socketio.emit('pairing_revoked', {'message':reason}, to=sid)
                self.sids.pop(sid, None)
                self.socketio.server.disconnect(sid, namespace='/')

    def connect(self, auth=None):
        self._expire()
        role = auth.get('role') if isinstance(auth, dict) else 'mobile'
        if role == 'screen' and self.screen_allowed():
            self.sids[request.sid] = {'role':'screen','digest':''}
            join_room(self.SCREEN_ROOM)
        elif role == 'mobile' and self.mobile_allowed():
            self.sids[request.sid] = {'role':'mobile','digest':self.digest(session.get('mobile_key'))}
        else:
            return False
        join_room(self.CART_ROOM)
        emit('pairing_status', self.public_status(screen=role=='screen'))
        self.presence_changed()
        self.notify_screen()
        return True

    def disconnect(self):
        self.sids.pop(request.sid, None)
        self.presence_changed()
        self.notify_screen()

    def require_socket(self):
        self._expire()
        info = self.sids.get(request.sid)
        allowed = info and ((info['role']=='screen' and self.screen_allowed()) or
                           (info['role']=='mobile' and self.mobile_allowed()))
        if not allowed:
            emit('pairing_required', {'message':'화면의 QR 코드를 스캔하고 연결을 완료하세요.'})
        return bool(allowed)

    @staticmethod
    def valid_origin(value):
        try:
            parsed = urlsplit(value)
            if (parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password
                    or parsed.path not in ('','/') or parsed.query or parsed.fragment or parsed.port == 0):
                return None
            return f'{parsed.scheme}://{parsed.netloc}'
        except (ValueError, AttributeError, TypeError):
            return None

    def default_origin(self):
        configured = os.environ.get('SMARTCART_PUBLIC_URL', '')
        if configured:
            return self.valid_origin(configured) or request.host_url.rstrip('/')
        host = request.host.split(':')[0]
        if host not in ('127.0.0.1','localhost','[','::1'):
            return request.host_url.rstrip('/')
        address = None
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                # 시스템이 로컬 출구 주소만 선택, 데이터를 전송하지 않음.
                probe.connect(('192.0.2.1', 9))
                candidate = probe.getsockname()[0]
                if ip_address(candidate).is_private and not ip_address(candidate).is_loopback:
                    address = candidate
        except OSError:
            pass
        address = address or next((ip for ip in sorted(self.local_addresses) if not ip.startswith('127.') and ':' not in ip), '127.0.0.1')
        port = urlsplit(request.host_url).port or 5000
        return f'{request.scheme}://{address}:{port}'

    @staticmethod
    def qr_svg(value):
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
        qr.add_data(value); qr.make(fit=True)
        matrix = qr.get_matrix()
        size = len(matrix)
        path = ''.join(f'M{x},{y}h1v1h-1z' for y,row in enumerate(matrix) for x,on in enumerate(row) if on)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" shape-rendering="crispEdges">'
                f'<rect width="{size}" height="{size}" fill="white"/><path d="{path}" fill="#102b40"/></svg>')

    def register_routes(self):
        def guarded(function):
            @wraps(function)
            def wrapped(*args, **kwargs):
                with self.lock:
                    self._expire()
                    if request.method == 'POST':
                        origin = request.headers.get('Origin')
                        if not request.is_json or (origin and origin.rstrip('/') != request.host_url.rstrip('/')):
                            return jsonify(error='요청 출처가 올바르지 않습니다, 현재 페이지에서 진행하세요.'), 403
                        if not isinstance(request.get_json(silent=True), dict):
                            return jsonify(error='요청 형식이 올바르지 않습니다, 페이지를 새로고침한 후 다시 시도하세요.'), 400
                    response = function(*args, **kwargs)
                    return response
            return wrapped

        @self.app.after_request
        def private_responses(response):
            if request.path.startswith('/api/pair') or request.path in ('/', '/pair', '/cart'):
                response.headers['Cache-Control'] = 'no-store'
                response.headers['Referrer-Policy'] = 'no-referrer'
            return response

        @self.app.get('/api/pairing/status')
        @guarded
        def pairing_status():
            screen = request.args.get('role') == 'screen'
            if screen and not self.screen_allowed():
                return jsonify(error='카트 화면에서만 가능한 작업입니다.'),403
            data = self.public_status(screen)
            if screen:
                data['public_origin'] = self.default_origin()
            return jsonify(data)

        @self.app.post('/api/pairing/qr')
        @guarded
        def pairing_qr():
            if not self.screen_allowed():
                return jsonify(error='카트 화면에서만 가능한 작업입니다.'),403
            state = self.state()
            if state['bound_hash']:
                return jsonify(error='이미 연결된 휴대폰이 있습니다, 먼저 연결을 해제하세요.'),409
            if state['pending_hash']:
                return jsonify(error='승인 대기 중인 휴대폰이 있습니다, 먼저 승인하거나 거절하세요.'),409
            data = request.get_json(silent=True) or {}
            origin = self.valid_origin(data.get('public_origin') or self.default_origin())
            if not origin:
                return jsonify(error='전체 서버 주소를 입력하세요, 예 http://192.168.1.10:5000.'),400
            token = secrets.token_urlsafe(32)
            expires = int(self.clock()) + self.QR_TTL
            with self.get_db() as conn:
                conn.execute('UPDATE pairing_state SET qr_hash=?,qr_expires=? WHERE id=1', (self.digest(token),expires))
            url = f'{origin}/pair#token={token}'
            self.on_qr()
            self.notify_screen()
            return jsonify(cart_id=self.CART_ID,pair_url=url,qr_svg=self.qr_svg(url),expires_at=expires,server_time=int(self.clock()))

        @self.app.post('/api/pairing/claim')
        @guarded
        def pairing_claim():
            data = request.get_json(silent=True) or {}
            token = data.get('token')
            if not isinstance(token,str) or len(token)!=43:
                return jsonify(error='올바르지 않은 QR 코드입니다, 스캔할 대상 SmartCart 화면의 QR 코드.'),400
            state = self.state()
            if state['bound_hash'] or state['pending_hash']:
                return jsonify(error='카트를 사용 중이거나 승인 대기 중입니다, 화면에서 연결 상태를 확인하세요.'),409
            if not state['qr_hash'] or not hmac.compare_digest(self.digest(token),state['qr_hash']):
                return jsonify(error='QR 코드가 만료되었습니다, 화면의 QR 코드를 갱신한 후 다시 스캔하세요.'),410
            name = data.get('device_name','내 휴대폰')
            if not isinstance(name,str) or not name.strip() or len(name.strip())>24:
                return jsonify(error='휴대폰 이름 길이 1–24 자.'),400
            try:
                user_id = self.before_claim()
            except ValueError as error:
                return jsonify(error=str(error)),400
            key = secrets.token_urlsafe(32)
            pending_id = secrets.token_urlsafe(12)
            expires = int(self.clock()) + self.REQUEST_TTL
            with self.get_db() as conn:
                conn.execute('''UPDATE pairing_state SET qr_hash='',pending_hash=?,pending_id=?,
                    pending_name=?,pending_expires=?,pending_user_id=? WHERE id=1''', (self.digest(key),pending_id,name.strip(),expires,user_id))
            session['mobile_key'] = key
            session.permanent = True
            self.notify_screen()
            return jsonify(pending=True,cart_id=self.CART_ID,pending_expires=expires)

        @self.app.post('/api/pairing/approve')
        @guarded
        def pairing_approve():
            if not self.screen_allowed():
                return jsonify(error='카트 화면에서 연결을 승인하세요.'),403
            state = self.state()
            data = request.get_json(silent=True) or {}
            if not state['pending_hash'] or data.get('pending_id')!=state['pending_id']:
                return jsonify(error='연결 요청이 만료되었거나 변경되었습니다.'),409
            with self.get_db() as conn:
                conn.execute('''UPDATE pairing_state SET bound_hash=pending_hash,bound_name=pending_name,
                    bound_expires=?,pending_hash='',pending_id='',pending_name='',pending_expires=0,
                    qr_hash='',bound_user_id=pending_user_id,generation=generation+1 WHERE id=1''', (int(self.clock())+self.SESSION_TTL,))
            self.after_bound(state['pending_user_id'])
            self.notify_screen()
            return jsonify(bound=True,cart_id=self.CART_ID)

        @self.app.post('/api/pairing/reject')
        @guarded
        def pairing_reject():
            if not self.screen_allowed():
                return jsonify(error='카트 화면에서만 가능한 작업입니다.'),403
            state = self.state()
            data = request.get_json(silent=True) or {}
            if not state['pending_hash'] or data.get('pending_id')!=state['pending_id']:
                return jsonify(error='연결 요청이 만료되었거나 변경되었습니다.'),409
            with self.get_db() as conn:
                conn.execute("""UPDATE pairing_state SET pending_hash='',pending_id='',pending_name='',
                    pending_expires=0,qr_hash='' WHERE id=1""")
            self.notify_screen()
            return jsonify(ok=True)

        @self.app.post('/api/pairing/disconnect')
        @guarded
        def pairing_disconnect():
            if not self.screen_allowed() and not self.mobile_allowed():
                return jsonify(error='해제할 연결이 없습니다.'),403
            with self.get_db() as conn:
                conn.execute("""UPDATE pairing_state SET bound_hash='',bound_name='',bound_expires=0,
                    pending_hash='',pending_id='',pending_name='',pending_expires=0,qr_hash='',
                    generation=generation+1 WHERE id=1""")
            self.binding_lost()
            self._revoke('연결이 해제되었습니다, 화면의 QR 코드를 다시 스캔하세요.')
            session.pop('mobile_key', None)
            self.notify_screen()
            return jsonify(ok=True)
