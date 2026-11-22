"""
Geometry basics -- reusable Rhino.Geometry functions for Grasshopper.

Adding a new function with Copilot
-----------------------------------
1. Open this file and select this chat model, then ask Copilot something like:
   "Add a function here, all in Rhino geometry, that builds a <your shape/idea>.
   Follow the same style as create_cone / create_fractal_tree (defaults for
   optional inputs, a docstring listing params, return a Rhino.Geometry object)."
2. Once the function is added, ask Copilot:
   "Give me the Python code to use this function in a Grasshopper GHPython 3
   component, importing it from computational_design_and_fabrication."
3. Copy the snippet Copilot gives you into a GHPython component, wire up the
   inputs as sliders/panels, and set the output variable (e.g. `a`).
"""

import math
import Rhino.Geometry as rg
import random

def create_fractal_tree(
    base_point=None,
    base_plane=None,
    length=10.0,
    angle=25.0,
    length_factor=0.7,
    depth=8,
    branch_count=2,
):
    """
    Build a fractal (recursively branching) tree as a list of line segments.

    base_point    : Rhino.Geometry.Point3d -- start point of the trunk
    base_plane    : Rhino.Geometry.Plane   -- plane whose YAxis is the trunk
                     direction and ZAxis is the branching rotation axis
    length        : float -- trunk length
    angle         : float -- angle in degrees between sibling branches
    length_factor : float -- length multiplier applied at each new generation
    depth         : int   -- number of recursive branching generations
    branch_count  : int   -- number of branches spawned at each node

    Returns a list of Rhino.Geometry.Line.
    """
    if base_point is None:
        base_point = rg.Point3d(0, 0, 0)
    if base_plane is None:
        base_plane = rg.Plane.WorldXY

    lines = []

    def _grow(start, direction, branch_length, remaining_depth):
        if remaining_depth <= 0 or branch_length <= 1e-6:
            return

        end = start + direction * branch_length
        lines.append(rg.Line(start, end))

        if branch_count <= 1:
            offsets = [0.0]
        else:
            span = angle * (branch_count - 1)
            offsets = [-span / 2.0 + i * angle for i in range(branch_count)]

        for offset in offsets:
            rotated_direction = rg.Vector3d(direction)
            rotated_direction.Rotate(math.radians(offset), base_plane.ZAxis)
            _grow(end, rotated_direction, branch_length * length_factor, remaining_depth - 1)

    _grow(base_point, base_plane.YAxis, length, depth)

    return lines


