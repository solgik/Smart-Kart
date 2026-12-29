"""가상 통로 그래프、Dijkstra 및 여러 진열대 경로 계획.모든 거리는 지도 단위."""
import heapq
import math

SHELF_WIDTH = 140
SHELF_HEIGHT = 65
CLEARANCE = 5  # 중심선은 진열대를 피함, 경로 선 두께 여유 확보; 실제 카트 크기가 아님.
EXACT_LIMIT = 12
ROAD_X = (105, 202.5, 300, 397.5, 495, 592.5, 690, 787.5, 885)
ROAD_Y = (157.5, 277.5, 397.5, 517.5)
ROAD_RECTS = (
    (175, 40, 55, 490), (370, 40, 55, 490), (565, 40, 55, 490), (760, 40, 55, 490),
    *((25, y, 940, 35) for y in (140, 260, 380, 500)),
    (89, 517.5, 32, 30.5), (479, 517.5, 32, 30.5),
)


def grid_id(x, y):
    return f'road:{x:g}:{y:g}'


def point_on_road(point):
    x, y = point
    return any(rx <= x <= rx+w and ry <= y <= ry+h for rx, ry, w, h in ROAD_RECTS)


def segment_hits_shelf(a, b, shelf, clearance=CLEARANCE):
    """닫힌 구간 교차 검사: 경계 접촉도 충돌로 취급.모든 도로는 수평 또는 수직."""
    left = shelf['map_x'] - clearance
    right = shelf['map_x'] + SHELF_WIDTH + clearance
    top = shelf['map_y'] - clearance
    bottom = shelf['map_y'] + SHELF_HEIGHT + clearance
    if a[1] == b[1]:
        return top <= a[1] <= bottom and max(min(a[0], b[0]), left) <= min(max(a[0], b[0]), right)
    if a[0] == b[0]:
        return left <= a[0] <= right and max(min(a[1], b[1]), top) <= min(max(a[1], b[1]), bottom)
    raise ValueError('도로는 수평 또는 수직이어야 합니다')


def build_graph(shelves):
    """가로 통로와 세로 통로 두 개 연결; 입구/출구는 별도 통로로 연결.

    진열대 좌표 변경 시, 충돌하는 노드와 간선 제거, 진열대 중심에 직접 연결하지 않음.
    """
    all_points = {grid_id(x, y): (x, y) for y in ROAD_Y for x in ROAD_X}
    all_points.update(entrance=(105, 540), exit=(495, 540))
    points = {key: point for key, point in all_points.items()
              if point_on_road(point) and not any(segment_hits_shelf(point, point, s) for s in shelves)}
    graph = {key: {} for key in points}

    def connect(a, b):
        if a not in points or b not in points:
            return
        p, q = points[a], points[b]
        if any(segment_hits_shelf(p, q, s) for s in shelves):
            return
        # 고정 통로의 직선 간선; 대각선 지름길 생성 금지.
        weight = math.dist(p, q)
        graph[a][b] = weight
        graph[b][a] = weight

    for y in ROAD_Y:
        for x, next_x in zip(ROAD_X, ROAD_X[1:]):
            connect(grid_id(x, y), grid_id(next_x, y))
    for x in (202.5, 397.5, 592.5, 787.5):
        for y, next_y in zip(ROAD_Y, ROAD_Y[1:]):
            connect(grid_id(x, y), grid_id(x, next_y))
    connect('entrance', grid_id(105, 517.5))
    connect('exit', grid_id(495, 517.5))

    access = {}
    for shelf in shelves:
        # 상품 수령 위치는 진열대 아래 통로 중심, 진열대 아래 경계로부터 27.5 단위.
        key = grid_id(shelf['map_x'] + SHELF_WIDTH/2, shelf['map_y'] + SHELF_HEIGHT + 27.5)
        if key in graph:
            access[shelf['shelf_code']] = key
    return graph, points, access, all_points


