# -*- coding: utf-8 -*-
"""
MA5笔 回测脚本（验证用，非系统代码）
规范：见 docs/ 中的笔定义。
  条件① 反向：两端点间 MA5 拐头（ma5[t] > ma5[t-1] 向上拐 / < 向下拐）
  端点 = 真正极值：向上笔 起点=区间最低价、终点=区间最高价；
                   向下笔 起点=区间最高价、终点=区间最低价
  最小笔长：>= 3 根K线（不足则并入相邻笔）
  假拐头：短笔（<3）端点若比再前一个同向端点更极端，则延伸替换；
          否则忽略该假拐头、保留前一个端点（绝不吞掉已确认端点）
"""
import json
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
MIN_LEN = 3

with open(DATA, encoding='utf-8') as f:
    raw = json.load(f)

klines = raw['data']['klines']
bars = []
for k in klines:
    p = k.split(',')
    bars.append({
        'date': p[0],
        'open': float(p[1]),
        'close': float(p[2]),
        'high': float(p[3]),
        'low': float(p[4]),
    })

n = len(bars)
for b in bars:
    b['body_high'] = max(b['open'], b['close'])
    b['body_low'] = min(b['open'], b['close'])

# MA5 = 5日收盘价简单平均（含当日）
ma5 = [None] * n
for i in range(n):
    if i >= 4:
        ma5[i] = statistics.mean(bars[j]['close'] for j in range(i - 4, i + 1))


def find_bottom(w0, w1):
    """在 [w0..w1] 内找最低价K线（真正的最低点）"""
    return min(range(w0, w1 + 1), key=lambda i: bars[i]['low'])


def find_top(w0, w1):
    """在 [w0..w1] 内找最高价K线（真正的最高点）"""
    return max(range(w0, w1 + 1), key=lambda i: bars[i]['high'])


# ---- 第一步：纯 MA5 拐头，生成原始端点（未做最小笔长过滤）----
raw_ext = []          # (idx, 'bottom'|'top')
direction = None
last_idx = None

for t in range(1, n):
    if ma5[t] is None or ma5[t - 1] is None or ma5[t] == ma5[t - 1]:
        continue
    if direction is None:
        direction = 'up' if ma5[t] > ma5[t - 1] else 'down'
        continue
    if direction == 'down' and ma5[t] > ma5[t - 1]:        # 拐头向上
        w0 = last_idx + 1 if last_idx is not None else 0
        b = find_bottom(w0, t)
        if b is not None:
            raw_ext.append((b, 'bottom'))
            last_idx = b
            direction = 'up'
    elif direction == 'up' and ma5[t] < ma5[t - 1]:        # 拐头向下
        w0 = last_idx + 1 if last_idx is not None else 0
        t_idx = find_top(w0, t)
        if t_idx is not None:
            raw_ext.append((t_idx, 'top'))
            last_idx = t_idx
            direction = 'down'


# ---- 第二步：最小笔长过滤 + 假拐头延伸 ----
def ext_price(e):
    idx, typ = e
    return bars[idx]['low'] if typ == 'bottom' else bars[idx]['high']


def more_extreme(e, a):
    """e 是否比 a 更极端（顶更高 / 底更低）"""
    return ext_price(e) > ext_price(a) if e[1] == 'top' else ext_price(e) < ext_price(a)


def merge(extremes, min_len=MIN_LEN):
    """顶底交替 + 最小笔长过滤。

    逐端点压入后回退修正尾部：
    - 同向相邻 -> 合并保留更极端（顶取更高 / 底取更低）
    - 反向但间距 < min_len（短笔/假拐头）：
        · 若再前一个端点与当前同向且当前更极端 -> 延伸替换
        · 否则 -> 忽略当前假拐头（保留前一个端点，绝不 pop 前一个端点）
    """
    res = []
    for e in extremes:
        res.append(e)
        while len(res) >= 2:
            a, b = res[-2], res[-1]
            if a[1] == b[1]:                      # 同向：合并，保留更极端
                if more_extreme(b, a):
                    res[-2] = b
                res.pop()
                continue
            if b[0] - a[0] + 1 >= min_len:        # 反向且够长：成笔
                break
            if len(res) >= 3 and res[-3][1] == b[1]:
                if more_extreme(b, res[-3]):      # 假拐头延伸替换
                    res[-3] = b
                    res.pop()
                    res.pop()
                    continue
                res.pop()                          # 假拐头，忽略 b
                continue
            res.pop()                              # 假拐头，忽略 b
    return res


merged = merge(raw_ext)

# ---- 输出 ----
print(f'股票: {NAME} ({CODE})')
print(f'数据区间: {bars[0]["date"]} ~ {bars[-1]["date"]}  共 {n} 根K线')
print(f'原始端点 {len(raw_ext)} 个 -> 最小笔长过滤后 {len(merged)} 个')
print()

ext = merged
if len(ext) < 2:
    print('（有效笔不足一根）')
else:
    print('笔序列（相邻两端点即一笔）：')
    print('-' * 78)
    for i in range(len(ext) - 1):
        a_idx, a_type = ext[i]
        b_idx, b_type = ext[i + 1]
        a_bar, b_bar = bars[a_idx], bars[b_idx]
        up = (a_type == 'bottom')           # 底->顶 为向上笔
        direction_cn = '向上笔' if up else '向下笔'
        a_price = a_bar['low'] if a_type == 'bottom' else a_bar['high']
        b_price = b_bar['low'] if b_type == 'bottom' else b_bar['high']
        length = b_idx - a_idx + 1
        arrow = '↑' if up else '↓'
        print(f"{arrow} {direction_cn}   {a_bar['date']} ({a_price:6.2f})  ->  "
              f"{b_bar['date']} ({b_price:6.2f})   长 {length:2d} 根K线")
    print('-' * 78)
    print()
    print('端点明细:')
    for idx, typ in ext:
        b = bars[idx]
        price = b['low'] if typ == 'bottom' else b['high']
        print(f"  {b['date']}  {typ:6s}  {price:6.2f}")