def create_crochet_pseudosphere(
    rounds=4,
    first_round=12,
    increase=3,
    base_chain=4,
    stitch_width=1.0,
    stitch_height=2.0,
    iterations=150,
    seed=1,
    max_stitches=1500,
):
    """Build a crocheted hyperbolic form ("pseudosphere") as a mesh.

    The function follows the crochet pattern step by step:
      1. a small ring made of chain stitches,
      2. a first round of double crochets into the ring,
      3. more rounds, where every stitch gets `increase` new stitches.

    Each stitch is one mesh vertex. After every new round the stitches are
    relaxed like small springs: a stitch wants to keep its width and its
    height, and two stitches cannot be in the same place. Each round has more
    stitches than a flat circle has room for, so the surface has to ruffle.

    Params:
        rounds (int): Number of rounds worked into the ring. Default 4.
            Stitch count is multiplied by `increase` every round, so keep
            this low (5 rounds with increase 3 is already 972 stitches).
        first_round (int): Stitches in the first round. Default 12.
        increase (int): New stitches worked into each stitch. Default 3.
            1 gives a tube, 2 gives soft ruffles, 3 gives dense ruffles.
        base_chain (int): Chain stitches in the starting ring. Default 4.
            Only sets the size of the hole in the middle.
        stitch_width (float): Width of one stitch. Default 1.0.
        stitch_height (float): Height of one round. Default 2.0
            (a double crochet is about twice as tall as it is wide).
        iterations (int): Relaxation steps after each round. Default 150.
            More steps give a smoother result but take longer.
        seed (int): Seed for the small random offsets that let the surface
            ruffle. Same seed gives the same shape. Default 1.
        max_stitches (int): Safety limit on stitches in a single round.
            Rounds that would exceed it are skipped, so the form stops
            growing instead of freezing Rhino. Default 1500.

    Returns:
        Rhino.Geometry.Mesh: The crocheted surface. Each vertex is the top
        of one stitch, each ring of vertices is one round.
    """
    rng = random.Random(seed)

    points = []    # [x, y, z] of every stitch
    fixed = []     # True for stitches that must not move (the starting ring)
    springs = []   # (i, j, rest_length, stiffness)
    linked = set() # pairs joined by a spring, these are skipped in collision
    faces = []     # (a, b, c) vertex indices

    def add_spring(i, j, rest, stiffness):
        springs.append((i, j, rest, stiffness))
        linked.add((min(i, j), max(i, j)))

    # ------------------------------------------------------------------
    # 1 + 2. Starting ring (the joined chain). It stays fixed at the origin.
    # ------------------------------------------------------------------
    ring_radius = base_chain * stitch_width / (2.0 * math.pi)
    ring = []
    for i in range(first_round):
        angle = 2.0 * math.pi * i / first_round
        points.append([ring_radius * math.cos(angle),
                       ring_radius * math.sin(angle),
                       0.0])
        fixed.append(True)
        ring.append(i)

    # ------------------------------------------------------------------
    # Relaxation: springs keep stitch sizes, collisions keep stitches apart.
    # ------------------------------------------------------------------
    collision_distance = 0.9 * stitch_width

    def relax(steps):
        for _ in range(steps):
            # springs
            for i, j, rest, stiffness in springs:
                a = points[i]
                b = points[j]
                dx = b[0] - a[0]
                dy = b[1] - a[1]
                dz = b[2] - a[2]
                length = math.sqrt(dx * dx + dy * dy + dz * dz)
                if length < 1e-9:
                    continue
                move = stiffness * (length - rest) / length
                if fixed[i] and fixed[j]:
                    continue
                if fixed[i]:
                    b[0] -= dx * move
                    b[1] -= dy * move
                    b[2] -= dz * move
                elif fixed[j]:
                    a[0] += dx * move
                    a[1] += dy * move
                    a[2] += dz * move
                else:
                    move *= 0.5
                    a[0] += dx * move
                    a[1] += dy * move
                    a[2] += dz * move
                    b[0] -= dx * move
                    b[1] -= dy * move
                    b[2] -= dz * move

            # collisions: sort stitches into a grid, compare only neighbours
            cell = collision_distance
            grid = {}
            for index, p in enumerate(points):
                key = (int(math.floor(p[0] / cell)),
                       int(math.floor(p[1] / cell)),
                       int(math.floor(p[2] / cell)))
                grid.setdefault(key, []).append(index)

            for (cx, cy, cz), members in grid.items():
                for ox in (-1, 0, 1):
                    for oy in (-1, 0, 1):
                        for oz in (-1, 0, 1):
                            others = grid.get((cx + ox, cy + oy, cz + oz))
                            if not others:
                                continue
                            for i in members:
                                for j in others:
                                    if j <= i:
                                        continue
                                    if fixed[i] and fixed[j]:
                                        continue
                                    if (i, j) in linked:
                                        continue
                                    a = points[i]
                                    b = points[j]
                                    dx = b[0] - a[0]
                                    dy = b[1] - a[1]
                                    dz = b[2] - a[2]
                                    d2 = dx * dx + dy * dy + dz * dz
                                    if d2 >= cell * cell or d2 < 1e-12:
                                        continue
                                    dist = math.sqrt(d2)
                                    push = (cell - dist) / dist
                                    if fixed[i]:
                                        b[0] += dx * push
                                        b[1] += dy * push
                                        b[2] += dz * push
                                    elif fixed[j]:
                                        a[0] -= dx * push
                                        a[1] -= dy * push
                                        a[2] -= dz * push
                                    else:
                                        push *= 0.5
                                        a[0] -= dx * push
                                        a[1] -= dy * push
                                        a[2] -= dz * push
                                        b[0] += dx * push
                                        b[1] += dy * push
                                        b[2] += dz * push

    # ------------------------------------------------------------------
    # 3 + 4. Work the rounds. Round 1 puts one stitch on each ring position,
    # every later round puts `increase` stitches into each stitch.
    # ------------------------------------------------------------------
    grow_from = {}  # stitch index -> index of the stitch it was worked into

    for round_index in range(rounds):
        per_stitch = 1 if round_index == 0 else increase
        if len(ring) * per_stitch > max_stitches:
            break  # next round would be too big, stop at the last one that fits
        new_ring = []
        children_of = []

        for parent in ring:
            p = points[parent]

            # growth direction: continue the line from grandparent to parent
            if parent in grow_from:
                g = points[grow_from[parent]]
                direction = [p[0] - g[0], p[1] - g[1], p[2] - g[2]]
            else:
                direction = [p[0], p[1], 0.0]
            size = math.sqrt(sum(c * c for c in direction)) or 1.0
            direction = [c / size for c in direction]

            children = []
            for _ in range(per_stitch):
                jitter = 0.3 * stitch_width
                points.append([
                    p[0] + direction[0] * stitch_height + rng.uniform(-jitter, jitter),
                    p[1] + direction[1] * stitch_height + rng.uniform(-jitter, jitter),
                    p[2] + direction[2] * stitch_height + rng.uniform(-jitter, jitter),
                ])
                fixed.append(False)
                child = len(points) - 1
                grow_from[child] = parent
                children.append(child)
                new_ring.append(child)
                # the post of the stitch
                add_spring(parent, child, stitch_height, 1.0)
            children_of.append(children)

        count = len(new_ring)
        for k in range(count):
            # top of the round: every stitch is one stitch_width wide
            add_spring(new_ring[k], new_ring[(k + 1) % count], stitch_width, 1.0)
            # weak spring to the stitch after next, keeps the round smooth
            if count > 4:
                add_spring(new_ring[k], new_ring[(k + 2) % count],
                           2.0 * stitch_width, 0.15)

        # faces between the old round and the new round
        parents = len(ring)
        for j in range(parents):
            children = children_of[j]
            next_parent = ring[(j + 1) % parents]
            next_child = children_of[(j + 1) % parents][0]
            for k in range(len(children) - 1):
                faces.append((ring[j], children[k], children[k + 1]))
            faces.append((ring[j], children[-1], next_child))
            faces.append((ring[j], next_child, next_parent))

        ring = new_ring
        relax(iterations)

    # ------------------------------------------------------------------
    # Build the Rhino mesh
    # ------------------------------------------------------------------
    mesh = rg.Mesh()
    for p in points:
        mesh.Vertices.Add(p[0], p[1], p[2])
    for a, b, c in faces:
        mesh.Faces.AddFace(a, b, c)
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    return mesh


