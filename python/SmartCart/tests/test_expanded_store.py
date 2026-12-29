import unittest
import test_mvp
from route_planner import build_graph,plan_route,segment_hits_shelf

class ExpandedStoreTests(unittest.TestCase):
    setUp=test_mvp.MVPTests.setUp
    tearDown=test_mvp.MVPTests.tearDown
    connect=test_mvp.MVPTests.connect
    tick=test_mvp.MVPTests.tick

    def test_new_catalog_products_are_reachable_and_route_ends_at_checkout(self):
        self.screen.get('/cart')
        products=self.screen.get('/api/screen/catalog').json['products']
        expected={'블록':'G01','블루투스 이어폰':'H01','캐리어':'I01','캠핑 랜턴':'J02'}
        sock=self.connect(self.screen,'screen');sock.emit('screen_heartbeat')
        for name,code in expected.items():
            p=next(p for p in products if p['name']==name)
            self.assertEqual(p['shelf_code'],code)
            result=self.screen.post('/api/screen/items',json={'product_id':p['id']})
            self.assertEqual(result.status_code,200)
        cart=result.json['cart'];self.assertFalse(cart['route']['warnings'])
        self.assertEqual({s['shelf_code'] for s in cart['route']['stops'] if s['kind']!='exit'},set(expected.values()))
        self.assertEqual(cart['route']['stops'][-1]['kind'],'exit')
        for a,b in zip(cart['route']['points'],cart['route']['points'][1:]):
            self.assertFalse(any(segment_hits_shelf(a,b,s) for s in self.app.get_shelves()))

    def test_restart_seed_is_additive_and_idempotent(self):
        self.screen.get('/cart');products=self.screen.get('/api/screen/catalog').json['products']
        apple=next(p for p in products if p['name']=='사과')
        with self.app.get_db() as c:
            c.execute("UPDATE supermarket_shelves SET area='테스트 사용자' WHERE shelf_code='A01'")
        self.app.init_db();self.app.init_db()
        with self.app.get_db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM supermarket_shelves").fetchone()[0],20)
            self.assertEqual(c.execute("SELECT count(*) FROM catalog_products").fetchone()[0],38)
            self.assertEqual(c.execute("SELECT area FROM supermarket_shelves WHERE shelf_code='A01'").fetchone()[0],'테스트 사용자')
            self.assertEqual(c.execute("SELECT id FROM catalog_products WHERE name='사과'").fetchone()[0],apple['id'])

    def test_extended_simulated_trip_reaches_travel_shelf_and_checkout(self):
        self.screen.get('/cart');sock=self.connect(self.screen,'screen');sock.emit('screen_heartbeat')
        p=next(p for p in self.screen.get('/api/screen/catalog').json['products'] if p['name']=='목베개')
        self.screen.post('/api/screen/items',json={'product_id':p['id']})
        self.assertEqual(self.screen.post('/api/task/action',json={'action':'start','role':'screen'}).status_code,200)
        for _ in range(6000):
            self.clock+=.2;sock.emit('screen_heartbeat');self.app.missions.tick(.2)
            if self.app.missions.data['status']=='ARRIVED':break
        self.assertEqual(self.app.missions.data['status'],'ARRIVED')
        self.assertEqual(self.app.missions.data['target']['shelf_code'],'I02')
        self.screen.post('/api/task/action',json={'action':'taken','role':'screen'})
        for _ in range(6000):
            self.clock+=.2;sock.emit('screen_heartbeat');self.app.missions.tick(.2)
            if self.app.missions.data['status']=='COMPLETED':break
        self.assertEqual(self.app.missions.data['status'],'COMPLETED')
        self.assertEqual(self.app.missions.data['position'],[495,540])
