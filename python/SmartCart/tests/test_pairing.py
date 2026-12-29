from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import importlib.util
import secrets
import sys
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))


def load_backend(name,database):
    spec=importlib.util.spec_from_file_location(name,PROJECT/'app.py')
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    module.DATABASE_PATH=str(database);module.init_db()
    return module


class PairingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.database=Path(self.temp.name)/'test.db'
        self.backend=load_backend('smartcart_pairing_test_'+secrets.token_hex(4),self.database)
        self.manager=self.backend.pairing
        self.screen=self.backend.app.test_client()
        self.phone=self.backend.app.test_client()
        self.outsider=self.backend.app.test_client()
        self.assertEqual(self.screen.get('/cart').status_code,200)
        self.sockets=[]

    def tearDown(self):
        for client in self.sockets:
            if client.is_connected():client.disconnect()
        self.temp.cleanup()

    def qr(self):
        response=self.screen.post('/api/pairing/qr',json={'public_origin':'http://localhost'})
        self.assertEqual(response.status_code,200)
        data=response.get_json()
        return parse_qs(urlsplit(data['pair_url']).fragment)['token'][0],data

    def claim(self,phone=None,token=None):
        if token is None:token,_=self.qr()
        response=(phone or self.phone).post('/api/pairing/claim',json={'token':token,'device_name':'테스트 사용자'})
        self.assertEqual(response.status_code,200)
        pending=self.screen.get('/api/pairing/status?role=screen').get_json()['pending']
        return pending

    def pair(self,phone=None):
        pending=self.claim(phone)
        response=self.screen.post('/api/pairing/approve',json={'pending_id':pending['id']})
        self.assertEqual(response.status_code,200)
        return pending

    def socket(self,http,role):
        client=self.backend.socketio.test_client(self.backend.app,flask_test_client=http,auth={'role':role})
        self.sockets.append(client)
        return client

    @staticmethod
    def received(client):
        return {item['name']:item['args'][0] for item in client.get_received()}

    def test_unpaired_mobile_browses_app_without_cart_control(self):
        html=self.phone.get('/').get_data(as_text=True)
        self.assertIn('localAccountForm',html)
        self.assertIn('id="shoppingList"',html)
        self.assertIn('id="routePath"',html)
        self.assertFalse(self.socket(self.phone,'mobile').is_connected())
        self.assertFalse(self.socket(self.phone,'screen').is_connected())

    def test_remote_phone_cannot_bootstrap_screen_role(self):
        response=self.phone.get('/cart',environ_overrides={'REMOTE_ADDR':'192.168.1.200'})
        self.assertEqual(response.status_code,403)
        self.assertEqual(self.phone.post('/api/pairing/qr',json={}).status_code,403)
        self.assertEqual(self.phone.get('/api/pairing/status?role=screen').status_code,403)

    def test_qr_expiry_and_refresh_invalidate_old_token(self):
        old,data=self.qr()
        new,_=self.qr()
        self.assertNotEqual(old,new)
        self.assertEqual(self.phone.post('/api/pairing/claim',json={'token':old}).status_code,410)
        self.manager.clock=lambda:data['expires_at']+1
        self.assertEqual(self.phone.post('/api/pairing/claim',json={'token':new}).status_code,410)

    def test_invalid_qr_and_invalid_json(self):
        self.assertEqual(self.phone.post('/api/pairing/claim',json={'token':'invalid'}).status_code,400)
        self.assertEqual(self.phone.post('/api/pairing/claim',json=['invalid']).status_code,400)
        self.assertEqual(self.screen.post('/api/pairing/qr',json={'public_origin':'javascript:alert(1)'}).status_code,400)
        self.assertEqual(self.screen.post('/api/pairing/qr',json={'public_origin':'http://x:0'}).status_code,400)

    def test_qr_single_use_and_screen_confirmation_required(self):
        token,_=self.qr();pending=self.claim(token=token)
        self.assertTrue(self.phone.get('/api/pairing/status').get_json()['pending'])
        self.assertFalse(self.phone.get('/api/pairing/status').get_json()['paired'])
        self.assertFalse(self.socket(self.phone,'mobile').is_connected())
        self.assertEqual(self.outsider.post('/api/pairing/claim',json={'token':token}).status_code,409)
        self.assertEqual(self.phone.post('/api/pairing/approve',json={'pending_id':pending['id']}).status_code,403)
        self.assertEqual(self.screen.post('/api/pairing/approve',json={'pending_id':pending['id']}).status_code,200)
        self.assertTrue(self.phone.get('/api/pairing/status').get_json()['paired'])
        self.assertEqual(self.screen.post('/api/pairing/qr',json={}).status_code,409)

    def test_rejected_and_timed_out_pending_requests(self):
        pending=self.claim()
        self.assertEqual(self.screen.post('/api/pairing/reject',json={'pending_id':pending['id']}).status_code,200)
        self.assertFalse(self.phone.get('/api/pairing/status').get_json()['pending'])
        self.assertFalse(self.socket(self.phone,'mobile').is_connected())
        self.claim()
        expires=self.manager.state()['pending_expires']
        self.manager.clock=lambda:expires+1
        self.assertFalse(self.phone.get('/api/pairing/status').get_json()['pending'])
        self.assertEqual(self.screen.post('/api/pairing/approve',json={'pending_id':pending['id']}).status_code,409)

    def test_authorized_room_sync_and_existing_navigation(self):
        self.pair()
        screen=self.socket(self.screen,'screen');phone=self.socket(self.phone,'mobile')
        self.received(screen);self.received(phone)
        response=self.phone.post('/api/items',json={'name':'사과','quantity':2})
        self.assertEqual(response.status_code,200)
        a,b=self.received(screen),self.received(phone)
        self.assertEqual(a['system_updated']['items'],b['system_updated']['items'])
        self.assertEqual(a['system_updated']['items'][0]['quantity'],2)
        self.assertEqual(self.phone.post('/api/task/action',json={'action':'start'}).status_code,200)
        self.assertEqual(self.phone.post('/api/task/action',json={'action':'pause'}).status_code,200)
        self.assertEqual(self.backend.missions.data['status'],'PAUSED')

    def test_unpair_revokes_old_socket_and_keeps_shopping_data(self):
        self.pair();phone=self.socket(self.phone,'mobile');screen=self.socket(self.screen,'screen')
        self.received(phone);self.received(screen)
        self.phone.post('/api/items',json={'name':'우유'})
        before=self.phone.get('/api/items').get_json()['items']
        self.assertEqual(self.screen.post('/api/pairing/disconnect',json={}).status_code,200)
        self.assertFalse(phone.is_connected())
        self.assertFalse(self.socket(self.phone,'mobile').is_connected())
        self.assertFalse(self.phone.get('/api/pairing/status').get_json()['paired'])
        self.assertEqual(before,self.phone.get('/api/items').get_json()['items'])
        self.assertIn('data-page="home"',self.phone.get('/').get_data(as_text=True))
        self.pair(self.outsider)
        self.assertTrue(self.socket(self.outsider,'mobile').is_connected())
        self.assertFalse(self.socket(self.phone,'mobile').is_connected())

    def test_mobile_can_unpair_own_binding(self):
        self.pair()
        self.assertEqual(self.outsider.post('/api/pairing/disconnect',json={}).status_code,403)
        self.assertEqual(self.phone.post('/api/pairing/disconnect',json={}).status_code,200)
        self.assertFalse(self.phone.get('/api/pairing/status').get_json()['paired'])

    def test_offline_does_not_revoke_binding(self):
        self.pair();phone=self.socket(self.phone,'mobile')
        self.assertTrue(self.screen.get('/api/pairing/status?role=screen').get_json()['mobile_online'])
        phone.disconnect()
        status=self.screen.get('/api/pairing/status?role=screen').get_json()
        self.assertTrue(status['bound']);self.assertFalse(status['mobile_online'])
        self.assertTrue(self.socket(self.phone,'mobile').is_connected())

    def test_expired_binding_revokes_mobile(self):
        self.pair();phone=self.socket(self.phone,'mobile')
        expires=self.manager.state()['bound_expires'];self.manager.clock=lambda:expires+1
        self.assertFalse(self.phone.get('/api/pairing/status').get_json()['paired'])
        self.assertFalse(phone.is_connected())

    def test_pairing_survives_server_restart(self):
        self.pair()
        cookie=self.phone.get_cookie('session').value
        secret=self.backend.app.config['SECRET_KEY']
        restarted=load_backend('smartcart_pairing_restart_'+secrets.token_hex(4),self.database)
        self.assertEqual(restarted.app.config['SECRET_KEY'],secret)
        phone=restarted.app.test_client();phone.set_cookie('session',cookie)
        self.assertTrue(phone.get('/api/pairing/status').get_json()['paired'])
        self.assertIn('id="shoppingList"',phone.get('/').get_data(as_text=True))

    def test_wrong_origin_and_non_json_mutations_rejected(self):
        self.assertEqual(self.screen.post('/api/pairing/qr',json={},headers={'Origin':'https://other.example'}).status_code,403)
        self.assertEqual(self.screen.post('/api/pairing/qr',data='x').status_code,403)
        self.assertEqual(self.screen.post('/api/pairing/qr',json={},headers={'Origin':'http://localhost'}).status_code,200)

    def test_public_status_does_not_leak_pairing_credentials(self):
        self.claim()
        status=self.outsider.get('/api/pairing/status').get_json()
        self.assertFalse(status['pending']);self.assertFalse(status['paired'])
        for field in ('qr_hash','pending_hash','bound_hash','signing_secret','pending_id','device_name'):
            self.assertNotIn(field,status)
        response=self.phone.get('/pair')
        self.assertEqual(response.headers.get('Cache-Control'),'no-store')
        self.assertEqual(response.headers.get('Referrer-Policy'),'no-referrer')


if __name__=='__main__':unittest.main(verbosity=2)


