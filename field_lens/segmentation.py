"""Two deterministic, single-leaf segmentation baselines on small RGB grids."""

from collections import Counter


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
            x, y = index % width, index // width
            for nx, ny in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
                if 0 <= nx < width and 0 <= ny < height:
                    neighbor = ny * width + nx
                    if flags[neighbor]:
                        flags[neighbor] = 0
                        region.append(neighbor)
        if len(region) > len(largest):
            largest = region
    mask = [[0] * width for _ in range(height)]
    for index in largest:
        mask[index // width][index % width] = 1
    return mask


def segment(rgb: bytes, width: int, height: int) -> dict[str, list[list[int]]]:
    """Predict masks using only packed RGB bytes from one image at pilot resolution."""
    if not (1 <= width <= 256 and 1 <= height <= 256):
        raise ValueError("image dimensions must be between 1 and 256")
    if len(rgb) != width * height * 3:
        raise ValueError("RGB byte count must match the grid dimensions")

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

    return {"colour": _largest_region(green, width, height),
            "grayscale": _largest_region(gray, width, height)}