# ======================================================================
# Tangent sphere growth
# ======================================================================


def random_unit_vector():
    """Return a random direction on the unit sphere."""
    z = random.uniform(-1.0, 1.0)
    t = random.uniform(0.0, 2.0 * math.pi)
    r = math.sqrt(1.0 - z * z)
    return rg.Vector3d(r * math.cos(t), r * math.sin(t), z)


def rotate_vector(v, axis, angle_rad):
    """Rotate vector v around axis by angle (radians).

    Params:
        v (Rhino.Geometry.Vector3d): Vector to rotate. It is not changed.
        axis (Rhino.Geometry.Vector3d): Rotation axis.
        angle_rad (float): Rotation angle in radians.

    Returns:
        Rhino.Geometry.Vector3d: The rotated copy of v.
    """
    # 1.1 -- copy the input vector and the axis
    vv = rg.Vector3d(v)
    ax = rg.Vector3d(axis)

    # 1.2 -- the axis must be unit length
    ax.Unitize()

    # 1.3 -- build a Rhino rotation transform around the world origin
    xform = rg.Transform.Rotation(
        angle_rad,
        ax,
        rg.Point3d.Origin,
    )

    # 1.4 -- apply the transform to the vector (in place)
    vv.Transform(xform)

    return vv


def random_deflect(dir_vec, angle_max):
    """Deflect a direction vector by a random small rotation.

    Idea:
      - build a plane perpendicular to the direction,
      - pick a random axis in that plane,
      - rotate by a random angle up to angle_max.

    Params:
        dir_vec (Rhino.Geometry.Vector3d): Direction to deflect.
        angle_max (float): Largest deflection angle in radians.

    Returns:
        Rhino.Geometry.Vector3d: The deflected direction.
    """
    # 1.5 -- copy and unitize the incoming direction
    d = rg.Vector3d(dir_vec)
    d.Unitize()

    # choose a helper vector that is not (nearly) parallel to d
    helper = rg.Vector3d(0, 0, 1)
    if abs(rg.Vector3d.Multiply(d, helper)) > 0.95:
        helper = rg.Vector3d(0, 1, 0)

    # 1.6 -- build a perpendicular frame U, V around d
    U = rg.Vector3d.CrossProduct(d, helper)
    U.Unitize()
    V = rg.Vector3d.CrossProduct(d, U)
    V.Unitize()

    # 1.7 -- pick a random axis in the perpendicular plane
    phi = random.uniform(0.0, 2.0 * math.pi)
    axis = U * math.cos(phi) + V * math.sin(phi)

    # 1.8 -- rotate by a random angle up to angle_max
    ang = random.uniform(0.0, angle_max)
    return rotate_vector(d, axis, ang)


