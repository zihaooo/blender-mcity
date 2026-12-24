"""Guardrail centreline and post stations for Blender and plan review."""
import numpy as np

PITCH = 75*.0254


def centreline(knots, spec):
    """Length of the plan arc and a function that gives x, y and rail-top height on its Hermite spans.
    Stations beyond an end follow the tangent there."""
    plan = np.asarray(knots)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(plan, axis=0), axis=1))]
    data = np.column_stack((plan,spec['top_z']))
    tangent = np.gradient(data,s,axis=0)

    def at(distances):
        distances = np.asarray(distances,float)
        inside = np.clip(distances,0,s[-1])
        i = np.searchsorted(s[1:-1],inside)
        d = (s[i+1]-s[i])[:,None]
        t = (inside-s[i])[:,None]/d
        blend = t*t*(3-2*t)
        points = (data[i]*(1-blend) + data[i+1]*blend
                  + d*t*(1-t)*((1-t)*tangent[i]-t*tangent[i+1]))
        ends = tangent[np.where(distances<0,0,-1)]
        return points+(distances-inside)[:,None]*ends
    return s[-1],at


def post_stations(knots, spec):
    """Stations of the posts: equal bays, moved by the measured shifts of the profile."""
    length,_ = centreline(knots,spec)
    even = np.linspace(0,length,1+round(length/PITCH))
    return even+np.asarray(spec.get('post_shift_cm',np.zeros(len(even))))*.01


def stations(knots, spec):
    """x, y and rail-top height at each post."""
    return centreline(knots,spec)[1](post_stations(knots,spec))
