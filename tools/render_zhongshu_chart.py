# -*- coding: utf-8 -*-
"""生成 中枢（MA34 极值重叠）回测的 SVG 图表（验证用）"""
import json
import math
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
OUT = f'data/{_key}_zhongshu_chart.html'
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


# ---- 笔端点 ----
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


# ---- 中枢 ----
def seg_ma34_range(a, b):
    lo, hi = min(a[0], b[0]), max(a[0], b[0])
    vals = [ma34[i] for i in range(lo, hi + 1) if ma34[i] is not None]
    if not vals:
        return None
    return (min(vals), max(vals))


def build_zhongshu(final):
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


# ---- 坐标系 ----
W, H = 1280, 660
ml, mr, mt, mb = 54, 18, 46, 42
pw, ph = W - ml - mr, H - mt - mb
_pmin = min(b['low'] for b in bars)
_pmax = max(b['high'] for b in bars)
_raw_step = (_pmax - _pmin) / 7.0
_mag = 10 ** math.floor(math.log10(_raw_step))
for _m in (1.0, 2.0, 2.5, 5.0, 10.0):
    if _raw_step <= _m * _mag:
        _step = _m * _mag
        break
else:
    _step = _mag
ymin = math.floor(_pmin / _step) * _step
ymax = math.ceil(_pmax / _step) * _step


def x(i):
    return ml + pw * i / (n - 1)


def y(p):
    return mt + ph * (ymax - p) / (ymax - ymin)


def px(i):
    return round(x(i), 1)


def py(p):
    return round(y(p), 1)


parts = []

y_ticks = [ymin + k * _step for k in range(int(round((ymax - ymin) / _step)) + 1)]
for tv in y_ticks:
    parts.append(f'<line class="grid" x1="{ml}" y1="{py(tv)}" x2="{W-mr}" y2="{py(tv)}"/>')
    parts.append(f'<text class="tick-y" x="{ml-8}" y="{py(tv)+4}" text-anchor="end">{tv}</text>')

