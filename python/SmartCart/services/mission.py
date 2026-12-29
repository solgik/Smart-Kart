"""쇼핑 작업과 테스트 가능한 시뮬레이션 상태 머신.실제 모터 출력 없음."""
from copy import deepcopy
import json
import math
import time

from route_planner import build_graph,plan_route,path_between
from simulation.adapter import SimulationAdapter

STATE_LABELS={'IDLE':'대기','PAIRING':'연결 대기','READY':'시작 준비','NAVIGATING':'안내 중','FOLLOWING':'따라가기 중',
              'WAITING_USER':'사용자를 기다리는 중','ARRIVED':'진열대 도착','PAUSED':'일시정지됨','OBSTACLE_STOP':'장애물로 정지',
              'LOW_BATTERY':'배터리 부족','ERROR':'시스템 오류','EMERGENCY_STOP':'긴급 정지','COMPLETED':'쇼핑 완료'}


class MissionService:
    UNITS_PER_METER=200.0
    SPEED_MPS=.20
    FOLLOW_DISTANCE=.45
    TRAIL_LIMIT=1.0
    FOLLOW_RANGE=2.5
    HEARTBEAT_TIMEOUT=6.0

    def __init__(self,get_db,accounts,get_shelves,link_info,clock=None):
        self.db=get_db;self.accounts=accounts;self.get_shelves=get_shelves;self.link_info=link_info
        self.clock=clock or time.time;self.adapter=SimulationAdapter();self.data=None
        self.last_heartbeat=0;self.last_screen_heartbeat=0;self.save_elapsed=0;self.notify=lambda:None

    def init_schema(self,conn):
        conn.execute('CREATE TABLE IF NOT EXISTS simulation_state(id INTEGER PRIMARY KEY CHECK(id=1),payload TEXT NOT NULL)')

    def load(self):
        with self.db() as conn:row=conn.execute('SELECT payload FROM simulation_state WHERE id=1').fetchone()
        defaults={'mode':'guide','status':'IDLE','reason':'카트 연결을 기다리는 중','position':[105.0,540.0],
                  'shopping_source':'phone','owner_id':None,'active':False,'running_task':False,'started_at':None,'finished_at':None,
                  'path':[],'target':None,'deferred':[],'trail':[[105.0,540.0]],'revision':0,'completion_kind':None,'planned_route':None,'remaining_points':[],'obstacle_position':None}
        if not row:
            with self.db() as conn:
                legacy_node=conn.execute('SELECT current_node FROM navigation_state WHERE id=1').fetchone()
                legacy_mode=conn.execute('SELECT mode FROM cart_state WHERE id=1').fetchone()
            _,points,_,_=build_graph(self.get_shelves())
            if legacy_node and legacy_node[0] in points:
                defaults['position']=list(points[legacy_node[0]]);defaults['trail']=[list(defaults['position'])]
                self.adapter.inputs['user_position']=list(defaults['position'])
            if legacy_mode and legacy_mode[0] in ('guide','follow'):defaults['mode']=legacy_mode[0]
        if row:
            saved=json.loads(row['payload']);defaults.update(saved.get('mission',{}))
            self.adapter=SimulationAdapter(saved.get('inputs'))
            if defaults['active'] or defaults['status'] in ('NAVIGATING','FOLLOWING'):
                defaults.update(active=False,status='PAUSED',reason='서비스가 재시작되었습니다, 시뮬레이션 조건을 확인하고 계속하세요.',path=[])
        self.data=defaults;self.adapter.stop();self.save()

    def save(self):
        with self.db() as conn:
            conn.execute('INSERT OR REPLACE INTO simulation_state VALUES(1,?)',
                         (json.dumps({'mission':self.data,'inputs':self.adapter.read_inputs()},ensure_ascii=False),))

    def items(self):return self.accounts.items(self.data['owner_id'])

    def route(self,preview_items=None):
        items=self.items() if preview_items is None else preview_items
        position=self.data['position'] if preview_items is None else [105,540]
        eligible=[i for i in items if not i['location'] or i['location']['shelf_code'] not in self.data['deferred']] if preview_items is None else items
        if not any(not i['purchased'] for i in eligible) and any(not i['purchased'] for i in items):eligible=items
        return plan_route(eligible,self.get_shelves(),revision=self.data['revision'],position=position,include_exit=True)

    def bind(self,user_id,source="phone"):
        self.stop_motion()
        self.data.update(shopping_source=source,owner_id=user_id,active=False,running_task=False,status='READY',reason='연결됨, 모드를 선택하고 시작하세요.',
                         started_at=None,finished_at=None,path=[],target=None,deferred=[],completion_kind=None,planned_route=None,remaining_points=[])
        if source=='screen':self.data.update(mode='guide',reason='화면의 목록이 준비되었습니다, 상품을 선택하고 가상 안내를 시작할 수 있습니다.')
        self.last_heartbeat=self.clock();self.commit()

    def detach(self):
        self.stop_motion();self.data.update(shopping_source='phone',owner_id=None,active=False,running_task=False,status='PAIRING',
                                           reason='연결이 해제되었습니다, 시뮬레이션 카트가 정지했습니다.',path=[],target=None)
        self.commit()

    def heartbeat(self):self.last_heartbeat=self.clock()

    def screen_heartbeat(self):self.last_screen_heartbeat=self.clock()

    def wait_for_pairing(self):
        if self.data and self.data.get('shopping_source')!='screen' and not self.data['running_task'] and not self.link_info()['paired']:
            self.stop_motion();self.data.update(status='PAIRING',reason='대기 중 App QR 연결.');self.commit()

    def stop_motion(self):self.adapter.stop();self.data['active']=False

    def commit(self):
        self.data['revision']+=1;self.save();self.notify()

    def safety(self):
        inputs=self.adapter.read_inputs();link=self.link_info()
        if inputs['emergency_stop']:return 'EMERGENCY_STOP','SIMULATION: 긴급 정지 입력이 감지되었습니다, 일반 계속 버튼으로는 해제할 수 없습니다.'
        local=self.data.get('shopping_source')=='screen'
        if not self.data['owner_id']:return 'PAIRING','화면에서 먼저 상품을 선택하거나, QR 코드로 목록을 가져오세요 App 목록.'
        if not local and not link.get('paired'):return 'PAIRING','먼저 카트를 연결하세요.'
        online=link.get('screen_online') if local else link.get('online')
        heartbeat=self.last_screen_heartbeat if local else self.last_heartbeat
        if not inputs['communication_ok'] or not online or self.clock()-heartbeat>self.HEARTBEAT_TIMEOUT:
            return 'ERROR',('화면 연결이 끊겼습니다, 시뮬레이션 카트가 정지했습니다.' if local else '통신이 끊겼습니다, 시뮬레이션 카트가 정지했습니다.')
        if not inputs['sensor_ok']:return 'ERROR','시뮬레이션 센서 오류, 카트가 정지했습니다.'
        if not inputs['localization_ok']:return 'ERROR','시뮬레이션 위치 확인 실패, 자율 이동이 금지됩니다.'
        if inputs['battery_percent']<15:return 'LOW_BATTERY','시뮬레이션 배터리가 부족합니다, 이동을 시작하거나 계속할 수 없습니다.'
        if inputs['obstacle']:return 'OBSTACLE_STOP','앞쪽 시뮬레이션 장애물이 너무 가깝습니다, 카트가 정지했습니다.'
        if not inputs['user_present']:return 'WAITING_USER','시뮬레이션 사용자의 위치를 확인할 수 없습니다, 사용자를 기다리는 중.'
        distance=math.dist(self.data['position'],inputs['user_position'])/self.UNITS_PER_METER
        if self.data['mode']=='follow' and distance>self.FOLLOW_RANGE:
            return 'WAITING_USER','시뮬레이션 사용자가 너무 멀리 있습니다, 카트가 정지하고 기다리는 중입니다.'
        if self.data['mode']=='guide' and not inputs['user_auto_follow'] and distance>self.TRAIL_LIMIT:
            return 'WAITING_USER','시뮬레이션 사용자가 뒤처졌습니다, 사용자가 따라오기를 기다리는 중.'
        return None

    def fault(self,condition):
        self.stop_motion();self.data.update(status=condition[0],reason=condition[1],path=[])
        self.commit()

    def link_lost(self):
        if self.data and self.data['running_task']:
            local=self.data.get('shopping_source')=='screen'
            online=self.link_info().get('screen_online' if local else 'online')
            if not online:self.fault(('ERROR',('화면' if local else '휴대폰')+'연결 끊김, 시뮬레이션 카트가 정지했습니다.다시 연결한 후 수동으로 계속하세요.'))

    def set_mode(self,mode):
        if mode not in ('guide','follow'):raise ValueError('안내 쇼핑과 자유 쇼핑 두 모드만 지원합니다.')
        self.stop_motion();self.data.update(mode=mode,status='READY' if self.data['owner_id'] else 'IDLE',
            reason='모드가 변경되었습니다, 카트가 정지했습니다; 시작을 다시 눌러 주세요.',running_task=False,path=[],target=None,started_at=None,finished_at=None)
        condition=self.safety()
        if condition and condition[0]!='PAIRING':self.data.update(status=condition[0],reason=condition[1])
        self.data['planned_route']=None;self.data['remaining_points']=[]
        self.commit()

    def start(self):
        if self.data['running_task']:raise ValueError('작업이 시작되었습니다; 현재 작업을 계속하거나, 먼저 종료하세요.')
        condition=self.safety()
        if condition:self.fault(condition);raise ValueError(condition[1])
        if self.data['mode']=='guide' and not any(not i['purchased'] for i in self.items()) and (self.route().get('next_stop') or {}).get('kind')!='exit':raise ValueError('아직 담지 않은 상품을 먼저 추가하세요.')
        self.stop_motion();self.data.update(running_task=True,started_at=self.clock(),finished_at=None,deferred=[],completion_kind=None)
        if self.data['mode']=='guide':self.plan_leg()
        else:self.data.update(active=True,status='FOLLOWING',reason='SIMULATION: 시뮬레이션 사용자의 이동을 기다리는 중.')
        self.commit()

    def pause(self):
        if not self.data['running_task']:raise ValueError('진행 중인 작업이 없습니다.')
        if self.data['status'] in ('EMERGENCY_STOP','OBSTACLE_STOP','LOW_BATTERY','ERROR','WAITING_USER'):
            self.stop_motion();self.commit();return
        self.stop_motion();self.data.update(status='PAUSED',reason='사용자가 일시정지함, 시뮬레이션 속도가 0이 되었습니다.',path=[]);self.commit()

    def resume(self):
        if not self.data['running_task']:raise ValueError('쇼핑 또는 따라가기를 먼저 시작하세요.')
        if self.data['status']=='ARRIVED':raise ValueError('진열대에 도착했습니다, 담기 완료 또는 나중에 담기를 먼저 선택하세요.')
        condition=self.safety()
        if condition:self.fault(condition);raise ValueError(condition[1])
        if self.data['mode']=='guide':self.plan_leg()
        else:self.data.update(active=True,status='FOLLOWING',reason='안전 조건 충족, 시뮬레이션 따라가기를 재개합니다.')
        self.commit()

    def finish(self,completed=False):
        self.stop_motion();self.data.update(running_task=False,path=[],target=None,finished_at=self.clock(),
             status='COMPLETED' if completed else ('READY' if self.data['owner_id'] else 'IDLE'),
             reason='이번 작업이 종료되었습니다, 시뮬레이션 카트가 정지했습니다.',completion_kind=self.data['mode'])
        self.data['planned_route']=None;self.data['remaining_points']=[]
        condition=self.safety()
        if condition and condition[0]!='PAIRING':self.data.update(status=condition[0],reason=condition[1])
        self.commit()

    def plan_leg(self):
        self.stop_motion()
        pending=[i for i in self.items() if not i['purchased']]
        route=self.route();target=route['next_stop']
        if not pending and not target:self.finish(completed=True);return
        if not target:
            self.data.update(status='READY',reason='구매할 상품의 이동 가능한 위치가 없습니다, 목록을 확인하세요.',running_task=False,path=[],target=None);return
        self.data['target']=target;self.data['planned_route']=deepcopy(route);self.data['remaining_points']=deepcopy(route['points'][1:])
        path=[]
        for point in route['points']:
            path.append(point)
            if math.dist(point,target['point'])<1e-5:break
        self.data['path']=path[1:]
        if not self.data['path']:
            if target['kind']=='exit':self.finish(completed=True);self.data['reason']='가상 계산대에 도착했습니다, 직접 결제해 주세요.';self.save();return
            self.data.update(status='ARRIVED',reason='진열대 도착, 상품을 담고 확인해 주세요.',active=False)
        else:self.data.update(status='NAVIGATING',reason=('상품을 모두 담았습니다, 가상 계산대로 이동 중입니다.' if target['kind']=='exit' else 'SIMULATION: 이동 중 '+target['shelf_code']+' 진열대.'),active=True)

    def items_changed(self,user_id):
        if user_id!=self.data['owner_id']:return
        was_running=self.data['running_task'];old_status=self.data['status'];self.data['revision']+=1
        self.data['planned_route']=None;self.data['remaining_points']=[]
        if was_running and self.data['mode']=='guide' and old_status not in ('PAUSED','EMERGENCY_STOP','OBSTACLE_STOP','LOW_BATTERY','ERROR','WAITING_USER'):
            condition=self.safety()
            if condition:self.fault(condition);return
            self.plan_leg()
        if old_status in ('PAUSED','EMERGENCY_STOP','OBSTACLE_STOP','LOW_BATTERY','ERROR','WAITING_USER'):
            self.data['target']=None;self.data['path']=[]
        self.save();self.notify()

    def taken(self):
        if self.data['status']!='ARRIVED' or not self.data['target'] or self.data['target']['kind']=='exit':raise ValueError('목표 진열대에 먼저 도착하세요.')
        for item in self.data['target']['items']:self.accounts.update(self.data['owner_id'],item['id'],{'purchased':True})
        self.items_changed(self.data['owner_id'])

    def later(self):
        if self.data['status']!='ARRIVED' or not self.data['target'] or self.data['target']['kind']=='exit':raise ValueError('목표 진열대에 먼저 도착하세요.')
        self.data['deferred'].append(self.data['target']['shelf_code'])
        pending=[i for i in self.items() if not i['purchased'] and i['location'] and i['location']['shelf_code'] not in self.data['deferred']]
        if not pending:
            self.stop_motion();self.data.update(status='PAUSED',reason='남은 진열대는 미뤄 두었습니다; 계속을 누르면 순서를 다시 정합니다.',path=[]);self.data['deferred']=[]
        else:self.plan_leg()
        self.commit()

    def set_inputs(self,data):
        data=dict(data)
        if data.get('obstacle') is True:
            ahead=self.data['path'] or self.route().get('points',[])[1:]
            current=self.data['position'];point=next((p for p in ahead if math.dist(current,p)>1e-6),current)
            distance=math.dist(current,point);ratio=min(35,distance/2)/distance if distance else 0
            self.data['obstacle_position']=[current[i]+(point[i]-current[i])*ratio for i in range(2)]
        if 'user_node' in data:
            graph,points,_,_=build_graph(self.get_shelves());node=data.pop('user_node')
            if node not in graph:raise ValueError('사용자 목표는 이동 가능한 노드여야 합니다.')
            data['user_position']=list(points[node]);data['user_auto_follow']=False
        if data.get('user_auto_follow') is True and data.get('user_present',True):
            data['user_position']=list(self.data['position'])
        self.adapter.set_inputs(data)
        condition=self.safety()
        if self.data['active']:
            if condition:self.fault(condition);return
        elif condition and condition[0]!='PAIRING' and (self.data['owner_id'] or condition[0]=='EMERGENCY_STOP'):
            self.fault(condition);return
        elif self.data['running_task'] and self.data['status'] in ('EMERGENCY_STOP','OBSTACLE_STOP','LOW_BATTERY','ERROR','WAITING_USER') and not self.safety():
            self.data['reason']='시뮬레이션 조건이 복구되었습니다, 계속을 직접 눌러 주세요.'
        elif not self.data['running_task'] and self.data['status'] in ('EMERGENCY_STOP','OBSTACLE_STOP','LOW_BATTERY','ERROR','WAITING_USER') and not condition:
            self.data.update(status='READY' if self.data['owner_id'] else 'IDLE',reason='시뮬레이션 조건이 복구되었습니다, 시작 전에 다시 확인합니다.')
        self.commit()

    def reset_simulation(self):
        self.stop_motion();owner=self.data['owner_id'];mode=self.data['mode']
        self.adapter=SimulationAdapter()
        self.data.update(position=[105.0,540.0],trail=[[105.0,540.0]],active=False,running_task=False,
                         status='READY' if owner else 'IDLE',reason='시뮬레이션 위치와 센서를 초기화했습니다, 목록 유지.',path=[],target=None,
                         started_at=None,finished_at=None,deferred=[],mode=mode)
        self.data['planned_route']=None;self.data['remaining_points']=[];self.data['obstacle_position']=None
        self.commit()

    def tick(self,dt):
        if not self.data:return
        dt=max(0,min(float(dt),.5));self.save_elapsed+=dt
        if self.data['active']:
            condition=self.safety()
            if condition:self.fault(condition);return
            if self.data['mode']=='follow':
                graph,points,_,_=build_graph(self.get_shelves())
                user=self.adapter.inputs['user_position']
                target=min(points,key=lambda key:math.dist(points[key],user))
                path=path_between(self.get_shelves(),self.data['position'],target)
                if not path:
                    self.fault(('ERROR','시뮬레이션 사용자가 이동 불가능한 구역에 있습니다, 따라가기 중지.'));return
                self.data['path']=path[1:]
                remaining=sum(math.dist(a,b) for a,b in zip(path,path[1:]))
                if remaining<=self.FOLLOW_DISTANCE*self.UNITS_PER_METER:
                    self.adapter.stop();self.data['reason']='SIMULATION: 사용자 정지, 따라가기 거리 유지.'
                    self._periodic_save();return
                budget=min(self.SPEED_MPS*self.UNITS_PER_METER*dt,remaining-self.FOLLOW_DISTANCE*self.UNITS_PER_METER)
                self.data['reason']='SIMULATION: 사용자를 저속으로 따라가는 중.'
            else:budget=self.SPEED_MPS*self.UNITS_PER_METER*dt
            before=list(self.data['position']);moved=0
            while budget>1e-7 and self.data['path']:
                point=self.data['path'][0];distance=math.dist(self.data['position'],point)
                if distance<1e-6:self.data['path'].pop(0);continue
                step=min(budget,distance);ratio=step/distance
                self.data['position']=[self.data['position'][i]+(point[i]-self.data['position'][i])*ratio for i in range(2)]
                budget-=step;moved+=step
                if step>=distance-1e-6:
                    self.data['position']=list(point)
                    self.data['path'].pop(0)
                    if self.data['remaining_points'] and math.dist(point,self.data['remaining_points'][0])<1e-5:self.data['remaining_points'].pop(0)
                    # 한 프레임에 한 모퉁이까지만 이동, 모퉁이에서 대각선 경로가 생기지 않도록 함.
                    budget=0
            if moved:
                self.adapter.command_motion((self.data['position'][0]-before[0])/max(dt,.001),(self.data['position'][1]-before[1])/max(dt,.001))
                self.adapter.inputs['battery_percent']=max(0,self.adapter.inputs['battery_percent']-moved/self.UNITS_PER_METER*.1)
                self.data['trail']=(self.data['trail']+[list(self.data['position'])])[-400:]
                if self.data['mode']=='guide' and self.adapter.inputs['user_auto_follow']:self.adapter.inputs['user_position']=before
            else:self.adapter.stop()
            if self.data['mode']=='guide' and not self.data['path']:
                self.adapter.stop()
                if self.data['target'] and self.data['target']['kind']=='exit':
                    self.finish(completed=True);self.data['reason']='가상 계산대에 도착했습니다, 직접 결제해 주세요.';self.commit();return
                self.data.update(active=False,status='ARRIVED',reason='진열대 도착, 상품을 담아 주세요.');self.commit();return
        else:self.adapter.stop()
        self._periodic_save()

    def _periodic_save(self):
        if self.save_elapsed>=1:self.save();self.save_elapsed=0

    def snapshot(self):
        data=deepcopy(self.data);inputs=self.adapter.read_inputs();items=self.items();link=self.link_info()
        end=data['finished_at'] or self.clock();duration=max(0,int(end-data['started_at'])) if data['started_at'] else 0
        graph,points,_,_=build_graph(self.get_shelves())
        route=deepcopy(data['planned_route']) if data.get('planned_route') and data['mode']=='guide' else self.route()
        if data.get('planned_route') and data['mode']=='guide':
            route['points']=[list(data['position'])]+deepcopy(data['remaining_points'])
            route['distance']=round(sum(math.dist(a,b) for a,b in zip(route['points'],route['points'][1:])),2)
        leg=[data['position']]+data['path']
        target_distance=None
        if data['target']:
            if data['status']=='ARRIVED':target_distance=0.0
            else:
                approach=leg if data['path'] else path_between(self.get_shelves(),data['position'],data['target']['node_id'])
                if approach:target_distance=round(sum(math.dist(a,b) for a,b in zip(approach,approach[1:]))/self.UNITS_PER_METER,2)
        elif route.get('next_stop'):
            target_distance=round(route['next_stop']['leg_distance']/self.UNITS_PER_METER,2)
        return {'source':'SIMULATION','cart_id':'SC-001','mode':data['mode'],'state':data['status'],
                'state_label':STATE_LABELS[data['status']],'message':data['reason'],'active':data['active'],
                'running_task':data['running_task'],'position':data['position'],'position_valid':inputs['localization_ok'],
                'user_position':inputs['user_position'],'user_distance_m':round(math.dist(data['position'],inputs['user_position'])/self.UNITS_PER_METER,2) if inputs['localization_ok'] and inputs['user_present'] else None,
                'battery_percent':round(inputs['battery_percent'],1),'speed_mps':round(math.hypot(*self.adapter.velocity)/self.UNITS_PER_METER,3),
                'shopping_source':data.get('shopping_source','phone'),'screen_online':link.get('screen_online',False),'screen_control_ready':bool(link.get('screen_online') and self.clock()-self.last_screen_heartbeat<=self.HEARTBEAT_TIMEOUT),'phone_control_ready':bool(link.get('online') and self.clock()-self.last_heartbeat<=self.HEARTBEAT_TIMEOUT),'velocity':list(self.adapter.velocity),'safety_inputs':inputs,'paired':link.get('paired',False),'phone_online':link.get('online',False),
                'items':items,'target':data['target'],'route':route,'trail':data['trail'],'duration_seconds':duration,
                'target_distance_m':target_distance if inputs['localization_ok'] else None,
                'movement_path':leg,
                'obstacle_position':data['obstacle_position'] if inputs['obstacle'] else None,
                'progress':{'total':len(items),'done':sum(i['purchased'] for i in items),'remaining':sum(not i['purchased'] for i in items)},
                'map':{'units_per_meter':self.UNITS_PER_METER,'width_m':990/self.UNITS_PER_METER,'height_m':610/self.UNITS_PER_METER},
                'user_nodes':[{'id':node,'x':p[0],'y':p[1]} for node,p in points.items() if node in graph]}
