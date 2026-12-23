"""Stage 1 scorecard: completeness, surface kind, base colour and position.

Pools the results of the separate checks for one scene version and writes
  position_summary.json, position_worst.csv, position_map.png and scorecard.md.
Position has three sources:
  ground edges  the true edges in layout/edge_reference.json, read by eye on random samples
                (position_patches.py). The automatic matcher is not used for the score: where
                the scene lacks a gravel strip it follows the wrong side of the strip.
  markings      position_lines.py
  objects       position_objects.py, without the matches an eye review found false
A marking sample or an object counts as measured only if its best match clearly beats every
rival and two independent halves of the photographs agree. The share that was measured
stands beside every score.

The overall average counts the 13 rows named in AVERAGE equally. The list is fixed, so that
versions stay comparable; a row without a score stops the average instead of changing it.
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402
from matplotlib.colors import LinearSegmentedColormap   # noqa: E402
from scipy.spatial import cKDTree   # noqa: E402
import shapely as sh              # noqa: E402

AVERAGE = ('Completeness', 'Surface kind', 'Base colour', 'Curb', 'Road edge to grass or gravel',
           'Sidewalk and other ground edges', 'Road marking, sideways', 'Sign', 'Street lamp', 'Signal head',
           'Facing: sign', 'Facing: signal head', 'Facing: street lamp')
BLUE = LinearSegmentedColormap.from_list('blue', ['#cce3fd', '#84b9f3', '#338ced', '#1b64be', '#0e3d7e'])

EDGES = {'Curb': ('curb',), 'Road edge to grass or gravel': ('road | grass', 'road | gravel'),
         'Sidewalk and other ground edges': ('walk | grass', 'grass | gravel', 'pavement change', 'tactile panel')}
LINES = {'Road marking, sideways': 'marking', 'Road marking, lengthways': 'marking end'}
OBJECTS = ('sign', 'signal head', 'signal support', 'street lamp', 'channelizer', 'barrier and fence', 'structure',
           'cabinet and other')


def number(row, key):
    value = row.get(key)
    return float(value) if value not in ('', None, 'nan') else np.nan


def usable(row, opts):
    """A clear, repeatable position that does not sit on the edge of the search range."""
    if not row.get('score') or row['edge_of_range'] == 'True':
        return False
    return number(row, 'score')-number(row, 'rival') > opts.lead and number(row, 'half_gap') <= opts.agree


def turn_usable(row, opts):
    return usable(row, opts) and number(row, 'turn_lead') > opts.turn_lead and number(row, 'turn_gap') <= opts.turn_agree


def interval(hits, n):
    """95% Wilson interval of a share."""
    z, p = 1.96, hits/n
    mid, half = (p+z*z/2/n)/(1+z*z/n), z*np.sqrt(p*(1-p)/n+z*z/4/n/n)/(1+z*z/n)
    return [round(float(mid-half), 3), round(float(mid+half), 3)]


def reference_errors(opts, data):
    """Distance from every reference point to the scene's boundary of the same kind."""
    points = json.loads(opts.reference.read_text())
    pair = np.array([str(o).split()[1] if len(str(o).split()) > 1 else '' for o in data['owner']])
    tree = cKDTree(data['xyz'][:, :2])
    out = []
    for p in points:
        n = np.array(p['normal'])
        near = np.array(tree.query_ball_point(p['xy'], 1.6), int)
        near = near[(data['kind'][near] == p['kind']) & (pair[near] == p['pair']) & (data['normal'][near] @ n > .9)]
        d = data['xyz'][near, :2]-p['xy']
        across, along = np.abs(d @ n), np.abs(d @ [-n[1], n[0]])
        across = across[along < .6]
        if p['absent']:   # wrong while the scene still draws an edge there
            out.append((p, np.inf if (across < .5).any() else 0.))
        else:
            out.append((p, across.min() if len(across) else np.inf))
    return out


def edge_stats(errors, limit):
    e = np.array(errors)
    hits = int((e <= limit).sum())
    return dict(unit='samples', measured=len(e), within=round(hits/len(e), 3), interval_95=interval(hits, len(e)),
                within_25cm=round(float((e <= .25).mean()), 3), over_50cm_or_no_such_edge=round(float((e > .5).mean()), 3),
                median=round(float(np.median(e)), 3))


def overall(scores):
    """Mean of the AVERAGE rows, and the rows that have no score."""
    missing = [name for name in AVERAGE if scores.get(name) is None]
    return (None if missing else float(np.mean([scores[name] for name in AVERAGE]))), missing