def cell_key(pt, cs):
    """Map a 3D point to a grid cell index (ix, iy, iz) for cell size cs."""
    return (
        int(math.floor(pt.X / cs)),
        int(math.floor(pt.Y / cs)),
        int(math.floor(pt.Z / cs)),
    )


def neighbor_keys(k):
    """Yield the 27 cell keys around and including cell k (3x3x3)."""
    x, y, z = k
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                yield (x + dx, y + dy, z + dz)


def can_place_tangent(center, r_child, grid, cs, eps=1e-6):
    """Check whether a sphere can be placed without overlapping others.

    Touching is allowed, overlapping is not. Two spheres overlap when
        distance < r_child + r_existing - eps

    Params:
        center (Rhino.Geometry.Point3d): Center of the new sphere.
        r_child (float): Radius of the new sphere.
        grid (dict): Spatial hash, cell key -> list of (center, radius).
        cs (float): Cell size of the grid.
        eps (float): Tolerance so touching spheres count as free. Default 1e-6.

    Returns:
        bool: True if the sphere fits.
    """
    k = cell_key(center, cs)

    # 2.2 -- only check spheres in nearby grid cells
    for nk in neighbor_keys(k):
        if nk not in grid:
            continue

        for (c2, r2) in grid[nk]:
            # 2.1 -- overlap rule
            if center.DistanceTo(c2) < (r_child + r2 - eps):
                return False

    return True


def add_to_grid(center, radius, grid, cs):
    """Store (center, radius) in its grid cell for fast lookup later."""
    key = cell_key(center, cs)
    # 2.3 -- store center and radius
    grid.setdefault(key, []).append((center, radius))


def grow_tangent_spheres(
    seed_pt=None,
    seed_radius=5.0,
    iterations=30,
    radius_decay=0.92,
    branch_chance=0.2,
    angle_max=0.8,
    min_radius=0.5,
    seed_dir=None,
    seed=None,
):
    """Grow a branching chain of touching spheres from a seed sphere.

    Every generation, each tip places one child sphere (sometimes two) that
    touches its parent. The child is a bit smaller and points in a slightly
    deflected direction. Children that would overlap an existing sphere are
    retried in another direction; growth stops when nothing fits anymore.

    Params:
        seed_pt (Rhino.Geometry.Point3d): Start point. Default world origin.
        seed_radius (float): Radius of the first sphere. Default 5.0.
        iterations (int): Maximum number of generations. Default 30.
        radius_decay (float): Shrink factor per generation. Default 0.92.
        branch_chance (float): Chance (0-1) that a tip gets a second child.
            Default 0.2.
        angle_max (float): Largest deflection per generation, in radians.
            Default 0.8. Below about 0.6 a second child never fits beside
            its sibling, so the growth does not branch.
        min_radius (float): Stop growing a branch when spheres get smaller
            than this. Default 0.5.
        seed_dir (Rhino.Geometry.Vector3d): Initial direction. None picks a
            random one. Default None.
        seed (int): Random seed; the same seed gives the same result.
            None gives a new result every time. Default None.

    Returns:
        tuple: (spheres, lines, tip_points)
            spheres    -- list of Rhino.Geometry.Sphere
            lines      -- list of Rhino.Geometry.Line, parent to child
            tip_points -- list of Rhino.Geometry.Point3d, the last tips
    """
    if seed_pt is None:
        seed_pt = rg.Point3d(0, 0, 0)
    if seed is not None:
        random.seed(seed)

    # STEP 3 -- initial direction: use seed_dir if given, otherwise random
    if seed_dir:
        # 3.1 -- copy and unitize seed_dir
        d0 = rg.Vector3d(seed_dir)
        d0.Unitize()
    else:
        d0 = random_unit_vector()

    spheres, lines = [], []

    # 4.1 -- cell size for the spatial hash. Two spheres can only collide
    # when their centers are closer than the sum of their radii, which is
    # at most 2 * seed_radius. With cells at least that big, checking the
    # 3x3x3 neighbouring cells is enough to find every possible collision.
    cell_size = max(2.0 * seed_radius, 2.0 * min_radius)

    grid = {}

    # 4.2 -- create the seed sphere and store it in the grid
    spheres.append(rg.Sphere(seed_pt, seed_radius))
    add_to_grid(seed_pt, seed_radius, grid, cell_size)

    # 4.3 -- tips are the active growth states: (point, direction, radius)
    tips = [(seed_pt, d0, seed_radius)]

    for i in range(iterations):

        new_tips = []

        # 4.4 -- grow from each active tip
        for (pt, d, r_parent) in tips:

            # child radius shrinks
            r_child = r_parent * radius_decay
            if r_child < min_radius:
                continue

            # 4.5 -- branching: usually 1 child, sometimes 2
            n_children = 1 + (1 if random.random() < branch_chance else 0)

            for c in range(n_children):

                # 4.6 -- try up to 20 directions to find a free placement
                for t in range(20):

                    # new direction = deflected parent direction
                    d_child = random_deflect(d, angle_max)
                    d_child.Unitize()

                    # 4.7 -- tangency rule:
                    # distance between centers = r_parent + r_child
                    step = r_parent + r_child
                    new_pt = pt + d_child * step

                    # 4.8 -- accept only if nothing overlaps
                    if can_place_tangent(new_pt, r_child, grid, cell_size, eps=1e-4):

                        spheres.append(rg.Sphere(new_pt, r_child))
                        add_to_grid(new_pt, r_child, grid, cell_size)

                        # connection line from parent to child
                        lines.append(rg.Line(pt, new_pt))

                        # the child becomes a new tip
                        new_tips.append((new_pt, d_child, r_child))
                        break  # placed, stop trying

        # 4.9 -- stop early if nothing new could be placed
        if not new_tips:
            break

        tips = new_tips

    # STEP 5 -- output only the tip points
    tip_points = [pt for (pt, d, r) in tips]

    return spheres, lines, tip_points


