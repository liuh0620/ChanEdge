# -*- coding: utf-8 -*-
"""
MA34线段 回测脚本（验证用，非系统代码）
规范：
  线段端点选在笔端点；切分=顺势（向上段顶不断抬高直到顶不再创新高，向下段镜像）。
  成立条件（全部满足才成段，否则并入相邻段）：
    ① 两端点间存在 MA5/MA34 交叉（金叉/死叉，相等不算）
    ② 两端点分居 MA34 两侧（底在MA34下方、顶在MA34上方；用 high/low 判定）
    ③ MA34 反向（区间内拐头，可滞后）
    ④ 量级（二选一）：
        正常：段内 >= 3 笔（顺势）
        特殊：不够 3 笔，但幅度 >= 前段幅度 * 0.618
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


# ---- 第一步：笔端点（同 backtest_bi.py）----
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


ext = merge_bi(raw_ext)   # 笔端点，顶底交替


# ---- 第二步：顺势切分（候选线段端点）----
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


# ---- 第三步：成段判定（①②③④）+ 合并 ----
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
    """② 两端点分居 MA34 两侧（用 high/low 判定）。"""
    if ma34[a[0]] is None or ma34[b[0]] is None:
        return False
    if up:   # a=底(在MA34下)  b=顶(在MA34上)
        return bars[a[0]]['low'] < ma34[a[0]] and bars[b[0]]['high'] > ma34[b[0]]
    else:    # a=顶(在MA34上)  b=底(在MA34下)
        return bars[a[0]]['high'] > ma34[a[0]] and bars[b[0]]['low'] < ma34[b[0]]


def seg_ok(a, b, prev_amp):
    """线段 [a,b] 是否成段，返回 (ok, amp, ①交叉, ②两侧, ③MA34反, ④笔数, ④幅度)。"""
    up = (a[1] == 'bottom')
    amp = seg_amp(a, b)
    c1 = cross_ma5_ma34(a[0], b[0], up)
    c2 = endpoint_side_ok(a, b, up)
    c3 = ma34_turn_range(a[0], b[0], up)
    bi_cnt = ext.index(b) - ext.index(a)
    cnt_ok = (bi_cnt >= 3)                       # ④a 正常
    amp_ok = (prev_amp is not None) and (amp / prev_amp >= THR)   # ④b 特殊
    return (c1 and c2 and c3 and (cnt_ok or amp_ok)), amp, c1, c2, c3, bi_cnt, amp_ok


def filter_segments(seg, verbose=False):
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
            ok, amp, c1, c2, c3, bi_cnt, amp_ok = seg_ok(a, b, prev_amp)
            if verbose:
                ratio = (amp / prev_amp) if prev_amp is not None else None
                prev_s = f'{prev_amp*100:.1f}%' if prev_amp is not None else '—'
                ratio_s = f'{ratio:.3f}' if ratio is not None else '—'
                mark = lambda x: '✓' if x else '✗'
                level = f'{bi_cnt}笔' if bi_cnt >= 3 else (f'幅度{ratio_s}' if amp_ok else '✗')
                kind = '正常' if (bi_cnt >= 3) else ('特殊' if amp_ok else '—')
                print(f'  [{bars[a[0]]["date"]} → {bars[b[0]]["date"]}] '
                      f'{"↑" if up else "↓"} 幅{amp*100:5.1f}% 笔{bi_cnt} '
                      f'①交叉{mark(c1)} ②两侧{mark(c2)} ③MA34反{mark(c3)} '
                      f'④{level} | 前段{prev_s} '
                      f'→ {"成段(" + kind + ")" if ok else "合并"}')
            if ok:
                break
            if len(res) >= 3 and res[-3][1] == b[1]:
                if more_extreme(b, res[-3]):
                    res[-3] = b; res.pop(); res.pop(); continue
                res.pop(); continue
            res.pop()
    return res


seg = build_segments(ext)


# ---- 输出 ----
print(f'股票: {NAME} ({CODE})')
print(f'数据区间: {bars[0]["date"]} ~ {bars[-1]["date"]}  共 {n} 根K线')
print(f'笔端点 {len(ext)} 个 -> 顺势切分候选段 {len(seg)-1} 段')
print(f'成段 = ①交叉 且 ②端点在MA34两侧 且 ③MA34反向 且 ④(>=3笔 或 幅度>=前段*0.618)')
print()
print('候选段逐条判定（过滤过程）：')
final = filter_segments(seg, verbose=True)
print()
print(f'最终线段：{len(final)-1} 段')
print('-' * 116)
print(f'{"向":2} {"起":10} {"止":10} {"笔":>2} {"K线":>3} {"幅度":>8} {"前段幅":>8} {"比值":>7} '
      f'{"①交叉":>5} {"②两侧":>5} {"③MA34反":>6} {"④笔数":>5} {"④幅度":>5} {"类型":>5}')
prev_amp = None
for k in range(len(final) - 1):
    a, b = final[k], final[k + 1]
    up = (a[1] == 'bottom')
    amp = seg_amp(a, b)
    ratio = (amp / prev_amp) if prev_amp is not None else None
    c1 = cross_ma5_ma34(a[0], b[0], up)
    c2 = endpoint_side_ok(a, b, up)
    c3 = ma34_turn_range(a[0], b[0], up)
    bi_cnt = ext.index(b) - ext.index(a)
    cnt_ok = bi_cnt >= 3
    amp_ok = (prev_amp is not None) and (ratio >= THR)
    ratio_s = f'{ratio:.3f}' if ratio is not None else '—'
    prev_s = f'{prev_amp*100:.1f}%' if prev_amp is not None else '—'
    mark = lambda x: '✓' if x else '✗'
    kind = '正常' if cnt_ok else '特殊'
    print(f'{"↑" if up else "↓"} {bars[a[0]]["date"]} {bars[b[0]]["date"]} '
          f'{bi_cnt:>2} {b[0]-a[0]+1:>3} {amp*100:>7.1f}% {prev_s:>8} {ratio_s:>7} '
          f'{mark(c1):>5} {mark(c2):>5} {mark(c3):>6} {mark(cnt_ok):>5} {mark(amp_ok):>5} {kind:>5}')
    prev_amp = amp
print('-' * 116)
print()
print('线段端点明细:')
for idx, typ in final:
    b = bars[idx]
    p = price((idx, typ))
    m = ma34[idx]
    ms = f'  ma34={m:.2f}' if m is not None else '  ma34=—'
    print(f'  {b["date"]}  {typ:6s}  {p:7.2f}{ms}')
