from pathlib import Path
import importlib.util,secrets,sys,tempfile,unittest,math
PROJECT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(PROJECT))


class MVPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        spec=importlib.util.spec_from_file_location('mvp_'+secrets.token_hex(5),PROJECT/'app.py')
        self.app=importlib.util.module_from_spec(spec);sys.modules[spec.name]=self.app;spec.loader.exec_module(self.app)
        self.app.DATABASE_PATH=str(Path(self.temp.name)/'test.db');self.app.init_db()
        self.screen=self.app.app.test_client();self.screen.get('/cart')
        self.phone=self.app.app.test_client();self.phone.post('/api/account/demo',json={'name':'테스트 사용자'})
        self.other=self.app.app.test_client();self.other.post('/api/account/demo',json={'name':'테스트 사용자'})
        self.sockets=[];self.clock=10000.;self.app.missions.clock=lambda:self.clock

    def tearDown(self):
        for client in self.sockets:
            if client.is_connected():client.disconnect()
        self.temp.cleanup()

    def connect(self,http,role):
        client=self.app.socketio.test_client(self.app.app,flask_test_client=http,auth={'role':role});self.sockets.append(client);return client

    def pair(self):
        qr=self.screen.post('/api/pairing/qr',json={'public_origin':'http://localhost'}).get_json()
        token=qr['pair_url'].split('token=')[1]
        self.assertEqual(self.phone.post('/api/pairing/claim',json={'token':token}).status_code,200)
        pending=self.screen.get('/api/pairing/status?role=screen').get_json()['pending']
        response=self.screen.post('/api/pairing/approve',json={'pending_id':pending['id']})
        self.assertEqual(response.status_code,200,response.get_json())
        self.connect(self.phone,'app');self.connect(self.screen,'screen');self.app.missions.heartbeat()

    def add(self,name,quantity=1,http=None):
        response=(http or self.phone).post('/api/items',json={'name':name,'quantity':quantity});self.assertEqual(response.status_code,200,response.get_json());return response.get_json()['items']

    def action(self,name,**kwargs):return self.phone.post('/api/task/action',json={'action':name,**kwargs})

    def tick(self,count=1,heartbeat=True):
        for _ in range(count):
            self.clock+=.2
            if heartbeat:self.app.missions.heartbeat()
            self.app.missions.tick(.2)

    def arrive(self):
        for _ in range(1500):
            if self.app.missions.data['status']!='NAVIGATING':break
            self.tick()
        self.assertEqual(self.app.missions.data['status'],'ARRIVED',self.app.missions.data['reason'])

    def test_app_can_prepare_personal_list_without_pairing(self):
        html=self.phone.get('/').get_data(as_text=True);self.assertIn('data-page="home"',html)
        self.assertEqual(self.phone.get('/api/mvp/state').status_code,200)
        items=self.add('우유',2);self.assertEqual(items[0]['quantity'],2)
        item=items[0]
        self.assertEqual(self.phone.patch('/api/items/'+item['id'],json={'quantity':3,'purchased':True}).status_code,200)
        self.assertIsNone(self.phone.get('/api/mvp/state').get_json()['cart'])
        self.assertEqual(self.action('start').status_code,403)

    def test_accounts_do_not_leak_or_edit_each_other(self):
        item=self.add('사과')[0]
        self.assertEqual(self.other.get('/api/items').get_json()['items'],[])
        self.assertEqual(self.other.patch('/api/items/'+item['id'],json={'purchased':True}).status_code,400)
        self.assertEqual(self.other.delete('/api/items/'+item['id'],json={}).status_code,400)
        self.pair();self.assertEqual(self.other.post('/api/task/action',json={'action':'start'}).status_code,403)

    def test_local_demo_logout_and_return_preserves_list(self):
        self.add('사과',2);before=self.phone.get('/api/items').get_json()['items']
        self.assertEqual(self.phone.post('/api/account/logout',json={}).status_code,200)
        self.assertIn('localAccountForm',self.phone.get('/').get_data(as_text=True))
        self.phone.post('/api/account/demo',json={'name':'계속'})
        self.assertEqual(before,self.phone.get('/api/items').get_json()['items'])

    def test_quantity_validation_and_product_search(self):
        for bad in [0,100,-1,True,'3']:
            self.assertEqual(self.phone.post('/api/items',json={'name':'사과','quantity':bad}).status_code,400)
        products=self.phone.get('/api/catalog?q=우유').get_json()['products'];self.assertTrue(products)
        self.assertTrue(all('우유' in product['name'] for product in products))
        items=self.add('사과',2);items=self.add('사과',3);self.assertEqual(len(items),1);self.assertEqual(items[0]['quantity'],5)
        self.assertEqual(items[0]['location']['shelf_code'],'A01');self.assertIn('x',items[0]['location'])

    def test_guided_movement_arrival_taken_complete(self):
        self.add('우유',2);self.add('사과');self.pair()
        self.assertEqual(self.action('start').status_code,200)
        initial=list(self.app.missions.data['position']);self.tick(4)
        self.assertNotEqual(initial,self.app.missions.data['position'])
        self.arrive();self.assertEqual(self.app.missions.adapter.velocity,[0.,0.])
        self.assertEqual(self.action('taken').status_code,200)
        self.arrive();self.action('taken')
        self.assertEqual(self.app.missions.data['target']['kind'],'exit')
        for _ in range(2000):
            self.tick()
            if self.app.missions.data['status']=='COMPLETED':break
        snapshot=self.app.missions.snapshot();self.assertEqual(snapshot['state'],'COMPLETED');self.assertEqual(snapshot['progress']['remaining'],0)
        self.assertEqual(snapshot['velocity'],[0.,0.])

    def test_moving_trace_stays_on_aisles_and_clear_of_shelves(self):
        from route_planner import point_on_road,segment_hits_shelf
        self.add('사과');self.pair();self.action('start')
        before=list(self.app.missions.data['position'])
        for _ in range(300):
            self.tick();now=self.app.missions.data['position']
            self.assertTrue(point_on_road(now));self.assertFalse(any(segment_hits_shelf(before,now,s) for s in self.app.get_shelves()))
            before=list(now)
            if self.app.missions.data['status']=='ARRIVED':break

    def test_pause_resume_and_mid_segment_list_replan(self):
        self.add('우유');self.pair();self.action('start');self.tick(3);position=list(self.app.missions.data['position'])
        self.action('pause');self.tick(3);self.assertEqual(position,self.app.missions.data['position'])
        self.assertEqual(self.action('resume').status_code,200);self.tick();self.add('빵')
        self.assertNotEqual(self.app.missions.data['status'],'ERROR');self.assertEqual(self.app.missions.data['status'],'NAVIGATING')

    def test_exactly_two_modes_and_switch_stops_motion(self):
        self.add('우유');self.pair();self.action('start');self.tick()
        self.assertEqual(self.action('mode',mode='manual').status_code,400)
        self.assertEqual(self.action('mode',mode='follow').status_code,200)
        self.assertEqual(self.app.missions.adapter.velocity,[0.,0.]);self.assertFalse(self.app.missions.data['active'])
        self.assertEqual(self.app.missions.data['status'],'READY')

    def test_follow_user_movement_and_distance_hold(self):
        self.pair();self.action('mode',mode='follow');self.action('start')
        self.app.missions.set_inputs({'user_node':'road:300:277.5'});self.tick(300)
        snapshot=self.app.missions.snapshot();self.assertEqual(snapshot['state'],'FOLLOWING')
        self.assertEqual(snapshot['speed_mps'],0);self.assertLessEqual(snapshot['user_distance_m'],.46)
        self.assertGreater(snapshot['user_distance_m'],.35)

    def test_user_loss_stops_and_recovery_does_not_auto_resume(self):
        self.pair();self.action('mode',mode='follow');self.action('start')
        self.app.missions.set_inputs({'user_node':'road:300:277.5'});self.tick(2)
        self.app.missions.set_inputs({'user_present':False})
        self.assertEqual(self.app.missions.data['status'],'WAITING_USER');position=list(self.app.missions.data['position'])
        self.app.missions.set_inputs({'user_present':True});self.tick(5)
        self.assertEqual(position,self.app.missions.data['position']);self.assertEqual(self.action('resume').status_code,200)

    def test_follow_too_far_stops(self):
        self.pair();self.action('mode',mode='follow');self.action('start')
        self.app.missions.set_inputs({'user_node':'road:495:157.5'})
        self.assertEqual(self.app.missions.data['status'],'WAITING_USER');self.assertFalse(self.app.missions.data['active'])

    def test_distance_preview_is_computed_before_start(self):
        self.add('우유');self.pair();snapshot=self.app.missions.snapshot()
        self.assertGreater(snapshot['target_distance_m'],0);self.assertEqual(snapshot['source'],'SIMULATION')

    def test_guide_waits_for_user_falling_behind(self):
        self.add('사과');self.pair();self.action('start');self.app.missions.set_inputs({'user_auto_follow':False})
        self.tick(100);self.assertEqual(self.app.missions.data['status'],'WAITING_USER');self.assertEqual(self.app.missions.adapter.velocity,[0.,0.])
        self.app.missions.set_inputs({'user_present':True,'user_auto_follow':True});self.assertFalse(self.app.missions.data['active'])
        self.action('resume');self.assertTrue(self.app.missions.data['active'])

    def test_safety_fault_matrix_and_explicit_resume(self):
        self.add('사과');self.pair()
        cases=[('obstacle',True,False,'OBSTACLE_STOP'),('localization_ok',False,True,'ERROR'),('sensor_ok',False,True,'ERROR'),
               ('communication_ok',False,True,'ERROR'),('battery_percent',8,85,'LOW_BATTERY'),('emergency_stop',True,False,'EMERGENCY_STOP')]
        for key,bad,good,status in cases:
            with self.subTest(key=key):
                self.app.missions.reset_simulation();self.app.missions.heartbeat();self.action('start');self.tick(2)
                self.app.missions.set_inputs({key:bad});self.assertEqual(self.app.missions.data['status'],status)
                self.assertEqual(self.app.missions.adapter.velocity,[0.,0.]);self.assertEqual(self.action('resume').status_code,400)
                self.app.missions.set_inputs({key:good});position=list(self.app.missions.data['position']);self.tick(2)
                self.assertEqual(position,self.app.missions.data['position']);self.assertFalse(self.app.missions.data['active'])
                self.assertEqual(self.action('resume').status_code,200)

    def test_heartbeat_timeout(self):
        self.add('우유');self.pair();self.action('start');self.tick(35,heartbeat=False)
        self.assertEqual(self.app.missions.data['status'],'ERROR');self.assertEqual(self.app.missions.adapter.velocity,[0.,0.])

    def test_idle_fault_is_visible_and_obstacle_has_simulated_position(self):
        self.add('사과');self.pair();self.app.missions.set_inputs({'obstacle':True})
        snapshot=self.app.missions.snapshot();self.assertEqual(snapshot['state'],'OBSTACLE_STOP')
        self.assertIsNotNone(snapshot['obstacle_position']);self.assertFalse(snapshot['active'])
        self.app.missions.set_inputs({'obstacle':False});self.assertEqual(self.app.missions.data['status'],'READY')

    def test_disconnect_and_unpair_stop_but_app_remains_usable(self):
        self.add('우유');self.pair();self.action('start');self.tick()
        response=self.phone.post('/api/pairing/disconnect',json={});self.assertEqual(response.status_code,200)
        self.assertEqual(self.app.missions.adapter.velocity,[0.,0.]);self.assertFalse(self.app.missions.data['running_task'])
        self.assertEqual(self.phone.get('/api/mvp/state').status_code,200);self.assertIn('data-page="home"',self.phone.get('/').get_data(as_text=True))
        self.add('빵');self.assertEqual(len(self.phone.get('/api/items').get_json()['items']),2)

    def test_unknown_items_prevent_false_completion(self):
        self.add('테스트 사용자');self.pair();self.action('start')
        self.assertFalse(self.app.missions.data['active']);self.assertNotEqual(self.app.missions.data['status'],'COMPLETED')
        self.assertTrue(self.app.missions.snapshot()['route']['warnings'])

    def test_screen_confirmation_syncs_personal_purchases(self):
        self.add('우유',3);self.pair();self.action('start');self.arrive()
        response=self.screen.post('/api/task/action',json={'action':'taken','role':'screen'});self.assertEqual(response.status_code,200)
        row=self.phone.get('/api/items').get_json()['items'][0];self.assertTrue(row['purchased']);self.assertEqual(row['quantity'],3)

    def test_later_does_not_mark_item_purchased(self):
        self.add('우유');self.add('사과');self.pair();self.action('start');self.arrive()
        before=self.app.missions.data['target']['shelf_code'];self.action('later')
        self.assertTrue(all(not item['purchased'] for item in self.app.missions.items()))
        self.assertNotEqual(self.app.missions.data['target']['shelf_code'],before)

    def test_restart_does_not_resume_motion(self):
        self.add('우유');self.pair();self.action('start');self.tick(6);self.app.missions.save()
        position=list(self.app.missions.data['position']);self.app.missions.load()
        self.assertEqual(self.app.missions.data['status'],'PAUSED');self.assertFalse(self.app.missions.data['active'])
        self.assertEqual(self.app.missions.data['position'],position);self.assertEqual(self.app.missions.adapter.velocity,[0.,0.])

    def test_first_migration_reuses_valid_legacy_position_and_mode(self):
        with self.app.get_db() as conn:
            conn.execute('DELETE FROM simulation_state')
            conn.execute("UPDATE navigation_state SET current_node='road:105:277.5' WHERE id=1")
            conn.execute("UPDATE cart_state SET mode='follow' WHERE id=1")
        self.app.missions.load()
        self.assertEqual(self.app.missions.data['position'],[105,277.5]);self.assertEqual(self.app.missions.data['mode'],'follow')
        self.assertFalse(self.app.missions.data['active'])

    def test_controller_only_accepts_simulation_inputs(self):
        self.assertEqual(self.other.post('/api/simulation',json={'battery_percent':90}).status_code,403)
        for bad in [{'battery_percent':101},{'obstacle':'yes'},{'motor_pwm':255},{'user_node':'invalid'}]:
            self.assertEqual(self.screen.post('/api/simulation',json=bad).status_code,400)

    def test_unpaired_personal_socket_has_no_cart_subscription(self):
        app=self.connect(self.other,'app');messages=app.get_received()
        self.assertIn('app_updated',{m['name'] for m in messages});self.assertNotIn('system_updated',{m['name'] for m in messages})
        self.add('우유');self.pair();self.action('start');self.tick()
        self.assertNotIn('system_updated',{m['name'] for m in app.get_received()})

    def test_distinct_mobile_screen_templates(self):
        self.assertIn('data-page="list"',self.phone.get('/').get_data(as_text=True))
        screen=self.screen.get('/cart').get_data(as_text=True)
        self.assertIn('screenTaken',screen);self.assertNotIn('catalogQuery',screen)
        self.assertEqual(self.screen.get('/simulator').status_code,200)


if __name__=='__main__':unittest.main(verbosity=2)

