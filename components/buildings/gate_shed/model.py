"""Grey metal shed behind the south gate. Local +X is the gable front, Y runs along it."""
from mcity.blender.parts import Instance, Matrix, base, np, pi, site


def gate_shed():
    """The front was fitted to SfM points of the July drive. The back is hidden, so the depth is a minimum."""
    plan = site['gate_shed']
    x, y, yaw = plan['front']
    width, depth, eave, peak = (plan[k] for k in ('width', 'depth', 'eave', 'peak'))
    o = Instance('gate_shed',base((x, y)), yaw*pi/180)
    half, slope = width/2, np.arctan2(peak-eave, width/2)
    section = [(-half, -.6), (half, -.6), (half, eave), (0, peak), (-half, eave)]
    o.add('siding', 'siding', [(a, b, c) for a in (0, -depth) for b, c in section],
          [(0,1,2,3,4), (9,8,7,6,5), *((i, i+5, (i+1) % 5+5, (i+1) % 5) for i in range(5))])
    # Standing ribs of the wall sheets, 41 cm apart in the July photographs.
    for b in np.arange(-half+.2, half, .41):
        top = peak-abs(b)*np.tan(slope)
        o.box('rib', 'siding', (.012, b, (top-.6)/2), (.024, .035, top+.6))
    for side in (-1, 1):
        for a in np.arange(.4, depth, .82):
            o.box('rib', 'siding', (-a, side*(half+.012), (eave-.6)/2), (.035, .024, eave+.6))
    run = half+.36
    for side in (-1, 1):
        turn = Matrix.Rotation(-side*slope, 3, 'X')
        z = peak+.05-run*.5*np.tan(slope)
        o.box('roof', 'metal', (-depth/2, side*run*.5, z), (depth+.5, run/np.cos(slope), .06), turn)
        o.box('fascia', 'trim', (.265, side*run*.5, z-.03), (.03, run/np.cos(slope), .16), turn)
        o.box('gutter', 'trim', (-depth/2, side*(run+.05), peak-run*np.tan(slope)-.02), (depth+.5, .11, .11))
    for a in plan['downspouts']:
        o.box('downspout', 'slate', (-a, half+.06, (eave-.6)/2), (.08, .07, eave+.6))
    b, z, w, h = plan['louvre']
    o.box('louvre', 'trim', (.03, b, z), (.06, w, h))
    for k in range(6):
        o.box('slat', 'zinc', (.066, b, z-h/2+(k+.5)*h/6), (.02, w-.1, h/6-.03), Matrix.Rotation(.5, 3, 'Y'))
    # Rail of the sliding door at the south end, and the conduit below the peak.
    b0, b1, z = plan['door_rail']
    o.box('door_rail', 'trim', (.05, (b0+b1)/2, z), (.07, b1-b0, .06))
    o.box('door_edge', 'trim', (.04, b0, z/2-.3), (.05, .05, z+.6))
    o.rod('conduit', 'zinc', (.03, 0, peak-.35), (.03, 0, peak-1.72), .017)
    o.box('box', 'zinc', (.05, 0, peak-1.78), (.08, .13, .17))
    o.finish()
