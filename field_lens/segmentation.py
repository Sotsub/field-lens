"""Deterministic segmentation methods for small RGB grids."""

from collections import Counter
from heapq import heappop, heappush


def _neighbors(index, width, height):
    x, y = index % width, index // width
    for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
        if 0 <= nx < width and 0 <= ny < height:
            yield ny * width + nx


def _otsu_threshold(values):
    """Choose the lowest cut maximizing between-group variance."""
    histogram = Counter(values)
    total = len(values)
    total_sum = sum(values)
    count = subtotal = 0
    best_score = -1
    threshold = None
    for value in sorted(histogram):
        count += histogram[value]
        subtotal += value * histogram[value]
        if count == total:
            break
        score = (subtotal * total - total_sum * count) ** 2 / (count * (total - count))
        if score > best_score:
            best_score = score
            threshold = value
    return threshold


def _largest_region(flags, width, height):
    """Consume a flat binary grid, returning the largest four-connected region."""
    largest = []
    for start, foreground in enumerate(flags):
        if not foreground:
            continue
        flags[start] = 0
        region = [start]
        for index in region:
            for neighbor in _neighbors(index, width, height):
                if flags[neighbor]:
                    flags[neighbor] = 0
                    region.append(neighbor)
        if len(region) > len(largest):
            largest = region
    mask = [[0] * width for _ in range(height)]
    for index in largest:
        mask[index // width][index % width] = 1
    return mask


def _central_seed(green, width, height):
    """Pick the closest interior pixel, breaking equal distances in scan order."""
    centre_x, centre_y = (width - 1) / 2, (height - 1) / 2

    # Require a green interior so that a single noisy pixel cannot seed a leaf.
    seed = None
    nearest = float("inf")
    for index, eligible in enumerate(green):
        if not eligible:
            continue
        x, y = index % width, index // width
        distance = (x - centre_x) ** 2 + (y - centre_y) ** 2
        if distance >= nearest:
            continue
        if sum(green[n] for n in _neighbors(index, width, height)) == 4:
            seed = index
            nearest = distance
    return seed


def _grow_leaf(rgb, green, width, height, point=None):
    """Grow a central green seed along low-cost, four-connected RGB paths."""
    mask = [[0] * width for _ in range(height)]
    if point is None:
        seed = _central_seed(green, width, height)
    else:
        x, y = point
        if type(x) is not int or type(y) is not int or not (0 <= x < width and 0 <= y < height):
            raise ValueError("point must be an integer pixel inside the image")
        seed = y * width + x
        if not green[seed]:
            return mask
    if seed is None:
        return mask

    # Dijkstra's algorithm. A 32-level jump in any channel doubles step cost.
    budget = 0.50 * min(width, height)
    costs = [float("inf")] * len(green)
    costs[seed] = 0
    queue = [(0, seed)]
    while queue:
        cost, index = heappop(queue)
        if cost > costs[index]:
            continue
        mask[index // width][index % width] = 1
        for neighbor in _neighbors(index, width, height):
            if not green[neighbor] or costs[neighbor] <= cost + 1:
                continue
            jump = max(abs(rgb[3 * index + c] - rgb[3 * neighbor + c]) for c in range(3))
            candidate = cost + 1 + (jump / 32) ** 2
            if candidate <= budget and candidate < costs[neighbor]:
                costs[neighbor] = candidate
                heappush(queue, (candidate, neighbor))
    return mask


def segment(
    rgb: bytes, width: int, height: int, *, include_growth: bool = False, point=None
) -> dict[str, list[list[int]]]:
    """Predict masks using only packed RGB bytes from one image at pilot resolution."""
    if not (1 <= width <= 256 and 1 <= height <= 256):
        raise ValueError("image dimensions must be between 1 and 256")
    if len(rgb) != width * height * 3:
        raise ValueError("RGB byte count must match the grid dimensions")
    if point is not None and not include_growth:
        raise ValueError("point requires region growth")

    green = bytearray()
    luma = bytearray()
    for i in range(0, len(rgb), 3):
        r, g, b = rgb[i:i + 3]
        green.append(2 * g - r - b > 20)
        luma.append((299 * r + 587 * g + 114 * b + 500) // 1000)

    gray = bytearray(len(luma))
    threshold = _otsu_threshold(luma)
    if threshold is not None:
        border = [v for i, v in enumerate(luma)
                  if i % width in (0, width-1) or i // width in (0, height-1)]
        background_is_bright = 2 * sum(v > threshold for v in border) >= len(border)
        gray = bytearray((v > threshold) != background_is_bright for v in luma)

    # The component search consumes its input. Keep the original green grid for growth.
    masks = {
        "colour": _largest_region(green.copy() if include_growth else green, width, height),
        "grayscale": _largest_region(gray, width, height),
    }
    if include_growth:
        masks["growth"] = _grow_leaf(rgb, green, width, height, point)
    return masks
