"""Generate the original environment grain and its still fallback."""

from pathlib import Path

import numpy as np
from PIL import Image

SIZE = 256
FRAME_COUNT = 5
FRAME_MS = 40
TONES = np.arange(8, 15, dtype=np.uint8)
PALETTE = [int(tone) for tone in TONES for _ in range(3)]


def main() -> None:
    output = Path(__file__).resolve().parents[1] / "public" / "environment"
    output.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1210)
    # Match the approved 11 + round(3 * (U + V - 1)) grain distribution.
    weights = np.array([1, 8, 16, 22, 16, 8, 1])
    counts = np.rint(SIZE**2 * weights / weights.sum()).astype(int)
    counts[3] += SIZE**2 - counts.sum()
    samples = np.repeat(np.arange(len(TONES), dtype=np.uint8), counts)

    frames = []
    for _ in range(FRAME_COUNT):
        indices = rng.permutation(samples).reshape(SIZE, SIZE)
        frame = Image.fromarray(indices)
        frame.putpalette(PALETTE)
        frames.append(frame)

    frames[0].convert("L").save(output / "grain.png", optimize=True)
    frames[0].save(
        output / "grain.gif",
        save_all=True,
        append_images=frames[1:],
        duration=FRAME_MS,
        loop=0,
        disposal=1,
        optimize=False,
    )


if __name__ == "__main__":
    main()
