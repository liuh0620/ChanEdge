# -*- coding: utf-8 -*-
"""生成 MA5笔 回测的 SVG 图表（验证用）"""
import json
import math
import statistics
import sys

sys.stdout.reconfigure(encoding='utf-8')

STOCKS = {
    'luxshare':    {'file': 'data/luxshare.json',    'name': '立讯精密', 'code': '002475'},
    'tonghuashun': {'file': 'data/tonghuashun.json', 'name': '同花顺',   'code': '300033'},
}
_key = sys.argv[1] if len(sys.argv) > 1 else 'luxshare'
DATA = STOCKS[_key]['file']
NAME = STOCKS[_key]['name']
CODE = STOCKS[_key]['code']
OUT = f'data/{_key}_bi_chart.html'
MIN_LEN = 3

with open(DATA, encoding='utf-8') as f:
    raw = json.load(f)

klines = raw['data']['klines']
bars = []
for k in klines:
    p = k.split(',')
    bars.append({'date': p[0], 'open': float(p[1]), 'close': float(p[2]),
                 'high': float(p[3]), 'low': float(p[4])})
n = len(bars)
for b in bars:
    b['body_high'] = max(b['open'], b['close'])
    b['body_low'] = min(b['open'], b['close'])

ma5 = [None] * n
for i in range(n):
    if i >= 4:
        ma5[i] = statistics.mean(bars[j]['close'] for j in range(i - 4, i + 1))


def find_bottom(w0, w1):
    return min(range(w0, w1 + 1), key=lambda i: bars[i]['low'])


def find_top(w0, w1):
    return max(range(w0, w1 + 1), key=lambda i: bars[i]['high'])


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


def ext_price(e):
    idx, typ = e
    return bars[idx]['low'] if typ == 'bottom' else bars[idx]['high']


def more_extreme(e, a):
    return ext_price(e) > ext_price(a) if e[1] == 'top' else ext_price(e) < ext_price(a)


def merge(extremes, min_len=MIN_LEN):
    res = []
    for e in extremes:
        res.append(e)
        while len(res) >= 2:
            a, b = res[-2], res[-1]
            if a[1] == b[1]:
                if more_extreme(b, a):
                    res[-2] = b
                res.pop()
                continue
            if b[0] - a[0] + 1 >= min_len:
                break
            if len(res) >= 3 and res[-3][1] == b[1]:
                if more_extreme(b, res[-3]):
                    res[-3] = b
                    res.pop()
                    res.pop()
                    continue
                res.pop()
                continue
            res.pop()
    return res


ext = merge(raw_ext)

# ---- 坐标系 ----
W, H = 1040, 620
ml, mr, mt, mb = 52, 18, 46, 42
pw, ph = W - ml - mr, H - mt - mb
# y轴范围：按数据极值动态取整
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


# ---- SVG 片段 ----
parts = []

# 网格 + y轴刻度
y_ticks = [ymin + k * _step for k in range(int(round((ymax - ymin) / _step)) + 1)]
for tv in y_ticks:
    parts.append(f'<line class="grid" x1="{ml}" y1="{py(tv)}" x2="{W-mr}" y2="{py(tv)}"/>')
    parts.append(f'<text class="tick-y" x="{ml-8}" y="{py(tv)+4}" text-anchor="end">{tv}</text>')

# x轴刻度（日期）
x_idx = [0, 10, 20, 30, 40, 50, 60, 71]
for i in x_idx:
    if i >= n:
        continue
    d = bars[i]['date'][5:]  # MM-DD
    parts.append(f'<text class="tick-x" x="{px(i)}" y="{H-mb+20}" text-anchor="middle">{d}</text>')

# K线
body_w = 7.0
for i in range(n):
    b = bars[i]
    up = b['close'] >= b['open']
    cls = 'candle-up' if up else 'candle-down'
    cx = px(i)
    # 影线
    parts.append(f'<line class="{cls}" x1="{cx}" y1="{py(b["high"])}" x2="{cx}" y2="{py(b["low"])}" stroke-width="1"/>')
    # 实体
    yb = py(max(b['open'], b['close']))
    yt = py(min(b['open'], b['close']))
    hh = max(yb - yt, 1.0)
    parts.append(f'<rect class="{cls}" x="{cx-body_w/2:.1f}" y="{yt:.1f}" width="{body_w:.1f}" height="{hh:.1f}"/>')

# MA5
ma5_pts = []
for i in range(n):
    if ma5[i] is not None:
        ma5_pts.append(f"{px(i)},{py(ma5[i])}")
