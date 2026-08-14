# -*- coding: utf-8 -*-
"""
走势类型（类走势 / 标准走势）回测脚本（验证用，非系统代码）

口径（上涨，下跌全部镜像）：
  类走势 = a(上) + b(下) + c(上)
     条件① b 的最低点 > a 的最低点（回调不破 a 起点）
     条件② c 的最高点 > a 的最高点（创 a 新高）
     条件③ 类中枢非空：a,b,c 三段 MA34 极值区间交集 ZD < ZG
     类中枢 = a,b,c 三段 MA34 交集
  标准走势 = a(上) + b(下) + c(上) + d(下) + e(上)   （在类走势成立之后）
     条件④ d 回到类中枢：d 的 MA34 区间与 [ZD,ZG] 有交集（lo<=ZG 且 hi>=ZD）
     条件⑤ e 创所有线段新高：e 的最高点 > c 的最高点
     标准中枢 = b,c,d 三段 MA34 交集（升级后类中枢作废）

  - 线段方向由起点类型定：起点是底 → 上涨段(up)，起点是顶 → 下跌段(down)。
  - 走势结构条件（①②⑤）用价格端点（low/high）；中枢区间（③④及 ZD/ZG）用 MA34 值。
"""
import json
import statistics
import sys

sys.stdout.reconfigure(encoding='utf-8')

STOCKS = {
    'luxshare':    {'file': 'data/luxshare.json',    'name': '立讯精密', 'code': '002475'},
    'tonghuashun': {'file': 'data/tonghuashun.json', 'name': '同花顺',   'code': '300033'},
}
_key = sys.argv[1] if len(sys.argv) > 1 else 'tonghuashun'
DATA = STOCKS[_key]['file']
NAME = STOCKS[_key]['name']
CODE = STOCKS[_key]['code']
THR = 0.618

with open(DATA, encoding='utf-8') as f:
    raw = json.load(f)

klines = raw['data']['klines']
bars = []
for k in klines:
    p = k.split(',')
    bars.append({'date': p[0], 'open': float(p[1]), 'close': float(p[2]),
                 'high': float(p[3]), 'low': float(p[4])})
n = len(bars)

ma5 = [None] * n
ma34 = [None] * n
for i in range(n):
    if i >= 4:
        ma5[i] = statistics.mean(bars[j]['close'] for j in range(i - 4, i + 1))
    if i >= 33:
        ma34[i] = statistics.mean(bars[j]['close'] for j in range(i - 33, i + 1))


def find_bottom(w0, w1):
    return min(range(w0, w1 + 1), key=lambda i: bars[i]['low'])


def find_top(w0, w1):
    return max(range(w0, w1 + 1), key=lambda i: bars[i]['high'])


# ---- 第一步：笔端点 ----
raw_ext, direction, last_idx = [], None, None
for t in range(1, n):
    if ma5[t] is None or ma5[t - 1] is None or ma5[t] == ma5[t - 1]:
        continue
    if direction is None:
        direction = 'up' if ma5[t] > ma5[t - 1] else 'down'
        continue
    if direction == 'down' and ma5[t] > ma5[t - 1]:
        b = find_bottom(last_idx + 1 if last_idx is not None else 0, t)
        if b is not None:
            raw_ext.append((b, 'bottom')); last_idx = b; direction = 'up'
    elif direction == 'up' and ma5[t] < ma5[t - 1]:
        t_idx = find_top(last_idx + 1 if last_idx is not None else 0, t)
        if t_idx is not None:
            raw_ext.append((t_idx, 'top')); last_idx = t_idx; direction = 'down'


def price(e):
    return bars[e[0]]['low'] if e[1] == 'bottom' else bars[e[0]]['high']


def more_extreme(e, a):
    return price(e) > price(a) if e[1] == 'top' else price(e) < price(a)


def merge_bi(extremes, min_len=3):
    res = []
    for e in extremes:
        res.append(e)
        while len(res) >= 2:
            a, b = res[-2], res[-1]
            if a[1] == b[1]:
                if more_extreme(b, a):
                    res[-2] = b
                res.pop(); continue
            if b[0] - a[0] + 1 >= min_len:
                break
            if len(res) >= 3 and res[-3][1] == b[1]:
                if more_extreme(b, res[-3]):
                    res[-3] = b; res.pop(); res.pop(); continue
                res.pop(); continue
            res.pop()
    return res


ext = merge_bi(raw_ext)


# ---- 第二步：顺势切分 ----
def build_segments(ext):
    seg = []
    n = len(ext)
    i = 0
    while i < n - 1:
        start = ext[i]
        if not seg:
            seg.append(start)
        end = None
        if start[1] == 'bottom':
            prev = None
            j = i + 1
            while j < n:
                e = ext[j]
                if e[1] == 'top':
                    p = bars[e[0]]['high']
                    if prev is None or p > prev:
                        prev = p; end = j; j += 1
                    else:
                        break
                else:
                    j += 1
        else:
            prev = None
            j = i + 1
            while j < n:
                e = ext[j]
                if e[1] == 'bottom':
                    p = bars[e[0]]['low']
                    if prev is None or p < prev:
                        prev = p; end = j; j += 1
                    else:
                        break
                else:
                    j += 1
        if end is None:
            break
        seg.append(ext[end])
        i = end
    return seg


