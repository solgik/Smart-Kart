from abc import ABC,abstractmethod
from copy import deepcopy
import math


class HardwarePort(ABC):
    """향후 하드웨어 드라이버의 구현 포트; 이 버전은 시뮬레이션 구동만 지원합니다."""
    @abstractmethod
    def read_inputs(self):pass
    @abstractmethod
    def command_motion(self,vx,vy):pass
    @abstractmethod
    def stop(self):pass


class SimulationAdapter(HardwarePort):
    source='SIMULATION'

    def __init__(self,inputs=None):
        self.inputs={'battery_percent':85.0,'obstacle':False,'user_present':True,'localization_ok':True,
                     'sensor_ok':True,'communication_ok':True,'emergency_stop':False,
                     'user_position':[105.0,540.0],'user_auto_follow':True}
        if inputs:self.inputs.update(inputs)
        self.velocity=[0.0,0.0]

    def read_inputs(self):return deepcopy(self.inputs)

    def command_motion(self,vx,vy):
        if not all(isinstance(value,(int,float)) and math.isfinite(value) for value in [vx,vy]):raise ValueError('시뮬레이션 속도가 올바르지 않습니다.')
        self.velocity=[float(vx),float(vy)]

    def stop(self):self.velocity=[0.0,0.0]

    def set_inputs(self,data):
        flags=['obstacle','user_present','localization_ok','sensor_ok','communication_ok','emergency_stop','user_auto_follow']
        for name in data:
            if name not in flags+['battery_percent','user_position']:raise ValueError('지원하지 않는 시뮬레이션 입력입니다.')
        values=deepcopy(self.inputs)
        for name in flags:
            if name in data:
                if type(data[name]) is not bool:raise ValueError('시뮬레이션 스위치는 불리언 값이어야 합니다.')
                values[name]=data[name]
        if 'battery_percent' in data:
            value=data['battery_percent']
            if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=100:raise ValueError('시뮬레이션 배터리 범위 0–100%.')
            values['battery_percent']=float(value)
        if 'user_position' in data:
            value=data['user_position']
            if not isinstance(value,list) or len(value)!=2 or not all(type(x) in (int,float) and math.isfinite(x) for x in value):raise ValueError('시뮬레이션 사용자 좌표가 올바르지 않습니다.')
            values['user_position']=list(value)
        self.inputs=values
