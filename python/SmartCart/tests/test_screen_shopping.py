import unittest
import test_mvp


class ScreenShoppingTests(unittest.TestCase):
    setUp=test_mvp.MVPTests.setUp
    tearDown=test_mvp.MVPTests.tearDown
    connect=test_mvp.MVPTests.connect
    pair=test_mvp.MVPTests.pair
    add=test_mvp.MVPTests.add
    tick=test_mvp.MVPTests.tick
    arrive=test_mvp.MVPTests.arrive

    def local(self,name='사과'):
        sock=self.connect(self.screen,'screen');sock.emit('screen_heartbeat')
        product=next(p for p in self.screen.get('/api/screen/catalog').json['products'] if p['name']==name)
        result=self.screen.post('/api/screen/items',json={'product_id':product['id']})
        self.assertEqual(result.status_code,200,result.json)
        return sock,result.json['cart']

    def screen_action(self,action):return self.screen.post('/api/task/action',json={'action':action,'role':'screen'})

    def test_no_qr_required_for_catalog_and_local_navigation(self):
        sock,data=self.local()
        self.assertFalse(data['paired']);self.assertEqual(data['shopping_source'],'screen')
        self.assertEqual(self.screen_action('start').status_code,200)
        for _ in range(1300):
            self.clock+=.2;sock.emit('screen_heartbeat');self.app.missions.tick(.2)
            if self.app.missions.data['status']=='ARRIVED':break
        self.assertEqual(self.app.missions.data['status'],'ARRIVED')
        result=self.screen_action('taken');self.assertEqual(result.status_code,200)
        self.assertEqual(result.json['cart']['target']['kind'],'exit')
        for _ in range(2000):
            self.clock+=.2;sock.emit('screen_heartbeat');self.app.missions.tick(.2)
            if self.app.missions.data['status']=='COMPLETED':break
        self.assertEqual(self.app.missions.data['status'],'COMPLETED')
        self.assertEqual(self.phone.get('/api/items').json['items'],[])

    def test_screen_api_cannot_be_used_by_untrusted_phone(self):
        self.assertEqual(self.phone.get('/api/screen/catalog').status_code,403)
        self.assertEqual(self.phone.post('/api/screen/items',json={'product_id':1}).status_code,403)
        self.assertEqual(self.phone.post('/api/screen/new-session',json={}).status_code,403)

    def test_screen_disconnect_and_timeout_stop_local_motion(self):
        sock,data=self.local();self.screen_action('start');sock.disconnect()
        self.assertEqual(self.app.missions.data['status'],'ERROR');self.assertFalse(self.app.missions.data['active'])
        sock=self.connect(self.screen,'screen');sock.emit('screen_heartbeat')
        self.assertEqual(self.screen_action('resume').status_code,200)
        self.clock+=7;self.app.missions.tick(.2)
        self.assertEqual(self.app.missions.data['status'],'ERROR');self.assertFalse(self.app.missions.data['active'])

    def test_guest_safety_faults_still_block_start(self):
        self.local()
        for flag,value in [('emergency_stop',True),('obstacle',True),('battery_percent',10),('sensor_ok',False),('localization_ok',False),('communication_ok',False),('user_present',False)]:
            self.app.missions.reset_simulation();self.app.missions.screen_heartbeat();self.app.missions.set_inputs({flag:value})
            self.assertEqual(self.screen_action('start').status_code,400,(flag,self.app.missions.data))
            self.assertFalse(self.app.missions.data['active'])

    def test_local_edit_pauses_and_new_customer_is_empty(self):
        sock,data=self.local();item=data['items'][0];self.screen_action('start')
        response=self.screen.patch('/api/screen/items/'+item['id'],json={'quantity':2})
        self.assertEqual(response.status_code,200);self.assertEqual(response.json['cart']['state'],'PAUSED')
        self.assertEqual(self.screen.post('/api/screen/new-session',json={}).status_code,409)
        self.screen_action('finish');new=self.screen.post('/api/screen/new-session',json={})
        self.assertEqual(new.status_code,200);self.assertEqual(new.json['cart']['items'],[])

    def test_qr_import_switches_to_phone_list_and_syncs_edits(self):
        self.local('사과');self.add('우유',2);self.pair()
        data=self.screen.get('/api/mvp/state?role=screen').json['cart']
        self.assertEqual(data['shopping_source'],'phone');self.assertEqual([i['name'] for i in data['items']],['우유'])
        self.assertEqual(self.screen.post('/api/screen/new-session',json={}).status_code,409)
        item=data['items'][0]
        self.assertEqual(self.screen.patch('/api/screen/items/'+item['id'],json={'quantity':3}).status_code,200)
        self.assertEqual(self.phone.get('/api/items').json['items'][0]['quantity'],3)
        self.assertEqual(self.screen_action('start').status_code,200)

    def test_running_local_task_cannot_be_replaced_by_scan(self):
        self.local();self.screen_action('start')
        qr=self.screen.post('/api/pairing/qr',json={'public_origin':'http://localhost'}).json
        token=qr['pair_url'].split('token=')[1]
        response=self.phone.post('/api/pairing/claim',json={'token':token})
        self.assertEqual(response.status_code,400);self.assertEqual(self.app.missions.data['shopping_source'],'screen')
        self.assertTrue(self.app.missions.data['running_task'])

    def test_pending_pair_blocks_local_start_until_decision(self):
        self.local();qr=self.screen.post('/api/pairing/qr',json={'public_origin':'http://localhost'}).json
        self.phone.post('/api/pairing/claim',json={'token':qr['pair_url'].split('token=')[1]})
        self.assertEqual(self.screen_action('start').status_code,400)
        pending=self.screen.get('/api/pairing/status?role=screen').json['pending']
        self.screen.post('/api/pairing/reject',json={'pending_id':pending['id']})
        self.assertEqual(self.screen_action('start').status_code,200)

    def test_screen_reload_does_not_auto_resume(self):
        self.local();self.screen_action('start');self.app.missions.load()
        self.assertEqual(self.app.missions.data['shopping_source'],'screen');self.assertEqual(self.app.missions.data['status'],'PAUSED')
        self.assertFalse(self.app.missions.data['active'])
