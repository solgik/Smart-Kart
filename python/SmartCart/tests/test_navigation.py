from pathlib import Path
import importlib.util,itertools,math,secrets,sys,tempfile,unittest
PROJECT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(PROJECT))
import route_planner as planner

class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        spec=importlib.util.spec_from_file_location('nav_'+secrets.token_hex(4),PROJECT/'app.py')
        self.backend=importlib.util.module_from_spec(spec);sys.modules[spec.name]=self.backend;spec.loader.exec_module(self.backend)
        self.backend.DATABASE_PATH=str(Path(self.temp.name)/'test.db');self.backend.init_db();self.shelves=self.backend.get_shelves()
        self.items=[{'id':i,'name':code,'purchased':False,'location':{'area':'테스트 사용자','shelf_code':code}} for i,code in enumerate(['A01','B02','C01'])]
    def tearDown(self):self.temp.cleanup()
    def test_dijkstra_uses_weighted_shortest_path(self):
        graph={'a':{'b':10,'c':1},'b':{},'c':{'b':2},'isolated':{}}
        distances,previous=planner.dijkstra(graph,'a')
        self.assertEqual(distances['b'],3);self.assertNotIn('isolated',distances)
        self.assertEqual(planner.reconstruct_path(previous,'a','b'),['a','c','b'])
    def test_all_edges_avoid_shelves(self):
        graph,points,access,_=planner.build_graph(self.shelves);self.assertEqual(len(access),20)
        for start,edges in graph.items():
            for end in edges:
                self.assertFalse(any(planner.segment_hits_shelf(points[start],points[end],s) for s in self.shelves))
    def test_exact_visit_order_matches_exhaustive_solution(self):
        graph,_,access,_=planner.build_graph(self.shelves)
        shortest={n:planner.dijkstra(graph,n)[0] for n in graph}
        targets=[access[item['location']['shelf_code']] for item in self.items]
        route=planner.plan_route(self.items,self.shelves,include_exit=False)
        expected=min(sum(shortest[a][b] for a,b in zip(sequence,sequence[1:])) for order in itertools.permutations(targets) for sequence in [('entrance',*order)])
        self.assertEqual(route['distance'],expected)
    def test_current_shelf_first_and_shared_shelf_merged(self):
        _,_,access,_=planner.build_graph(self.shelves)
        route=planner.plan_route(self.items+[dict(self.items[0],id=99)],self.shelves,access['C01'],include_exit=False)
        self.assertEqual(route['next_stop']['shelf_code'],'C01')
        self.assertEqual(len(next(s for s in route['stops'] if s['shelf_code']=='A01')['items']),2)
    def test_unknown_unreachable_and_empty(self):
        unknown=[{'id':99,'name':'테스트 사용자','purchased':False,'location':None}]
        self.assertEqual(planner.plan_route(unknown,self.shelves)['status'],'unavailable')
        blocked=self.shelves+[{'shelf_code':'BLOCK','area':'테스트 사용자','map_x':130,'map_y':135}]
        self.assertEqual(planner.plan_route(self.items[:1],blocked)['status'],'unavailable')
        self.assertEqual(planner.plan_route([],self.shelves)['points'],[])
    def test_mid_edge_position_does_not_teleport_or_cut_corner(self):
        route=planner.plan_route(self.items,self.shelves,position=[105,530],include_exit=False)
        self.assertEqual(route['points'][0],[105,530])
        for a,b in zip(route['points'],route['points'][1:]):
            self.assertTrue(a[0]==b[0] or a[1]==b[1])
            self.assertFalse(any(planner.segment_hits_shelf(a,b,s) for s in self.shelves))
    def test_invalid_position_and_follow_path(self):
        self.assertEqual(planner.plan_route(self.items,self.shelves,position=[100,100])['status'],'blocked')
        path=planner.path_between(self.shelves,[105,530],'road:300:277.5');self.assertTrue(path)
        self.assertEqual(path[0],[105,530]);self.assertEqual(path[-1],[300,277.5])

if __name__=='__main__':unittest.main(verbosity=2)