def seg_amp(a, b):
    pa, pb = price(a), price(b)
    return (pb - pa) / pa if a[1] == 'bottom' else (pa - pb) / pa


def ma34_turn_range(i, j, up):
    for t in range(max(i, 1), j + 1):
        if ma34[t] is None or ma34[t - 1] is None or ma34[t - 2] is None:
            continue
        if up:
            if ma34[t] > ma34[t - 1] and ma34[t - 1] <= ma34[t - 2]:
                return True
        else:
            if ma34[t] < ma34[t - 1] and ma34[t - 1] >= ma34[t - 2]:
                return True
    return False


def cross_ma5_ma34(i, j, up):
    for t in range(max(i, 1), j + 1):
        if ma5[t] is None or ma5[t - 1] is None or ma34[t] is None or ma34[t - 1] is None:
            continue
        if up:
            if ma5[t - 1] <= ma34[t - 1] and ma5[t] > ma34[t]:
                return True
        else:
            if ma5[t - 1] >= ma34[t - 1] and ma5[t] < ma34[t]:
                return True
    return False


def endpoint_side_ok(a, b, up):
    if ma34[a[0]] is None or ma34[b[0]] is None:
        return False
    if up:
        return bars[a[0]]['low'] < ma34[a[0]] and bars[b[0]]['high'] > ma34[b[0]]
    else:
        return bars[a[0]]['high'] > ma34[a[0]] and bars[b[0]]['low'] < ma34[b[0]]


def seg_ok(a, b, prev_amp):
    up = (a[1] == 'bottom')
    amp = seg_amp(a, b)
    c1 = cross_ma5_ma34(a[0], b[0], up)
    c2 = endpoint_side_ok(a, b, up)
    c3 = ma34_turn_range(a[0], b[0], up)
    bi_cnt = ext.index(b) - ext.index(a)
    cnt_ok = (bi_cnt >= 3)
    amp_ok = (prev_amp is not None) and (amp / prev_amp >= THR)
    return (c1 and c2 and c3 and (cnt_ok or amp_ok)), amp


def filter_segments(seg):
    res = []
    for e in seg:
        res.append(e)
        while len(res) >= 2:
            a, b = res[-2], res[-1]
            if a[1] == b[1]:
                if more_extreme(b, a):
                    res[-2] = b
                res.pop(); continue
            up = (a[1] == 'bottom')
            prev_amp = seg_amp(res[-3], a) if len(res) >= 3 else None
            ok, amp = seg_ok(a, b, prev_amp)
            if ok:
                break
            if len(res) >= 3 and res[-3][1] == b[1]:
                if more_extreme(b, res[-3]):
                    res[-3] = b; res.pop(); res.pop(); continue
                res.pop(); continue
            res.pop()
    return res


final = filter_segments(build_segments(ext))


# ---- 第三步：走势类型（类走势 / 标准走势） ----
def seg_ma34_range(a, b):
    """线段 a→b 区间内 MA34 的 [min, max]（极值）。a,b 为 (idx, type)。"""
    lo, hi = min(a[0], b[0]), max(a[0], b[0])
    vals = [ma34[i] for i in range(lo, hi + 1) if ma34[i] is not None]
    if not vals:
        return None
    return (min(vals), max(vals))


def seg_low(s):
    """线段的端点最低价：up 段=起点底 low，down 段=终点底 low。"""
    return bars[s['a'][0]]['low'] if s['up'] else bars[s['b'][0]]['low']


def seg_high(s):
    """线段的端点最高价：up 段=终点顶 high，down 段=起点顶 high。"""
    return bars[s['b'][0]]['high'] if s['up'] else bars[s['a'][0]]['high']


def try_lei(a, b, c):
    """三条连续线段 a,b,c 是否构成类走势。是→返回(ZD,ZG)，否→返回 None。"""
    if a['up']:  # 上涨类走势：a上 b下 c上
        if not (seg_low(b) > seg_low(a)):    # ① b底 > a底
            return None
        if not (seg_high(c) > seg_high(a)):  # ② c顶 > a顶
            return None
    else:        # 下跌类走势：a下 b上 c下
        if not (seg_high(b) < seg_high(a)):  # ① b顶 < a顶
            return None
        if not (seg_low(c) < seg_low(a)):    # ② c底 < a底
            return None
    ZD = max(a['lo'], b['lo'], c['lo'])      # ③ 类中枢非空
    ZG = min(a['hi'], b['hi'], c['hi'])
    if ZD >= ZG:
        return None
    return (ZD, ZG)


