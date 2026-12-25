# This file holds map distance and line helpers.

import math


EARTH_RADIUS_KM = 6371


# Haversine distance between two points on the earth.
# time: O(1)
def distance_km(lat_a, lng_a, lat_b, lng_b):
    lat_gap = math.radians(lat_b - lat_a)
    lng_gap = math.radians(lng_b - lng_a)
    value = (
        math.sin(lat_gap / 2) ** 2
        + math.cos(math.radians(lat_a))
        * math.cos(math.radians(lat_b))
        * math.sin(lng_gap / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1, value)))


# time: O(1)
def _distance_to_line(point, start, end):
    x_gap = end[0] - start[0]
    y_gap = end[1] - start[1]
    length = math.hypot(x_gap, y_gap)
    if length == 0:
        return math.hypot(point[0] - start[0], point[1] - start[1])
    return abs(
        x_gap * (start[1] - point[1]) - (start[0] - point[0]) * y_gap
    ) / length


# Douglas-Peucker: keep the point furthest from the line, then repeat on
# both halves. A list of ranges replaces recursion on very long lines.
# time: O(n log n) average, O(n^2) worst case
def simplify_line(points, tolerance):
    if len(points) < 3:
        return list(points)
    keep = [False] * len(points)
    keep[0] = True
    keep[-1] = True
    ranges = [(0, len(points) - 1)]
    while ranges:
        start, end = ranges.pop()
        furthest = 0
        furthest_index = None
        for index in range(start + 1, end):
            gap = _distance_to_line(points[index], points[start], points[end])
            if gap > furthest:
                furthest = gap
                furthest_index = index
        if furthest_index is not None and furthest > tolerance:
            keep[furthest_index] = True
            ranges.append((start, furthest_index))
            ranges.append((furthest_index, end))
    return [point for index, point in enumerate(points) if keep[index]]