def stats(error, weight, limit):
    order = np.argsort(error)
    e, w = error[order], weight[order]
    c = np.cumsum(w)/w.sum()
    at = lambda q: float(e[min(np.searchsorted(c, q), len(e)-1)])
    return dict(within=round(float(w[e <= limit].sum()/w.sum()), 3), median=round(at(.5), 3), p90=round(at(.9), 3))


def position(opts):
    data = dict(np.load(opts.lines))
    kind = np.where(data['end'], 'marking end', data['kind'])
    size, off = data['length'], np.abs(data['shift'])
    summary = {}
    errors = reference_errors(opts, data)
    for name, kinds in EDGES.items():
        summary[name] = edge_stats([e for p, e in errors if p['kind'] in kinds], opts.limit)
    summary['All ground edges'] = edge_stats([e for p, e in errors if p['kind'] != 'marking'], opts.limit)
    paint = edge_stats([e for p, e in errors if p['kind'] == 'marking'], opts.limit)
    for name, what in LINES.items():
        k = kind == what
        seen, ok = k & data['seen'], k & data['matched']
        summary[name] = dict(unit='m', visible=round(float(size[seen].sum())), measured=round(float(size[ok].sum())),
                             **stats(off[ok], size[ok], opts.limit))
    summary['Road marking, sideways']['by_eye'] = paint
    verdict = {}
    if opts.review:
        with opts.review.open() as file:
            verdict = {r['unit']: r['verdict'] for r in csv.DictReader(file)}
    with opts.objects.open() as file:
        rows = list(csv.DictReader(file))
    for r in rows:
        if r['unit'] in verdict or r['family'].startswith('span'):   # wires are too thin to match
            r['score'] = ''
    for g in OBJECTS:
        some = [r for r in rows if r['group'] == g]
        ok = [r for r in some if usable(r, opts)]
        entry = dict(unit='objects' if g not in ('barrier and fence', 'structure') else 'pieces', visible=len(some), measured=len(ok))
        if ok:
            entry.update(stats(np.array([number(r, 'horizontal') for r in ok]), np.ones(len(ok)), opts.limit))
        if ok and g in ('sign', 'signal head'):   # posts have no clear end at the ground
            entry['height'] = stats(np.array([abs(number(r, 'dz')) for r in ok]), np.ones(len(ok)), opts.limit)
        turned = [r for r in some if turn_usable(r, opts)]
        if turned:
            entry['facing'] = dict(could=sum(number(r, 'turn') == number(r, 'turn') for r in some), measured=len(turned),
                                   **stats(np.array([abs(number(r, 'turn')) for r in turned]), np.ones(len(turned)), opts.turn))
        summary[g[0].upper()+g[1:]] = entry
    return data, kind, rows, summary, errors