# ======================================================================
# Hyperbolic crochet surface
# ======================================================================


def create_crochet_hyperbolic_surface(
    base_chain_stitch_count=4,
    first_round_stitch_count=12,
    rounds=4,
    w=1.0,
    h=2.0,
    waves=3,
    spread=0.6,
):
    """Erzeuge eine gehäkelte Blütenform aus Ringen, Stäbchen und einem Mesh.

    Regel 1: Jede Masche erzeugt in Runde ``r`` genau ``r`` neue Maschen.
    Regel 2: Radiales Wachstum ist auf ``h * spread`` begrenzt; Überschuss wird
    als Sinuswelle mit höchstens ``MAX_WAVE * h`` ausgeglichen.
    Regel 3: Die projizierte Stäbchenlänge folgt ``0.75 + 0.25 * cos(waves * angle)``.
    Regel 4: Ab 65 % des Außenradius fällt die Höhe radial um höchstens
    ``0.75 * h``; die Mitte bleibt am tiefsten Punkt.

    Params:
        base_chain_stitch_count (int): Stitches in the starting chain ring.
        first_round_stitch_count (int): Stitches worked into the starting ring.
        rounds (int): Number of hyperbolic rounds. Default 4.
        w (float): Width of one stitch. Default 1.0.
        h (float): Height scale of the shell. Default 2.0.
        waves (int): Number of sinusoidal lobes. Default 3.
        spread (float): Radial expansion scale from 0 to 1.5.
            Default 0.6.

    Returns:
        tuple: (counts, points, rings, edges, mesh), with stitch counts, points,
            polyline rings, straight connector curves, and the surface mesh.
    """
    MAX_WAVE = 0.3
    MAX_WAVE_COUNT_DIVISOR = 4
    BISECTION_ITERATIONS = 40
    MIN_PROJECTED_LENGTH = 1e-12
    PETAL_BASE_LENGTH = 0.75
    PETAL_LENGTH_VARIATION = 0.25
    TURNING_RADIUS_FRACTION = 0.65
    MAX_DROP_IN_H = 0.75

    if base_chain_stitch_count < 3:
        raise ValueError("base_chain_stitch_count must be at least 3.")
    if first_round_stitch_count < 3:
        raise ValueError("first_round_stitch_count must be at least 3.")
    if rounds < 0:
        raise ValueError("rounds must be non-negative.")
    if waves < 1:
        raise ValueError("waves must be at least 1.")
    if not math.isfinite(w) or w <= 0:
        raise ValueError("w must be a finite number greater than 0.")
    if not math.isfinite(h) or h <= 0:
        raise ValueError("h must be a finite number greater than 0.")
    if not math.isfinite(spread) or not 0 <= spread <= 1.5:
        raise ValueError(
            "spread must be a finite number from 0 to 1.5."
        )

    def ring_points(count, radius, z, amplitude, wave_count):
        points = []
        for i in range(count):
            angle = 2 * math.pi * i / count
            points.append(
                rg.Point3d(
                    radius * math.cos(angle),
                    radius * math.sin(angle),
                    z + amplitude * math.sin(wave_count * angle),
                )
            )
        return points

    def ring_length(points):
        return sum(
            points[i].DistanceTo(points[(i + 1) % len(points)])
            for i in range(len(points))
        )

    def solve_amplitude(count, radius, z, wave_count, target):
        low, high = 0.0, target
        for _ in range(BISECTION_ITERATIONS):
            middle = (low + high) / 2.0
            if ring_length(
                ring_points(count, radius, z, middle, wave_count)
            ) < target:
                low = middle
            else:
                high = middle
        return (low + high) / 2.0

    # Regel 1: Jede Masche erzeugt in Runde r genau r neue Maschen.
    layers = [[None] * base_chain_stitch_count]
    first_round = [
        i * base_chain_stitch_count // first_round_stitch_count
        for i in range(first_round_stitch_count)
    ]
    layers.append(first_round)

    current_stitch_count = first_round_stitch_count
    for round_number in range(1, rounds + 1):
        new_round = []
        for stitch in range(current_stitch_count):
            new_round.extend([stitch] * round_number)
        layers.append(new_round)
        current_stitch_count *= round_number

    counts = [len(layer) for layer in layers]
    previous_radius = counts[0] * w / (2 * math.pi)
    rows = [ring_points(counts[0], previous_radius, 0.0, 0.0, 1)]

    # Regel 2: Radialwachstum begrenzen und überschüssige Ringlänge wellen.
    for layer, count in enumerate(counts[1:], start=1):
        target = count * w
        flat_radius = target / (2 * math.pi)
        radial_change = flat_radius - previous_radius
        wave_count = min(
            count // MAX_WAVE_COUNT_DIVISOR, waves * layer
        )

        if radial_change <= h * spread:
            radius = flat_radius
            amplitude = 0.0
        else:
            radius = previous_radius + h * spread
            excess_amplitude = solve_amplitude(
                count, radius, 0.0, wave_count, target
            )
            amplitude = min(excess_amplitude, MAX_WAVE * h)
        rows.append(ring_points(count, radius, 0.0, amplitude, wave_count))
        previous_radius = radius

    # Regel 3: Die Blattlänge folgt einem Cosinus.
    for layer in range(1, len(rows)):
        lower, upper = rows[layer - 1], rows[layer]
        upper_count = len(upper)
        for index, parent in enumerate(layers[layer]):
            start, end = lower[parent], upper[index]
            clockwise_index = (upper_count - index) % upper_count
            angle = 2 * math.pi * clockwise_index / upper_count
            target_length = (
                PETAL_BASE_LENGTH
                + PETAL_LENGTH_VARIATION * math.cos(waves * angle)
            )
            dx = end.X - start.X
            dy = end.Y - start.Y
            projected_length = math.sqrt(dx * dx + dy * dy)
            if projected_length <= MIN_PROJECTED_LENGTH:
                raise ValueError(
                    "Cannot set connector length for coincident stitches."
                )
            scale = target_length / projected_length
            end = rg.Point3d(
                start.X + (end.X - start.X) * scale,
                start.Y + (end.Y - start.Y) * scale,
                end.Z,
            )
            upper[index] = end

    # Regel 4: Radialer Abstand steuert den begrenzten Abfall.
    max_radius = max(
        math.sqrt(point.X * point.X + point.Y * point.Y)
        for row in rows
        for point in row
    )
    turning_radius = max_radius * TURNING_RADIUS_FRACTION
    fall_span = max_radius - turning_radius
    for row in rows[1:]:
        for point in row:
            radial_distance = math.sqrt(point.X * point.X + point.Y * point.Y)
            radial_rise = min(radial_distance / turning_radius, 1.0)
            radial_fall = (
                max(0.0, radial_distance - turning_radius)
                / fall_span
                * MAX_DROP_IN_H
            )
            point.Z += h * (MAX_WAVE + radial_rise - radial_fall)

    points = []
    rings = []
    edges = []
    mesh = rg.Mesh()
    offsets = []
    for row in rows:
        offsets.append(len(points))
        points.extend(row)
        for point in row:
            mesh.Vertices.Add(point)
        rings.append(rg.PolylineCurve(row + [row[0]]))

    for layer in range(1, len(rows)):
        lower, upper = rows[layer - 1], rows[layer]
        parents = layers[layer]
        lower_offset, upper_offset = offsets[layer - 1], offsets[layer]
        upper_count = len(upper)
        for index in range(upper_count):
            parent = parents[index]
            edges.append(rg.LineCurve(lower[parent], upper[index]))

            next_index = (index + 1) % upper_count
            next_parent = parents[next_index]
            if parent == next_parent:
                mesh.Faces.AddFace(
                    lower_offset + parent,
                    upper_offset + next_index,
                    upper_offset + index,
                )
            else:
                mesh.Faces.AddFace(
                    lower_offset + parent,
                    lower_offset + next_parent,
                    upper_offset + next_index,
                    upper_offset + index,
                )

    mesh.Normals.ComputeNormals()
    return counts, points, rings, edges, mesh


