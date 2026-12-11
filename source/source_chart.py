"""Wave 61 audited chart ring generator, reused in the bilateral chart.
Copyright (c) 2026 Timothy Charles Holborn
CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""
from math import sqrt,cos,sin,pi

def section_rings(stations, axis, segments, relief=0.0):
    """Expand editable section profiles in millimetres to native loft sections in metres."""
    for coordinate, u, v, ru, rv, amplitude in stations:
        ring = []
        for index in range(segments):
            theta = 2 * pi * -index / segments
            r = 1 + relief * amplitude * cos(18 * theta)
            p = u + r * ru * cos(theta)
            q = v + r * rv * sin(theta)
            xyz = (p, q, coordinate) if axis == "z" else (p, coordinate, -q)
            ring.append(tuple(value * 0.001 for value in xyz))
        yield ring

GLOBE = [
    (-23.0, 5.6, -3.4, 1.55, 1.35, 0), (-21.8, 5.0, -3.1, 1.85, 1.55, 0),
    (-19.3, 4.0, -2.6, 1.98, 1.68, 0), (-16.6, 3.4, -2.0, 1.76, 1.63, 0),
    (-14.5, 3.0, -1.45, 1.68, 1.61, 0), (-12.6, 2.25, -0.9, 2.14, 2.10, 0),
    (-11.6, 1.3, -0.5, 4.12, 4.03, 0), (-10.0, 0.5, -0.2, 6.8, 6.7, 0),
    (-7.8, 0.1, 0, 9.10, 9.05, 0), (-5.4, 0, 0, 10.69, 10.52, 0),
    (-2.5, 0, 0, 11.58, 11.43, 0), (0.1, 0, 0, 11.99, 11.75, 0),
    (2.6, 0, 0, 11.70, 11.46, 0), (5.0, 0, 0, 10.92, 10.69, 0),
    (7.2, 0, 0, 9.43, 9.21, 0), (8.7, 0, 0, 7.86, 7.69, 0),
    (9.8, 0, 0, 6.41, 6.15, 0), (10.2, 0, 0, 5.67, 5.47, 0),
    (10.7, 0, 0, 5.32, 5.13, 0), (11.45, 0, 0, 4.66, 4.51, 0),
    (12.18, 0, 0, 3.64, 3.55, 0), (12.70, 0, 0, 2.38, 2.29, 0),
    (12.95, 0, 0, 1.29, 1.27, 0), (13.04, 0, 0, 0.47, 0.45, 0),
]

AQUEOUS_PROFILE = [
    (6.40, 0, 0, 4.75, 4.61, 0.55), (6.77, 0, 0, 5.66, 5.43, 1),
    (7.18, 0, 0, 6.35, 6.09, 1), (7.50, 0, 0, 6.52, 6.25, 1),
    (7.80, 0, 0, 5.75, 5.52, 0.82), (8.12, 0, 0, 3.62, 3.49, 0.42),
    (8.42, 0, 0, 2.75, 2.71, 0.12), (8.69, 0, 0, 3.74, 3.62, 0.12),
    (9.14, 0, 0, 5.79, 5.59, 0.20), (9.50, 0, 0, 5.86, 5.76, 0.25),
    (9.92, 0, 0, 5.51, 5.31, 0.08), (10.35, 0, 0, 4.99, 4.81, 0),
    (11.15, 0, 0, 4.48, 4.32, 0), (11.80, 0, 0, 3.43, 3.31, 0),
    (12.23, 0, 0, 2.26, 2.20, 0), (12.46, 0, 0, 0.92, 0.89, 0),
]

VITREOUS_PROFILE = [
    (-10.83, 0.59, -0.27, 1.23, 1.13, 0), (-10.22, 0.48, -0.15, 3.28, 3.19, 0),
    (-9.23, 0.25, -0.05, 6.20, 6.03, 0), (-7.5, 0.09, 0, 8.05, 7.94, 0),
    (-5.1, 0, 0, 9.63, 9.51, 0), (-2.4, 0, 0, 10.54, 10.41, 0),
    (0.15, 0, 0, 10.68, 10.57, 0), (2.40, 0, 0, 10.40, 10.29, 0),
    (4.18, 0, 0, 9.74, 9.59, 0), (5.48, 0, 0, 8.83, 8.68, 0),
    (5.78, 0, 0, 8.07, 7.93, 0), (5.94, 0, 0, 6.86, 6.69, 0),
    (6.02, 0, 0, 5.60, 5.42, 0),
]

DRAINAGE = [
    (-23.6, 13.15, -3.7, 2.13, 1.84, 0), (-21.9, 13.88, -4.55, 2.17, 1.89, 0),
    (-19.7, 14.55, -5.10, 2.30, 2.02, 0), (-16.7, 15.13, -5.73, 2.57, 2.26, 0),
    (-13.8, 15.15, -6.65, 2.91, 2.51, 0), (-10.6, 14.83, -7.57, 3.18, 2.62, 0),
    (-7.7, 14.69, -8.10, 3.48, 2.81, 0), (-4.9, 14.57, -8.18, 3.60, 2.84, 0),
    (-2.55, 14.41, -8.36, 3.29, 2.64, 0), (-0.40, 14.33, -8.70, 2.73, 2.42, 0),
    (1.24, 14.20, -8.91, 1.93, 1.85, 0), (2.12, 14.06, -9.0, 1.04, 1.0, 0),
    (2.42, 13.95, -9.01, 0.48, 0.47, 0),
]

DRAINAGE_LUMEN = [
    (-24.40, 12.96, -3.39, 1.22, 0.99, 0), (-23.25, 13.27, -3.90, 1.25, 1.02, 0),
    (-21.85, 13.90, -4.57, 1.28, 1.07, 0), (-19.62, 14.58, -5.13, 1.46, 1.20, 0),
    (-16.62, 15.13, -5.76, 1.74, 1.44, 0), (-13.71, 15.15, -6.69, 2.03, 1.65, 0),
    (-10.51, 14.83, -7.60, 2.33, 1.75, 0), (-7.60, 14.69, -8.11, 2.60, 1.95, 0),
    (-4.82, 14.57, -8.18, 2.68, 1.94, 0), (-2.50, 14.41, -8.37, 2.36, 1.75, 0),
    (-0.47, 14.33, -8.70, 1.75, 1.48, 0), (0.82, 14.22, -8.85, 1.0, 0.93, 0),
    (1.26, 14.18, -8.92, 0.42, 0.40, 0),
]

def interpolate_stations(stations, coordinate):
    for a, b in zip(stations, stations[1:]):
        if a[0] <= coordinate <= b[0]:
            ratio = (coordinate - a[0]) / (b[0] - a[0])
            return tuple(x + ratio * (y - x) for x, y in zip(a[1:], b[1:]))
    return None

def contour_hull(points):
    """Monotone-chain hull, returned in clockwise order for the loft."""
    def turn(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    vertices = sorted(set(points))
    def half(seq):
        out = []
        for point in seq:
            while len(out)>1 and turn(out[-2],out[-1],point)<=0:
                out.pop()
            out.append(point)
        return out
    return (half(vertices)[:-1]+half(vertices[::-1])[:-1])[::-1]

def equal_perimeter(ring, count):
    """Use equal contour distances to keep narrow angular spans out of the surface."""
    from bisect import bisect_right
    distance = [0.0]
    following = ring[1:]+ring[:1]
    for a,b in zip(ring,following):
        distance.append(distance[-1]+sqrt(sum((x-y)**2 for x,y in zip(a,b))))
    result = []
    for step in range(count):
        offset = distance[-1]*step/count
        i = min(len(ring)-1,bisect_right(distance,offset)-1)
        alpha = (offset-distance[i])/(distance[i+1]-distance[i])
        result.append(tuple(x+(y-x)*alpha for x,y in zip(ring[i],following[i])))
    return result

def align_rings(ring, earlier):
    if earlier is None:
        return ring
    # Optimize circular phase, preserving the original vertex winding.
    count = len(ring)
    def cost(shift):
        return sum(sum((x-y)**2 for x,y in zip(ring[(i+shift)%count],p))
                   for i,p in enumerate(earlier))
    shift = min(range(count), key=cost)
    return ring[shift:]+ring[:shift]

def orbital_rings(repair_terminal_rim=False):
    """Oblique polar loft with a small medial connective cuff between the two volumes."""
    normal_raw = (0.46, -0.60, 0.65)
    scale = sqrt(sum(value*value for value in normal_raw))
    normal = tuple(value/scale for value in normal_raw)
    lateral = sqrt(normal[0]*normal[0] + normal[2]*normal[2])
    u_axis = (normal[2]/lateral, 0, -normal[0]/lateral)
    v_axis = (normal[1]*u_axis[2], normal[2]*u_axis[0]-normal[0]*u_axis[2], -normal[1]*u_axis[0])

    def dot(a, b):
        return sum(x*y for x,y in zip(a,b))

    def projection_rows(profile, axis):
        start, finish = profile[0][0], profile[-1][0]
        params = sorted({row[0] for row in profile} | {start+(finish-start)*i/215 for i in range(215)})
        for t in params:
            a, b, ru, rv, _ = interpolate_stations(profile, t)
            center = (a,b,t) if axis == "z" else (a,t,-b)
            index = 1 if axis == "z" else 2
            A, B = normal[0]*ru, normal[index]*rv
            yield center, index, ru, rv, A, B, sqrt(A*A+B*B)

    def slice_side(rows, t):
        sides = [[], []]
        for center, index, rx, ry, A, B, extent in rows:
            ratio = (t-dot(center,normal))/extent
            if abs(ratio) >= 1:
                continue
            perpendicular = sqrt(1-ratio*ratio)
            projected_center = (dot(center,u_axis), dot(center,v_axis))
            for i, sign in enumerate((-1, 1)):
                x = rx*(A*ratio - sign*B*perpendicular)/extent
                y = ry*(B*ratio + sign*A*perpendicular)/extent
                sides[i].append((projected_center[0] + x*u_axis[0] + y*u_axis[index],
                                 projected_center[1] + x*v_axis[0] + y*v_axis[index]))
        return sides[0] + sides[1][::-1] if len(sides[0]) >= 3 else []

    def center_of(polygon):
        n = len(polygon)
        return tuple(sum(row[i] for row in polygon)/n for i in range(2))

    globe, duct = tuple(projection_rows(GLOBE,"z")), tuple(projection_rows(DRAINAGE,"y"))
    t_min = min(dot(center,normal)-extent for center, _, _, _, _, _, extent in globe) + 0.25
    inlet = tuple(projection_rows(DRAINAGE_LUMEN,"y"))
    t_max = dot((13.15,-23.6,3.7),normal)
    t_inner = min(dot(center,normal)-extent for center, _, _, _, _, _, extent in inlet) + 0.19
    inner_steps = [t_inner+(t_max-t_inner)*i/26 for i in range(26)]
    steps = [t_min+(t_max-t_min)*i/72 for i in range(73)]
    count = 96
    ray_count = 144
    directions = [(cos(-i*2*pi/ray_count),sin(-i*2*pi/ray_count)) for i in range(ray_count)]

    def world_ring(t, shape):
        return [tuple((t*normal[i]+x*u_axis[i]+y*v_axis[i])*0.001 for i in range(3))
                for x,y in shape]

    def radius_contour(polygon, origin):
        radii = [max(0.12,radial_reach(polygon,origin,direction)) for direction in directions]
        return [(origin[0]+r*x,origin[1]+r*y) for (x,y),r in zip(directions,radii)]

    def round_corners(ring):
        # Equal perimeter points let the same four-point filter apply around the full contour.
        coarse = equal_perimeter(ring, 192)
        smooth = []
        for i in range(len(coarse)):
            weights = (1, 4, 6, 4, 1)
            neighborhood = [coarse[(i+j)%len(coarse)] for j in (-2,-1,0,1,2)]
            smooth.append(tuple(sum(weight*point[k] for weight,point in zip(weights,neighborhood))/16
                                for k in range(2)))
        return smooth

    terminal_center=(13.15,-23.6,3.7)
    terminal_u,terminal_v=dot(terminal_center,u_axis),dot(terminal_center,v_axis)

    def terminal_ring(t,ring,inner):
        if not repair_terminal_rim:
            return ring
        influence=max(0.0,min(1.0,1.-(t_max-t)/2.9))
        if influence==0.:
            return ring
        # The concentric core and wall share one physically open annular terminus.
        # A short cubic transition preserves the remainder of the native source chart.
        influence=influence*influence*(3.-2.*influence)
        a,b=(1.04,.90) if inner else (2.13,1.82)
        u=terminal_u+.34*(t_max-t)
        v=terminal_v-.18*(t_max-t)
        contour=[(u+a*cos(-2*pi*i/count),v+b*sin(-2*pi*i/count)) for i in range(count)]
        fitted=align_rings(world_ring(t,contour),ring)
        return [tuple((1.-influence)*old+influence*new for old,new in zip(p,q)) for p,q in zip(ring,fitted)]

    earlier = None
    exterior = []
    for t in steps:
        eye, lac = slice_side(globe,t), slice_side(duct,t)
        if not (eye or lac):
            continue
        if eye and lac:
            # A convex plane contour creates a broad, rounded short cuff instead of a radial cusp.
            outline = contour_hull(eye+lac)
            origin = center_of(outline)
            outline = [(origin[0]+(x-origin[0])*1.025,origin[1]+(y-origin[1])*1.025)
                       for x,y in outline]
        else:
            single = eye or lac
            outline = radius_contour(single,center_of(single))
        smooth = round_corners(outline)
        ring = align_rings(world_ring(t,equal_perimeter(smooth,count)),earlier)
        ring = terminal_ring(t,ring,False)
        exterior.append((t,ring))
        earlier = ring

    # Smooth corresponding contour points across the stations flanking the cuff.
    # All output points stay in their authored section plane.
    weights = (1, 6, 15, 20, 15, 6, 1)
    for index,(t,ring) in enumerate(exterior):
        strength = max(0.0,min(1.0,(t-6.0)/2.2,(16.9-t)/2.2))
        if strength > 0 and 3 <= index < len(exterior)-3:
            neighbors = exterior[index-3:index+4]
            smoothed_ring = []
            for i,p in enumerate(ring):
                positions = [tuple(neighbor[i][j]-normal[j]*(depth-t)*0.001
                              for j in range(3)) for depth,neighbor in neighbors]
                average = [sum(weight*value for weight,value in zip(weights,coordinate))/64.0
                           for coordinate in zip(*positions)]
                smoothed_ring.append(tuple(old*(1-strength)+new*strength for old,new in zip(p,average)))
            yield smoothed_ring
        else:
            yield ring

    # Return through the designed drain aperture as one continuous shell.
    for t in [t_max, *inner_steps[::-1]]:
        lumen = slice_side(inlet,t)
        if lumen:
            shape = radius_contour(lumen,center_of(lumen))
            ring = align_rings(world_ring(t,equal_perimeter(round_corners(shape),count)),earlier)
            ring = terminal_ring(t,ring,True)
            yield ring
            earlier = ring

def radial_reach(polygon, origin, direction):
    ux, uz = direction
    ox, oz = origin
    distances = []
    for (x, z), (end_x, end_z) in zip(polygon, polygon[1:] + polygon[:1]):
        dx, dz = end_x - x, end_z - z
        determinant = ux * dz - uz * dx
        if abs(determinant) < 1e-9:
            continue
        fraction = ((x-ox)*uz - (z-oz)*ux) / determinant
        if 0 <= fraction <= 1:
            d = ((x-ox)*dz - (z-oz)*dx) / determinant
            if d >= 0:
                distances.append(d)
    return max(distances, default=0.0)