def try_biaozhun(a, b, c, d, e, ZD, ZG):
    """类走势成立后，d,e 是否升级为标准走势。是→返回标准中枢(ZD2,ZG2)，否→None。"""
    if not (d['lo'] <= ZG and d['hi'] >= ZD):  # ④ d 回到类中枢（有交集）
        return None
    if a['up']:  # 上涨：e 创所有新高（> c 顶）
        if not (seg_high(e) > seg_high(c)):
            return None
    else:        # 下跌：e 创所有新低（< c 底）
        if not (seg_low(e) < seg_low(c)):
            return None
    ZD2 = max(b['lo'], c['lo'], d['lo'])      # 标准中枢 = b,c,d 交集
    ZG2 = min(b['hi'], c['hi'], d['hi'])
    if ZD2 >= ZG2:
        return None
    return (ZD2, ZG2)


def build_zoushi(final):
    """识别类走势/标准走势，返回 (走势列表, 线段列表)。"""
    segs = []
    for i in range(len(final) - 1):
        a, b = final[i], final[i + 1]
        r = seg_ma34_range(a, b)
        if r is None:
            segs.append(None)
        else:
            segs.append({'a': a, 'b': b, 'lo': r[0], 'hi': r[1], 'up': a[1] == 'bottom'})

    zs = []
    i = 0
    while i + 2 < len(segs):
        a, b, c = segs[i], segs[i + 1], segs[i + 2]
        if a is None or b is None or c is None:
            i += 1
            continue
        lei = try_lei(a, b, c)
        if lei is None:
            i += 1
            continue
        ZD, ZG = lei
        # 尝试升级为标准走势
        if i + 4 < len(segs):
            d, e = segs[i + 3], segs[i + 4]
            if d is not None and e is not None:
                std = try_biaozhun(a, b, c, d, e, ZD, ZG)
                if std is not None:
                    ZD2, ZG2 = std
                    zs.append({
                        'type': 'standard', 'dir': 'up' if a['up'] else 'down',
                        'segs': [i, i + 1, i + 2, i + 3, i + 4],
                        'ZD': ZD2, 'ZG': ZG2,           # 标准中枢（生效）
                        'lei_ZD': ZD, 'lei_ZG': ZG,      # 类中枢（作废，仅对比）
                        'pivot_a': segs[i + 1]['a'][0],  # 标准中枢起点 = b 段起点
                        'pivot_b': segs[i + 3]['b'][0],  # 标准中枢终点 = d 段终点
                    })
                    i += 5
                    continue
        # 类走势（未升级）
        zs.append({
            'type': 'lei', 'dir': 'up' if a['up'] else 'down',
            'segs': [i, i + 1, i + 2],
            'ZD': ZD, 'ZG': ZG,
            'pivot_a': segs[i]['a'][0],    # 类中枢起点 = a 段起点
            'pivot_b': segs[i + 2]['b'][0],  # 类中枢终点 = c 段终点
        })
        i += 3
    return zs, segs


zoushi, segs = build_zoushi(final)


# ---- 输出 ----
print(f'股票: {NAME} ({CODE})')
print(f'数据区间: {bars[0]["date"]} ~ {bars[-1]["date"]}  共 {n} 根K线')
print(f'线段 {len(final)-1} 段')
print()
print('每条线段的 MA34 极值区间 [min, max]（构筑材料）+ 端点价格：')
print('-' * 100)
for i, s in enumerate(segs):
    if s is None:
        continue
    print(f'  #{i:2d} [{"↑" if s["up"] else "↓"}] '
          f'{bars[s["a"][0]]["date"]} → {bars[s["b"][0]]["date"]}  '
          f'MA34 [{s["lo"]:7.2f}, {s["hi"]:7.2f}]   '
          f'端点低 {seg_low(s):7.2f} / 高 {seg_high(s):7.2f}')
print('-' * 100)
print()
print(f'走势类型（类走势 3 段 / 标准走势 5 段）：共 {len(zoushi)} 个')
print('-' * 118)
print(f'{"#":>2} {"类型":>4} {"方向":>4} {"段号":>12} '
      f'{"走势起":10} {"走势止":10} {"中枢起":10} {"中枢止":10} '
      f'{"ZD(下沿)":>10} {"ZG(上沿)":>10} {"宽度":>8}')
for k, z in enumerate(zoushi, 1):
    seg_ids = ','.join(str(s) for s in z['segs'])
    type_s = '标准' if z['type'] == 'standard' else '类'
    dir_s = '上涨' if z['dir'] == 'up' else '下跌'
    seg_a, seg_b = z['segs'][0], z['segs'][-1]
    z_start = bars[segs[seg_a]['a'][0]]['date']
    z_end = bars[segs[seg_b]['b'][0]]['date']
    p_start = bars[z['pivot_a']]['date']
    p_end = bars[z['pivot_b']]['date']
    print(f'{k:>2} {type_s:>4} {dir_s:>4} {seg_ids:>12} '
          f'{z_start:10} {z_end:10} {p_start:10} {p_end:10} '
          f'{z["ZD"]:>10.2f} {z["ZG"]:>10.2f} {z["ZG"]-z["ZD"]:>8.2f}')
print('-' * 118)