parts.append(f'<polyline class="ma5" points="{" ".join(ma5_pts)}"/>')

# 笔段（相邻两端点）
for i in range(len(ext) - 1):
    a_idx, a_type = ext[i]
    b_idx, b_type = ext[i + 1]
    up = (a_type == 'bottom')
    cls = 'bi-up' if up else 'bi-down'
    a_price = bars[a_idx]['low'] if a_type == 'bottom' else bars[a_idx]['high']
    b_price = bars[b_idx]['low'] if b_type == 'bottom' else bars[b_idx]['high']
    parts.append(f'<line class="{cls}" x1="{px(a_idx)}" y1="{py(a_price)}" '
                 f'x2="{px(b_idx)}" y2="{py(b_price)}" '
                 f'marker-end="url(#arr-{"up" if up else "down"})"/>')

# 端点
for idx, typ in ext:
    b = bars[idx]
    price = b['low'] if typ == 'bottom' else b['high']
    tt = f"{b['date']} {'顶' if typ == 'top' else '底'}分型  ¥{price:.2f}"
    parts.append(f'<circle class="endpoint" cx="{px(idx)}" cy="{py(price)}" r="4.6">'
                 f'<title>{tt}</title></circle>')

svg = "\n  ".join(parts)

html = f'''<style>
  :root {{
    --surface: #fcfcfb; --ink: #0b0b0b; --ink2: #52514e; --muted: #898781;
    --grid: #e1e0d9; --axis: #c3c2b7;
    --up: #e34948; --down: #0a8f4a; --ma5: #eb6834;
  }}
  @media (prefers-color-scheme: dark) {{
    :root:not([data-theme="light"]) {{
      --surface: #1a1a19; --ink: #ffffff; --ink2: #c3c2b7; --muted: #898781;
      --grid: #2c2c2a; --axis: #383835;
      --up: #e66767; --down: #2fbf6f; --ma5: #d95926;
    }}
  }}
  :root[data-theme="dark"] {{
    --surface: #1a1a19; --ink: #ffffff; --ink2: #c3c2b7; --muted: #898781;
    --grid: #2c2c2a; --axis: #383835;
    --up: #e66767; --down: #2fbf6f; --ma5: #d95926;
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
  .sw {{ width: 14px; height: 3px; border-radius: 2px; display: inline-block; }}
  .sw.rect {{ width: 10px; height: 12px; border-radius: 1px; }}
  .sw.up {{ background: var(--up); }} .sw.down {{ background: var(--down); }}
  .sw.ma5 {{ background: var(--ma5); }}
  .sw.dot {{ width: 9px; height: 9px; border-radius: 50%; background: var(--ink); }}
  svg {{ width: 100%; height: auto; display: block; }}
  .grid {{ stroke: var(--grid); stroke-width: 1; }}
  .tick-y, .tick-x {{ fill: var(--muted); font-size: 11px; }}
  .candle-up {{ fill: var(--up); stroke: var(--up); }}
  .candle-down {{ fill: var(--down); stroke: var(--down); }}
  .ma5 {{ fill: none; stroke: var(--ma5); stroke-width: 2; }}
  .bi-up {{ stroke: var(--up); stroke-width: 2.6; fill: none; stroke-linecap: round; }}
  .bi-down {{ stroke: var(--down); stroke-width: 2.6; fill: none; stroke-linecap: round; }}
  .endpoint {{ fill: var(--ink); stroke: var(--surface); stroke-width: 2; }}
  .up-fill {{ fill: var(--up); }} .down-fill {{ fill: var(--down); }}
</style>
  <h1>{NAME} ({CODE}) · 日线 · MA5笔回测</h1>
  <p class="sub">{bars[0]['date']} ~ {bars[-1]['date']} · 前复权 · 最小笔长 ≥3 根K线 · 红色=上涨/向上笔，绿色=下跌/向下笔（中国习惯）</p>
  <div class="legend">
    <span class="item"><span class="sw rect up"></span>阳线（涨）</span>
    <span class="item"><span class="sw rect down"></span>阴线（跌）</span>
    <span class="item"><span class="sw ma5"></span>MA5</span>
    <span class="item"><span class="sw up"></span>向上笔</span>
    <span class="item"><span class="sw down"></span>向下笔</span>
    <span class="item"><span class="sw dot"></span>笔端点（顶/底）</span>
  </div>
  <svg viewBox="0 0 {W} {H}" role="img" aria-label="{NAME} MA5笔回测图">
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
print(f'written {OUT}  ({len(ext)} endpoints, {n} bars)')
