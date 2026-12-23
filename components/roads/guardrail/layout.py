"""Guardrail centreline and post stations for Blender and plan review."""
import numpy as np


def stations(knots, spec):
    """Hermite spans along the plan arc. Interpolate beam height above grade."""
    plan = np.asarray(knots)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(plan, axis=0), axis=1))]
    data = np.column_stack((plan,spec['tops']))
    tangent = np.gradient(data,s,axis=0)
    distances = np.linspace(0,s[-1],1+round(s[-1]/(75*.0254)))
    for index,station in spec.get('post_stations_m',{}).items():
        distances[int(index)] = station
    assert np.all(np.diff(distances)>0)
    i = np.searchsorted(s[1:-1],distances)
    d = (s[i+1]-s[i])[:,None]
    t = (distances-s[i])[:,None]/d
    blend = t*t*(3-2*t)
    return (data[i]*(1-blend) + data[i+1]*blend
               + d*t*(1-t)*((1-t)*tangent[i]-t*tangent[i+1]))
