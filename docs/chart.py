"""The picture of the gains (docs/gain.svg), drawn by build.py from prize.json: one line a window, from the fit without the pieces to the fit with them."""
GREY, BLUE, INK, SOFT, GRID = '#8c8c8c', '#257de0', '#191919', '#666666', '#e4e4e4'


def svg(rows, title, note):
    W, LEFT, RIGHT, TOP, H = 860, 236, 30, 92, 27 if len(rows) < 25 else 21; end = TOP + H * len(rows); x = lambda v: LEFT + (W - LEFT - RIGHT) * v / 100
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {end + 62}" width="{W}" height="{end + 62}" role="img" aria-label="{title}" font-family="system-ui,Segoe UI,Helvetica,Arial,sans-serif">',
         f'<rect width="{W}" height="{end + 62}" fill="#ffffff"/>', f'<text x="16" y="28" font-size="17" font-weight="600" fill="{INK}">{title}</text>',
         f'<circle cx="22" cy="54" r="5.5" fill="{GREY}"/><text x="34" y="58.5" font-size="13" fill="{INK}">without the pieces</text>',
         f'<circle cx="170" cy="54" r="5.5" fill="{BLUE}"/><text x="182" y="58.5" font-size="13" fill="{INK}">with the pieces</text>']
    for v in range(0, 101, 20):
        o += [f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{TOP - 8}" y2="{end}" stroke="{GRID}"/>', f'<text x="{x(v):.1f}" y="{end + 18}" font-size="12" text-anchor="middle" fill="{SOFT}">{v}</text>']
    last = None
    for i, r in enumerate(rows):
        y = TOP + H * i + H / 2; a, b = r['without'], r['with']
        if r['scroll'] != last: o.append(f'<text x="16" y="{y + 4.5:.1f}" font-size="13" font-weight="600" fill="{INK}">{r["scroll"]}</text>')
        last = r['scroll']
        o += [f'<g><title>{r["scroll"]}, slices {r["slices"]}, {r["steps"]:,} steps: {a:.1f} without, {b:.1f} with the pieces</title>',
              f'<text x="{LEFT - 14}" y="{y + 4.5:.1f}" font-size="12" text-anchor="end" fill="{SOFT}">{r["slices"]}</text>',
              f'<line x1="{x(a):.1f}" x2="{x(b):.1f}" y1="{y:.1f}" y2="{y:.1f}" stroke="{BLUE}" stroke-opacity=".35" stroke-width="4"/>',
              f'<circle cx="{x(a):.1f}" cy="{y:.1f}" r="6.5" fill="{GREY}" stroke="#ffffff" stroke-width="2"/>', f'<circle cx="{x(b):.1f}" cy="{y:.1f}" r="6.5" fill="{BLUE}" stroke="#ffffff" stroke-width="2"/>',
              f'<text x="{x(b) + 13:.1f}" y="{y + 4.5:.1f}" font-size="13" fill="{INK}">{b:.1f}</text></g>']
    return '\n'.join(o + [f'<text x="16" y="{end + 46}" font-size="12" fill="{SOFT}">{note}</text>', '</svg>', ''])