# ======================================================================
# Algorithmic floor pattern
# ======================================================================


def rotated_square_floor(
    n,
    size,
    step,
    mode,
    reference_point=None,
    circle_diameter=None,
):
    """Create a square grid of tiles with position-driven rotated squares.

    The square corners lie on the four edges of each tile. Its orientation
    repeats every 90 degrees, so 0 and 90 degrees both fill the tile.

    Params:
        n (int): Number of tiles on each side of the grid. At least 1.
        size (float): Edge length of each tile. Greater than 0.
        step (float): Angle increment in degrees.
        mode (int): Angle rule: 1 diagonal waves, 2 distance rings from the
            grid center, or 3 distance rings from ``reference_point``.
        reference_point (Rhino.Geometry.Point3d): Attractor for mode 3.
            Defaults to the world origin when None.
        circle_diameter (float): Requested circle diameter in model units.
            Defaults to the largest diameter that fits each qualifying square.
            Larger values are clamped to the square's side length.

    Returns:
        tuple: (tiles, squares, angles, tile_edges, circle_rings), containing
            free-area Breps, inset-square Breps, rotation angles, tile outlines,
            and annular Breps for squares covering at least 80% of a tile.
    """
    def integer_input(name, value, minimum, maximum=None):
        try:
            integer = int(value)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError("{} must be an integer.".format(name)) from error
        if (
            isinstance(value, bool)
            or integer != value
            or integer < minimum
            or (maximum is not None and integer > maximum)
        ):
            if maximum is None:
                requirement = "at least {}".format(minimum)
            else:
                requirement = "between {} and {}".format(minimum, maximum)
            raise ValueError("{} must be an integer {}.".format(name, requirement))
        return integer

    n = integer_input("n", n, 1)
    mode = integer_input("mode", mode, 1, 3)

    try:
        size = float(size)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("size must be a finite number greater than 0.") from error
    if not math.isfinite(size) or size <= 0:
        raise ValueError("size must be a finite number greater than 0.")

    if circle_diameter is not None:
        try:
            circle_diameter = float(circle_diameter)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError(
                "circle_diameter must be a finite number greater than or equal to 0."
            ) from error
        if not math.isfinite(circle_diameter) or circle_diameter < 0:
            raise ValueError(
                "circle_diameter must be a finite number greater than or equal to 0."
            )

    try:
        step = float(step)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("step must be a finite number.") from error
    if not math.isfinite(step):
        raise ValueError("step must be a finite number.")

    if reference_point is None:
        reference_point = rg.Point3d(0, 0, 0)
    if not isinstance(reference_point, rg.Point3d):
        raise ValueError(
            "reference_point must be a Rhino.Geometry.Point3d or None."
        )
    if not all(
        math.isfinite(coordinate)
        for coordinate in (
            reference_point.X,
            reference_point.Y,
            reference_point.Z,
        )
    ):
        raise ValueError("reference_point coordinates must be finite numbers.")

    CIRCLE_AREA_THRESHOLD = 0.8
    AREA_COMPARISON_TOLERANCE = 1e-12
    RING_THICKNESS_RATIO = 0.05

    tiles = []
    squares = []
    angles = []
    tile_edges = []
    circle_rings = []
    grid_center = rg.Point3d(n * size / 2.0, n * size / 2.0, 0.0)

    for i in range(n):
        for j in range(n):
            x = i * size
            y = j * size
            tile_center = rg.Point3d(x + size / 2.0, y + size / 2.0, 0.0)

            if mode == 1:
                angle = (i + j) * step
            elif mode == 2:
                angle = tile_center.DistanceTo(grid_center) / size * step
            else:
                angle = tile_center.DistanceTo(reference_point) / size * step

            angle %= 90.0
            tangent = math.tan(math.radians(angle))
            inset = size * tangent / (1.0 + tangent)
            square_corners = [
                rg.Point3d(x + inset, y, 0.0),
                rg.Point3d(x + size, y + inset, 0.0),
                rg.Point3d(x + size - inset, y + size, 0.0),
                rg.Point3d(x, y + size - inset, 0.0),
            ]
            square_area = (size - inset) ** 2 + inset ** 2
            coverage_ratio = square_area / (size * size)
            if (
                coverage_ratio + AREA_COMPARISON_TOLERANCE
                >= CIRCLE_AREA_THRESHOLD
            ):
                max_circle_diameter = math.sqrt(square_area)
                actual_diameter = (
                    max_circle_diameter
                    if circle_diameter is None
                    else min(circle_diameter, max_circle_diameter)
                )
                if actual_diameter > 0:
                    square_width = math.sqrt(square_area)
                    ring_thickness = RING_THICKNESS_RATIO * square_width
                    outer_radius = actual_diameter / 2.0
                    inner_radius = outer_radius - ring_thickness
                    if inner_radius <= 0:
                        raise ValueError(
                            "circle_diameter must exceed twice the ring "
                            "thickness (5% of the square's side length)."
                        )
                    outer_curve = rg.Circle(
                        tile_center, outer_radius
                    ).ToNurbsCurve()
                    inner_curve = rg.Circle(
                        tile_center, inner_radius
                    ).ToNurbsCurve()
                    if outer_curve is None or inner_curve is None:
                        raise RuntimeError(
                            "Could not create circle boundaries at tile "
                            "({}, {}).".format(i, j)
                        )
                    ring_breps = rg.Brep.CreatePlanarBreps(
                        [outer_curve, inner_curve]
                    )
                    if not ring_breps:
                        raise ValueError(
                            "Could not create a planar circle ring at tile "
                            "({}, {}).".format(i, j)
                        )
                    circle_rings.append(ring_breps[0])
            tile_corners = [
                rg.Point3d(x, y, 0.0),
                rg.Point3d(x + size, y, 0.0),
                rg.Point3d(x + size, y + size, 0.0),
                rg.Point3d(x, y + size, 0.0),
            ]
            tile_edges.append(
                rg.PolylineCurve(tile_corners + [tile_corners[0]])
            )
            tile_corner_areas = [
                (tile_corners[1], square_corners[1], square_corners[0]),
                (tile_corners[2], square_corners[2], square_corners[1]),
                (tile_corners[3], square_corners[3], square_corners[2]),
                (tile_corners[0], square_corners[0], square_corners[3]),
            ]
            for corner_index, triangle in enumerate(tile_corner_areas):
                a, b, c = triangle
                area = abs(
                    (b.X - a.X) * (c.Y - a.Y)
                    - (b.Y - a.Y) * (c.X - a.X)
                ) / 2.0
                if area <= size * size * 1e-12:
                    continue
                tile_curve = rg.PolylineCurve(
                    list(triangle) + [triangle[0]]
                )
                tile_breps = rg.Brep.CreatePlanarBreps(tile_curve)
                if not tile_breps:
                    raise ValueError(
                        "Could not create a planar free-area Brep at tile "
                        "({}, {}), corner {}.".format(i, j, corner_index)
                    )
                tiles.append(tile_breps[0])

            square_curve = rg.PolylineCurve(
                square_corners + [square_corners[0]]
            )
            planar_breps = rg.Brep.CreatePlanarBreps(square_curve)
            if not planar_breps:
                raise ValueError(
                    "Could not create a planar square Brep at tile ({}, {})."
                    .format(i, j)
                )
            squares.append(planar_breps[0])
            angles.append(angle)

    return tiles, squares, angles, tile_edges, circle_rings
