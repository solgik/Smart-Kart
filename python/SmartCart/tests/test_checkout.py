import unittest
import test_screen_shopping
from route_planner import build_graph

class CheckoutTests(unittest.TestCase):
    setUp=test_screen_shopping.ScreenShoppingTests.setUp
    tearDown=test_screen_shopping.ScreenShoppingTests.tearDown
    connect=test_screen_shopping.ScreenShoppingTests.connect
    local=test_screen_shopping.ScreenShoppingTests.local
    screen_action=test_screen_shopping.ScreenShoppingTests.screen_action

    def to_checkout(self):
        sock,data=self.local();self.assertEqual(self.screen_action('start').status_code,200)
        for _ in range(1500):
            self.clock+=.2;sock.emit('screen_heartbeat');self.app.missions.tick(.2)
            if self.app.missions.data['status']=='ARRIVED':break
        self.assertEqual(self.screen_action('taken').status_code,200)
        self.assertEqual(self.app.missions.data['target']['kind'],'exit')
        self.assertTrue(self.app.missions.data['active'])
        return sock

    def test_all_goods_taken_then_reach_actual_checkout_node(self):
        sock=self.to_checkout()
        self.assertEqual(self.app.missions.snapshot()['progress']['remaining'],0)
        self.assertNotEqual(self.app.missions.data['status'],'COMPLETED')
        for _ in range(2000):
            self.clock+=.2;sock.emit('screen_heartbeat');self.app.missions.tick(.2)
            if self.app.missions.data['status']=='COMPLETED':break
        _,points,_,_=build_graph(self.app.get_shelves())
        self.assertEqual(self.app.missions.data['position'],list(points['exit']))
        self.assertEqual(self.app.missions.data['status'],'COMPLETED')
        self.assertFalse(self.app.missions.data['active'])
        self.assertIn('직접 결제',self.app.missions.data['reason'])

    def test_checkout_obstacle_stop_requires_explicit_resume(self):
        self.to_checkout();self.app.missions.set_inputs({'obstacle':True})
        self.assertFalse(self.app.missions.data['active'])
        self.assertEqual(self.screen_action('resume').status_code,400)
        self.app.missions.set_inputs({'obstacle':False})
        self.assertFalse(self.app.missions.data['active'])
        self.assertEqual(self.screen_action('resume').status_code,200)
        self.assertEqual(self.app.missions.data['target']['kind'],'exit')

    def test_checkout_restart_preserves_destination_and_pauses(self):
        self.to_checkout();self.app.missions.load()
        self.assertEqual(self.app.missions.data['status'],'PAUSED')
        self.assertFalse(self.app.missions.data['active'])
        self.assertEqual(self.app.missions.data['target']['kind'],'exit')

    def test_unknown_product_does_not_skip_to_checkout(self):
        sock,data=self.local();uid=self.app.missions.data['owner_id']
        self.app.accounts.add(uid,name='테스트 사용자');self.app.missions.items_changed(uid)
        self.assertEqual(self.screen_action('start').status_code,200)
        for _ in range(1500):
            self.clock+=.2;sock.emit('screen_heartbeat');self.app.missions.tick(.2)
            if self.app.missions.data['status']=='ARRIVED':break
        self.screen_action('taken')
        self.assertEqual(self.app.missions.snapshot()['progress']['remaining'],1)
        self.assertIsNone(self.app.missions.data['target'])
        self.assertFalse(self.app.missions.data['active'])