def worst(opts, data, kind, rows):
    """Runs of one line that are off by more than twice the limit, and the objects that are."""
    out = []
    # The size of a large mismatch is only a lead: the matcher may follow a neighbouring edge.
    bad = data['matched'] & (np.abs(data['shift']) > 2*opts.limit)
    for owner in np.unique(data['owner'][bad]):
        k = np.flatnonzero(bad & (data['owner'] == owner))
        points = sh.points(data['xyz'][k, :2])
        parts = np.asarray(sh.get_parts(sh.union_all(sh.buffer(points, 1.6))))
        which = sh.STRtree(parts).query(points)[1]
        for p in np.unique(which):
            i = k[which == p]
            length = data['length'][i].sum()
            if length < 1.5:
                continue
            c = data['xyz'][i].mean(axis=0)
            out.append(dict(what=kind[i[0]], name=owner, x=round(c[0], 1), y=round(c[1], 1), metres=round(float(length), 1),
                            error_cm=round(float(np.median(np.abs(data['shift'][i])))*100), views=int(np.median(data['views'][i]))))
    out.sort(key=lambda r: -abs(r['error_cm'])*min(r['metres'], 20))
    objects = [dict(what=r['group'], name=r['unit'], x=r['x'], y=r['y'], metres='', views=r['views'],
                    error_cm=round(number(r, 'horizontal')*100), move_x_cm=round(number(r, 'dx')*100), move_y_cm=round(number(r, 'dy')*100),
                    height_cm=round(number(r, 'dz')*100) if r['group'] in ('sign', 'signal head') else '',
                    turn_deg=round(number(r, 'turn')) if turn_usable(r, opts) else '')
               for r in rows if usable(r, opts) and (number(r, 'horizontal') > opts.limit or
                                                     (r['group'] in ('sign', 'signal head') and abs(number(r, 'dz')) > opts.limit) or
                                                     (turn_usable(r, opts) and abs(number(r, 'turn')) > opts.turn))]
    objects.sort(key=lambda r: -r['error_cm'])
    fields = ['what', 'name', 'x', 'y', 'metres', 'error_cm', 'move_x_cm', 'move_y_cm', 'height_cm', 'turn_deg', 'views']
    with (opts.output/'position_worst.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(out+objects)
    return out, objects


def chart(opts, data, kind, rows, errors):
    fig, axes = plt.subplots(1, 3, figsize=(18, 10.4), sharex=True, sharey=True, layout='constrained')
    scale = dict(vmin=0, vmax=.5, cmap=BLUE)
    paint = np.isin(kind, ['marking', 'marking end'])
    edges = [(p, e) for p, e in errors if p['kind'] != 'marking']
    ax = axes[0]
    ax.scatter(*data['xyz'][~paint & data['seen'], :2].T, s=1, c='#c9c9c9')
    dots = ax.scatter(*np.array([p['xy'] for p, _ in edges]).T, s=46, c=[min(e, 1) for _, e in edges], edgecolors='#555555', linewidths=.6, **scale)
    ax.set_title(f'Curbs, road and ground edges: {len(edges)} random samples')
    ax = axes[1]
    ax.scatter(*data['xyz'][paint & data['seen'] & ~data['matched'], :2].T, s=1, c='#c9c9c9')
    ok = paint & data['matched']
    order = np.flatnonzero(ok)[np.argsort(np.abs(data['shift'][ok]))]
    ax.scatter(*data['xyz'][order, :2].T, s=8, c=np.abs(data['shift'][order]), **scale)
    ax.set_title('Road markings')
    ax = axes[2]
    good, rest = [r for r in rows if usable(r, opts)], [r for r in rows if not usable(r, opts)]
    good.sort(key=lambda r: number(r, 'horizontal'))
    ax.scatter([float(r['x']) for r in rest], [float(r['y']) for r in rest], s=7, c='#c9c9c9')
    ax.scatter([float(r['x']) for r in good], [float(r['y']) for r in good], s=46, c=[number(r, 'horizontal') for r in good],
               edgecolors='#555555', linewidths=.6, **scale)
    ax.set_title('Objects')
    for ax in axes:
        ax.set_aspect('equal')
        ax.set_xlabel('x, metres east')
        ax.grid(color='#eeeeee', linewidth=.7)
        ax.set_axisbelow(True)
        ax.spines[['top', 'right']].set_visible(False)
    axes[0].set_ylabel('y, metres north')
    bar = fig.colorbar(dots, ax=axes, shrink=.45, extend='max', pad=.01)
    bar.set_label('Position error, metres')
    fig.suptitle(f'Position error of the Stage 1 scene, {opts.version}. Grey: visible, but not measured', fontsize=14)
    fig.savefig(opts.output/'position_map.png', dpi=100)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--lines', type=Path, required=True, help='lines_both.npz from position_lines.py')
    ap.add_argument('--objects', type=Path, required=True, help='objects.csv from position_objects.py')
    ap.add_argument('--review', type=Path, help='Eye review of matches: unit, verdict; every unit in it is left out')
    ap.add_argument('--reference', type=Path, default=Path('layout/edge_reference.json'))
    ap.add_argument('--materials', type=Path, required=True, help='Output folder of material_check.py')
    ap.add_argument('--completeness', type=Path, required=True, help='metrics.json of the completeness check')
    ap.add_argument('--version', required=True, help='Scene version, as named in the completeness file')
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--limit', type=float, default=.1, help='Largest acceptable position error, in metres')
    ap.add_argument('--turn', type=float, default=5, help='Largest acceptable turn, in degrees')
    ap.add_argument('--lead', type=float, default=.02)
    ap.add_argument('--agree', type=float, default=.1)
    ap.add_argument('--turn-lead', type=float, default=.02)
    ap.add_argument('--turn-agree', type=float, default=8)
    opts = ap.parse_args()
    opts.output.mkdir(parents=True, exist_ok=True)
    data, kind, rows, summary, errors = position(opts)
    lines, objects = worst(opts, data, kind, rows)
    chart(opts, data, kind, rows, errors)
    (opts.output/'position_summary.json').write_text(json.dumps(summary, indent=1)+'\n')
    kinds = json.loads((opts.materials/'class_summary.json').read_text())['reviewed']['all']
    colour = [json.loads((opts.materials/n).read_text()) for n in ('colour_summary.json', 'colour_summary_sign_reference.json')]
    tables = []
    for n in ('colour.csv', 'colour_sign_reference.csv'):
        with (opts.materials/n).open() as file:
            tables.append({r['material']: r for r in csv.DictReader(file)})
    left_out = {*colour[0]['patches_missed_object'], *colour[0]['materials_unscored']}
    scored = [m for m in tables[0] if m not in left_out]
    worst_case = {m: [number(t[m], 'delta_e') for t in tables] for m in scored}
    area = {m: number(tables[0][m], 'area_m2') for m in scored}
    fine, wrong = ([m for m in scored if test(worst_case[m])] for test in (lambda e: max(e) <= 5, lambda e: min(e) > 5))
    share = lambda some: sum(area[m] for m in some)/sum(area.values())
    recall = json.loads(opts.completeness.read_text())
    text = [f'# Stage 1 scorecard, {opts.version}', '', '| Check | Score | Measured on |', '|---|---|---|']
    found = recall[opts.version]
    text.append(f"| Completeness: structure in the photos that the scene has | {found['all']:.0f}% ({found['without_perimeter_fence']:.0f}% without the perimeter fence) | July structure points |")
    text.append(f"| Surface kind: visible area with the right kind of surface | {kinds['area_weighted']:.0%} ({kinds['interval_95'][0]:.0%} to {kinds['interval_95'][1]:.0%}) | {kinds['area_m2']} m² |")
    text.append(f'| Base colour: materials whose hue and saturation fit | {len(fine)} of {len(scored)} fit, {len(wrong)} are off, {len(scored)-len(fine)-len(wrong)} unclear ({share(fine):.0%}, {share(wrong):.0%} and {1-share(fine)-share(wrong):.0%} of the area) | {len(scored)} materials |')
    for name, s in summary.items():
        base = f"| Position: {name[0].lower()+name[1:]} within {opts.limit*100:.0f} cm "
        if 'interval_95' in s:
            text.append(base+f"| {s['within']:.0%} ({s['interval_95'][0]:.0%} to {s['interval_95'][1]:.0%}); {s['over_50cm_or_no_such_edge']:.0%} over 50 cm or no such edge | {s['measured']} random samples |")
        elif 'within' in s:
            text.append(base+f"| {s['within']:.0%} (median {s['median']*100:.0f} cm, 90% under {s['p90']*100:.0f} cm) | {s['measured']} of {s['visible']} {s['unit']} |")
        else:
            text.append(base+f"| not measurable | 0 of {s['visible']} {s['unit']} |")
        if 'height' in s:
            text.append(f"| Height: {name.lower()} within {opts.limit*100:.0f} cm | {s['height']['within']:.0%} | {s['measured']} of {s['visible']} |")
        if 'facing' in s and s['facing']['measured'] >= 10:
            f = s['facing']
            text.append(f"| Facing: {name.lower()} within {opts.turn:.0f}° | {f['within']:.0%} (median {f['median']:.0f}°, 90% under {f['p90']:.0f}°) | {f['measured']} of {f['could']} |")
    scores = {'Completeness': found['all']/100, 'Surface kind': kinds['area_weighted'], 'Base colour': len(fine)/len(scored)}
    scores |= {name: s.get('within') for name, s in summary.items()}
    scores |= {f'Facing: {name.lower()}': s['facing']['within'] for name, s in summary.items() if 'facing' in s}
    mean, missing = overall(scores)
    if missing:
        text += ['', f"**Overall average: not available.** No score for: {', '.join(missing)}."]
    else:
        text += ['', f'**Overall average: {mean:.0%}**, the plain mean of these {len(AVERAGE)} scores:', '', '| Row | Score |', '|---|---|']
        text += [f'| {name} | {scores[name]:.0%} |' for name in AVERAGE]
    (opts.output/'scorecard.md').write_text('\n'.join(text)+'\n')
    print('\n'.join(text))
    print(len(lines), 'line runs over', 2*opts.limit, 'm;', len(objects), 'objects off')


if __name__ == '__main__':
    main()
