# -*- coding: utf-8 -*-
"""
中枢（分上涨/下跌中枢，MA34 极值重叠）回测脚本（验证用，非系统代码）
规范：
  上涨中枢 = 进入段(上涨线段) + 下-上-下 三条构筑中枢区间 + 后续震荡
  下跌中枢 = 进入段(下跌线段) + 上-下-上 三条构筑中枢区间 + 后续震荡
    - 每条线段取「区间内 MA34 的 min / max」作为该段的极值区间 [lo, hi]。
    - 进入段只定方向与起点，不参与构筑 ZD/ZG。
    - 三条构筑段定中枢区间：ZD = max(三条 lo)，ZG = min(三条 hi)；ZD < ZG 才成中枢。
    - 震荡：后续每段 MA34 区间与 [ZD, ZG] 有交集（lo<=ZG 且 hi>=ZD）即震荡；
      遇到第一段不再重叠则中枢结束，该段作为下一个潜在中枢的进入段。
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


# ---- 第三步：中枢 ----
def seg_ma34_range(a, b):
    """线段 a→b 区间内 MA34 的 [min, max]（极值）。a,b 为 (idx, type)。"""
    lo, hi = min(a[0], b[0]), max(a[0], b[0])
    vals = [ma34[i] for i in range(lo, hi + 1) if ma34[i] is not None]
    if not vals:
        return None
    return (min(vals), max(vals))


def build_zhongshu(final):
    """final = 线段端点（顶底交替）。返回中枢列表（分上涨/下跌）。"""
    # 每段线段：相邻端点对，带上 MA34 极值区间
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
    while i + 3 < len(segs):   # 进入段 + 3条构筑段 = 至少 4 条线段
        entry = segs[i]
        s1, s2, s3 = segs[i + 1], segs[i + 2], segs[i + 3]
        if entry is None or s1 is None or s2 is None or s3 is None:
            i += 1
            continue
        ZD = max(s1['lo'], s2['lo'], s3['lo'])
        ZG = min(s1['hi'], s2['hi'], s3['hi'])
        if ZD < ZG:
            direction = 'up' if entry['up'] else 'down'   # 进入段方向 → 中枢方向
            members = [i + 1, i + 2, i + 3]               # 构筑段（不含进入段）
            j = i + 4
            while j < len(segs):
                s = segs[j]
                if s is None:
                    break
                if s['lo'] <= ZG and s['hi'] >= ZD:   # 落入中枢 → 震荡
                    members.append(j)
                    j += 1
                else:
                    break
            zs.append({'ZD': ZD, 'ZG': ZG, 'dir': direction, 'entry': i,
                       'segs': members,
                       'start': entry['b'][0],                # 进入段终点 = 中枢起点
                       'end': segs[members[-1]]['b'][0]})
            i = j
        else:
            i += 1
    return zs, segs


zhongshu, segs = build_zhongshu(final)


# ---- 输出 ----
print(f'股票: {NAME} ({CODE})')
print(f'数据区间: {bars[0]["date"]} ~ {bars[-1]["date"]}  共 {n} 根K线')
print(f'线段 {len(final)-1} 段')
print()
print('每条线段的 MA34 极值区间 [min, max]（中枢构筑材料）：')
print('-' * 76)
for i, s in enumerate(segs):
    if s is None:
        continue
    print(f'  #{i:2d} [{"↑" if s["up"] else "↓"}] '
          f'{bars[s["a"][0]]["date"]} → {bars[s["b"][0]]["date"]}  '
          f'MA34 [{s["lo"]:7.2f}, {s["hi"]:7.2f}]  宽 {s["hi"]-s["lo"]:6.2f}')
print('-' * 76)
print()
print(f'中枢（分上涨/下跌，进入段 + 3条构筑段 + 震荡）：共 {len(zhongshu)} 个')
print('-' * 102)
print(f'{"#":>2} {"方向":>4} {"起":10} {"止":10} {"进入段#":>7} {"构筑/震荡段#":>14} {"ZD(下沿)":>10} {"ZG(上沿)":>10} {"宽度":>8}')
for k, z in enumerate(zhongshu, 1):
    seg_ids = ','.join(str(s) for s in z['segs'])
    dir_s = '上涨' if z['dir'] == 'up' else '下跌'
    print(f'{k:>2} {dir_s:>4} {bars[z["start"]]["date"]} {bars[z["end"]]["date"]} '
          f'{z["entry"]:>7} {seg_ids:>14} {z["ZD"]:>10.2f} {z["ZG"]:>10.2f} {z["ZG"]-z["ZD"]:>8.2f}')
print('-' * 102)