def dijkstra(graph, start):
    """단일 시작점의 최단 거리와 이전 노드 반환; 도달 불가능한 노드는 제외 distances 내부."""
    if start not in graph:
        return {}, {}
    distances, previous = {start: 0.0}, {}
    queue = [(0.0, start)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance != distances.get(node):
            continue
        for neighbor, weight in graph[node].items():
            if not math.isfinite(weight) or weight < 0:
                raise ValueError('Dijkstra 간선 가중치는 유한한 음이 아닌 값이어야 합니다')
            candidate = distance + weight
            if candidate < distances.get(neighbor, math.inf):
                distances[neighbor] = candidate
                previous[neighbor] = node
                heapq.heappush(queue, (candidate, neighbor))
    return distances, previous


def reconstruct_path(previous, start, end):
    if start == end:
        return [start]
    path = [end]
    while path[-1] != start:
        if path[-1] not in previous:
            return []
        path.append(previous[path[-1]])
    return list(reversed(path))


def visit_order(stops, start, end, shortest):
    """소규모 Held–Karp 정확한 해법; 초과 시 확장 12 개 지점 이후 최근접 및 2-opt."""
    # 현재 지점의 상품을 먼저 처리; 같은 거리라도 도착한 진열대를 뒤로 배치하지 않음.
    here = [stop for stop in stops if stop['node_id'] == start]
    if here:
        away = [stop for stop in stops if stop['node_id'] != start]
        order, method = visit_order(away, start, end, shortest) if away else ([], 'exact_dp')
        return here + order, method
    size = len(stops)
    if not size:
        return [], 'none'
    nodes = [stop['node_id'] for stop in stops]

    def distance(a, b):
        return shortest[a][0][b]

    def end_cost(node):
        return distance(node, end) if end else 0

    if size <= EXACT_LIMIT:
        costs, parent = {}, {}
        for i, node in enumerate(nodes):
            costs[1 << i, i] = distance(start, node)
            parent[1 << i, i] = None
        for mask in range(1, 1 << size):
            for last in range(size):
                key = mask, last
                if key not in costs:
                    continue
                for nxt in range(size):
                    if mask & (1 << nxt):
                        continue
                    next_key = mask | (1 << nxt), nxt
                    value = costs[key] + distance(nodes[last], nodes[nxt])
                    if value < costs.get(next_key, math.inf):
                        costs[next_key] = value
                        parent[next_key] = last
        mask = (1 << size) - 1
        last = min(range(size), key=lambda i: (costs[mask, i] + end_cost(nodes[i]), i))
        order = []
        while last is not None:
            order.append(last)
            prev = parent[mask, last]
            mask ^= 1 << last
            last = prev
        return [stops[i] for i in reversed(order)], 'exact_dp'

    # 상품 확장 시 지수 시간 계산 방지.
    pending, order, current = set(range(size)), [], start
    while pending:
        nxt = min(pending, key=lambda i: (distance(current, nodes[i]), i))
        order.append(nxt)
        pending.remove(nxt)
        current = nodes[nxt]
    for _ in range(4):
        improved = False
        for i in range(size-1):
            for j in range(i+1, size):
                left = start if i == 0 else nodes[order[i-1]]
                right = end if j == size-1 else nodes[order[j+1]]
                before = distance(left, nodes[order[i]])
                after = distance(left, nodes[order[j]])
                if right:
                    before += distance(nodes[order[j]], right)
                    after += distance(nodes[order[i]], right)
                if after + 1e-9 < before:
                    order[i:j+1] = reversed(order[i:j+1])
                    improved = True
        if not improved:
            break
    return [stops[i] for i in order], 'nearest_neighbor_2opt'


def attach_position(graph, points, position, name='sim_position'):
    """통로 위의 시뮬레이션 위치를 그래프에 연결, 진열대를 가로지르는 대각선 경로 생성 금지."""
    if (not isinstance(position,(list,tuple)) or len(position)!=2
            or not all(type(v) in (int,float) and math.isfinite(v) for v in position)):
        return None
    point=tuple(position)
    for node,existing in points.items():
        if math.dist(point,existing)<1e-6:return node
    neighbors={}
    for a,edges in list(graph.items()):
        for b in edges:
            p,q=points[a],points[b]
            aligned=(abs(p[0]-q[0])<1e-6 and abs(point[0]-p[0])<1e-6) or (abs(p[1]-q[1])<1e-6 and abs(point[1]-p[1])<1e-6)
            if aligned and abs(math.dist(p,point)+math.dist(point,q)-math.dist(p,q))<1e-5:
                neighbors[a]=math.dist(p,point);neighbors[b]=math.dist(q,point)
    if not neighbors:return None
    points[name]=point;graph[name]=neighbors
    for node,distance in neighbors.items():graph[node][name]=distance
    return name


def path_between(shelves,position,target):
    graph,points,_,_=build_graph(shelves)
    start=attach_position(graph,points,position)
    if not start or target not in graph:return []
    distances,parents=dijkstra(graph,start)
    if target not in distances:return []
    return [list(points[node]) for node in reconstruct_path(parents,start,target)]


def plan_route(items, shelves, current_node='entrance', revision=0, position=None, include_exit=True):
    graph, points, access, all_points = build_graph(shelves)
    if position is not None:
        current_node=attach_position(graph,points,position) or 'invalid_sim_position'
        all_points.update(points)
    pending = [item for item in items if not item['purchased']]
    current_label = '입구' if current_node == 'entrance' else '출구' if current_node == 'exit' else '통로 수령 위치'
    codes = sorted(code for code, node in access.items() if node == current_node)
    if codes:
        current_label = ' / '.join(codes) + ' 진열대 옆'
    result = {
        'revision': revision, 'current_node': current_node,
        'current_position': {'label': current_label, 'point': list(all_points[current_node])} if current_node in all_points else None,
        'progress': {'total':len(items), 'purchased':len(items)-len(pending), 'remaining':len(pending)},
        'status':'empty', 'message':'쇼핑 목록이 비어 있습니다, 상품을 추가하면 경로가 자동으로 생성됩니다.',
        'stops':[], 'next_stop':None, 'points':[], 'node_path':[], 'distance':0,
        'warnings':[], 'optimization':'none', 'exit_reachable':False,
    }
    if not items:
        return result
    if current_node not in graph:
        result.update(status='blocked', message='현재 가상 위치가 이동 가능한 통로 밖입니다, 지도를 확인하거나 입구로 초기화하세요.')
        return result
    distances, previous = dijkstra(graph, current_node)
    cache = {current_node: (distances, previous)}
    groups = {}
    for item in pending:
        location = item.get('location')
        if not location:
            result['warnings'].append({'id':item['id'], 'name':item['name'], 'reason':'위치 미등록'})
            continue
        code = location['shelf_code']
        node = access.get(code)
        if not node or node not in distances:
            result['warnings'].append({'id':item['id'], 'name':item['name'], 'reason':f'진열대 {code} 도달할 수 없음'})
            continue
        group = groups.setdefault(code, {'kind':'shelf', 'node_id':node, 'shelf_code':code,
                                         'area':location['area'], 'items':[], 'point':list(points[node])})
        group['items'].append({'id':item['id'], 'name':item['name']})
    stops = [groups[code] for code in sorted(groups)]
    end = 'exit' if include_exit and 'exit' in distances else None
    result['exit_reachable'] = 'exit' in distances
    if include_exit and not end:
        result['warnings'].append({'id':None, 'name':'출구', 'reason':'출구에 도달할 수 없습니다'})
    if not stops and pending:
        result.update(status='unavailable', message='구매할 상품으로 가는 경로가 없습니다, 상품 위치와 통로를 확인하세요.')
        return result
    for node in {stop['node_id'] for stop in stops}:
        if node not in cache:
            cache[node] = dijkstra(graph, node)
    ordered, method = visit_order(stops, current_node, end, cache)
    result['optimization'] = method
    visits = list(ordered)
    if end and (ordered or current_node != end):
        visits.append({'kind':'exit', 'node_id':'exit', 'shelf_code':None,
                       'area':'출구 / 계산대 구역', 'items':[], 'point':list(points['exit'])})
    node_path, current, total = [current_node], current_node, 0.0
    for stop in visits:
        shortest, parents = cache[current]
        stop['leg_distance'] = shortest[stop['node_id']]
        total += stop['leg_distance']
        node_path.extend(reconstruct_path(parents, current, stop['node_id'])[1:])
        current = stop['node_id']
    result.update(stops=visits, next_stop=visits[0] if visits else None,
                  node_path=node_path if visits else [],
                  points=[list(points[node]) for node in node_path] if visits else [], distance=round(total, 2))
    if pending:
        result.update(status='partial' if result['warnings'] else 'ready',
                      message='이동 가능한 진열대 경로 생성 완료; 일부 상품은 직접 확인해야 합니다.' if result['warnings'] else ('남은 진열대 경로 생성 완료, 마지막으로 출구로 이동합니다.' if include_exit else '남은 진열대 경로 생성 완료, 상품을 담았다고 확인하면 계속합니다.'))
    else:
        result.update(status='complete' if end or not include_exit else 'blocked',
                      message=('모든 상품 확인 완료, 쇼핑 종료.' if not include_exit else ('모든 상품 확인 완료, 가상 출구로 이동할 수 있습니다.' if current_node != 'exit' else '가상 출구에 도착했습니다, 쇼핑 완료.')) if end or not include_exit else '모든 상품 확인 완료, 출구에는 도달할 수 없습니다.')
    return result