_xstep = max(1, (n // 8))
for i in range(0, n, _xstep):
    d = bars[i]['date'][5:]
    parts.append(f'<text class="tick-x" x="{px(i)}" y="{H-mb+20}" text-anchor="middle">{d}</text>')

# 中枢带（画在最底层，半透明；上涨中枢暖色、下跌中枢冷色）
for k, z in enumerate(zhongshu, 1):
    x0, x1 = px(z['start']), px(z['end'])
    y0, y1 = py(z['ZG']), py(z['ZD'])   # ZG 在上（小 y），ZD 在下（大 y）
    band = 'zs-up' if z['dir'] == 'up' else 'zs-down'
    dir_s = '上涨中枢' if z['dir'] == 'up' else '下跌中枢'
    parts.append(f'<rect class="{band}" x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}"/>')
    parts.append(f'<line class="zs-edge" x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}"/>')
    parts.append(f'<line class="zs-edge" x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}"/>')
    parts.append(f'<text class="zs-label" x="{x0+4}" y="{y0+15}">{k}.{dir_s} [{z["ZD"]:.2f},{z["ZG"]:.2f}]</text>')

# K线
body_w = 4.0
for i in range(n):
    b = bars[i]
    up = b['close'] >= b['open']
    cls = 'candle-up' if up else 'candle-down'
    cx = px(i)
    parts.append(f'<line class="{cls}" x1="{cx}" y1="{py(b["high"])}" x2="{cx}" y2="{py(b["low"])}" stroke-width="1"/>')
    yb = py(max(b['open'], b['close']))
    yt = py(min(b['open'], b['close']))
    hh = max(yb - yt, 1.0)
    parts.append(f'<rect class="{cls}" x="{cx-body_w/2:.1f}" y="{yt:.1f}" width="{body_w:.1f}" height="{hh:.1f}"/>')

# MA5 / MA34
for name, arr, cls in (('ma5', ma5, 'ma5'), ('ma34', ma34, 'ma34')):
    pts = []
    for i in range(n):
        if arr[i] is not None:
            pts.append(f"{px(i)},{py(arr[i])}")
    parts.append(f'<polyline class="{cls}" points="{" ".join(pts)}"/>')

# 线段
for i in range(len(final) - 1):
    a_idx, a_type = final[i]
    b_idx, b_type = final[i + 1]
    up = (a_type == 'bottom')
    cls = 'duan-up' if up else 'duan-down'
    a_price = bars[a_idx]['low'] if a_type == 'bottom' else bars[a_idx]['high']
    b_price = bars[b_idx]['low'] if b_type == 'bottom' else bars[b_idx]['high']
    parts.append(f'<line class="{cls}" x1="{px(a_idx)}" y1="{py(a_price)}" '
                 f'x2="{px(b_idx)}" y2="{py(b_price)}" '
                 f'marker-end="url(#arr-{"up" if up else "down"})"/>')

# 线段端点
for idx, typ in final:
    b = bars[idx]
    p = b['low'] if typ == 'bottom' else b['high']
    tt = f"{b['date']} {'顶' if typ == 'top' else '底'}  ¥{p:.2f}  ma34={ma34[idx]:.2f}" if ma34[idx] is not None else f"{b['date']} {'顶' if typ == 'top' else '底'}  ¥{p:.2f}"
    parts.append(f'<circle class="endpoint" cx="{px(idx)}" cy="{py(p)}" r="5.5">'
                 f'<title>{tt}</title></circle>')

svg = "\n  ".join(parts)

html = f'''<style>
  :root {{
    --surface: #fcfcfb; --ink: #0b0b0b; --ink2: #52514e; --muted: #898781;
    --grid: #e1e0d9; --axis: #c3c2b7;
    --up: #e34948; --down: #0a8f4a; --ma5: #eb6834; --ma34: #2f6fd6;
    --duan-up: #c2254f; --duan-down: #06683a;
    --zs-up-fill: rgba(227, 73, 72, 0.13); --zs-down-fill: rgba(10, 143, 74, 0.13); --zs-edge: #7a52c9;
  }}
  @media (prefers-color-scheme: dark) {{
    :root:not([data-theme="light"]) {{
      --surface: #1a1a19; --ink: #ffffff; --ink2: #c3c2b7; --muted: #898781;
      --grid: #2c2c2a; --axis: #383835;
      --up: #e66767; --down: #2fbf6f; --ma5: #d95926; --ma34: #6a9ff2;
      --duan-up: #e8638a; --duan-down: #34d483;
      --zs-up-fill: rgba(230, 103, 103, 0.16); --zs-down-fill: rgba(47, 191, 111, 0.16); --zs-edge: #9f7ce8;
    }}
  }}
  :root[data-theme="dark"] {{
    --surface: #1a1a19; --ink: #ffffff; --ink2: #c3c2b7; --muted: #898781;
    --grid: #2c2c2a; --axis: #383835;
    --up: #e66767; --down: #2fbf6f; --ma5: #d95926; --ma34: #6a9ff2;
    --duan-up: #e8638a; --duan-down: #34d483;
    --zs-fill: rgba(150, 110, 240, 0.18); --zs-edge: #9f7ce8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: var(--surface); color: var(--ink);
    font-family: system-ui, -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif;
    padding: 20px 22px 28px;
  }}
  h1 {{ font-size: 18px; font-weight: 650; margin: 0 0 4px; }}
  .sub {{ color: var(--ink2); font-size: 13px; margin: 0 0 14px; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 16px; font-size: 12.5px; color: var(--ink2); margin-bottom: 8px; }}
  .legend .item {{ display: inline-flex; align-items: center; gap: 6px; }}
  .sw {{ width: 16px; height: 3.5px; border-radius: 2px; display: inline-block; }}
  .sw.rect {{ width: 10px; height: 12px; border-radius: 1px; }}
  .sw.band {{ width: 16px; height: 12px; border-radius: 2px; }}
  .sw.up {{ background: var(--up); }} .sw.down {{ background: var(--down); }}
  .sw.ma5 {{ background: var(--ma5); }} .sw.ma34 {{ background: var(--ma34); }}
  .sw.duan-up {{ background: var(--duan-up); }} .sw.duan-down {{ background: var(--duan-down); }}
  .sw.zs.zs-up {{ background: var(--zs-up-fill); border: 1px solid var(--zs-edge); }}
  .sw.zs.zs-down {{ background: var(--zs-down-fill); border: 1px solid var(--zs-edge); }}
  .sw.dot {{ width: 9px; height: 9px; border-radius: 50%; background: var(--ink); }}
  svg {{ width: 100%; height: auto; display: block; }}
  .grid {{ stroke: var(--grid); stroke-width: 1; }}
  .tick-y, .tick-x {{ fill: var(--muted); font-size: 11px; }}
  .candle-up {{ fill: var(--up); stroke: var(--up); }}
  .candle-down {{ fill: var(--down); stroke: var(--down); }}
  .ma5 {{ fill: none; stroke: var(--ma5); stroke-width: 1.4; }}
  .ma34 {{ fill: none; stroke: var(--ma34); stroke-width: 2.2; }}
  .duan-up {{ stroke: var(--duan-up); stroke-width: 3.6; fill: none; stroke-linecap: round; }}
  .duan-down {{ stroke: var(--duan-down); stroke-width: 3.6; fill: none; stroke-linecap: round; }}
  .endpoint {{ fill: var(--ink); stroke: var(--surface); stroke-width: 2; }}
  .zs-up {{ fill: var(--zs-up-fill); }}
  .zs-down {{ fill: var(--zs-down-fill); }}
  .zs-edge {{ stroke: var(--zs-edge); stroke-width: 1.4; stroke-dasharray: 5 3; }}
  .zs-label {{ fill: var(--zs-edge); font-size: 12px; font-weight: 600; }}
  .up-fill {{ fill: var(--up); }} .down-fill {{ fill: var(--down); }}
</style>
  <h1>{NAME} ({CODE}) · 日线 · 中枢回测（分上涨/下跌，MA34 极值重叠）</h1>
  <p class="sub">{bars[0]['date']} ~ {bars[-1]['date']} · 前复权 · 中枢=进入段 + 3条构筑段(下-上-下/上-下-上) MA34 极值区间重叠 + 震荡 · 共 {len(zhongshu)} 个中枢</p>
  <div class="legend">
    <span class="item"><span class="sw rect up"></span>阳线（涨）</span>
    <span class="item"><span class="sw rect down"></span>阴线（跌）</span>
    <span class="item"><span class="sw ma5"></span>MA5</span>
    <span class="item"><span class="sw ma34"></span>MA34</span>
    <span class="item"><span class="sw duan-up"></span>向上段</span>
    <span class="item"><span class="sw duan-down"></span>向下段</span>
    <span class="item"><span class="sw zs zs-up"></span>上涨中枢</span>
    <span class="item"><span class="sw zs zs-down"></span>下跌中枢</span>
    <span class="item"><span class="sw dot"></span>线段端点</span>
  </div>
  <svg viewBox="0 0 {W} {H}" role="img" aria-label="{NAME} 中枢回测图">
    <defs>
      <marker id="arr-up" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M0,0 L10,5 L0,10 z" class="up-fill"/>
      </marker>
      <marker id="arr-down" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M0,0 L10,5 L0,10 z" class="down-fill"/>
      </marker>
    </defs>
    {svg}
  </svg>'''

with open(OUT, 'w', encoding='utf-8') as f:
    f.write(html)
print(f'written {OUT}  ({len(zhongshu)} zhongshu, {len(final)-1} segments, {n} bars)')
