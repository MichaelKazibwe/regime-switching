"""Build static vector math offline using the golden generator's Bézier conversion."""

import json
from pathlib import Path
import numpy as np
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties


def vector(formula):
    path = TextPath(
        (0, 0),
        "$" + formula + "$",
        size=15,
        prop=FontProperties(family="DejaVu Serif"),
        usetex=False,
    )
    bounds = path.get_extents()
    scale = min(1, 30 / bounds.height)
    last = np.zeros(2)
    points = []
    for coords, code in path.iter_segments(curves=True):
        if code == 79:
            points.append(["Z"])
            continue
        v = (coords.reshape(-1, 2) - [bounds.x0, bounds.y1]) * [scale, -scale]
        if code == 3:
            q, end = v
            v = np.array([last + 2 / 3 * (q - last), end + 2 / 3 * (q - end), end])
        last = v[-1]
        points.append(
            [{1: "M", 2: "L", 3: "C", 4: "C"}[code], *v.flatten().round(3).tolist()]
        )
    return points


if __name__ == "__main__":
    formulas = [
        r"R_{\mathrm{ann}}=\left(\prod_{t=1}^{T}(1+r_t)\right)^{252/T}-1",
        r"\sigma_{\mathrm{ann}}=\sqrt{252}\ s(r)",
        r"DD_t=\dfrac{V_t}{\max_{0\leq j\leq t}V_j}-1",
        r"RC_i=\dfrac{w_i(\Sigma w)_i}{w^\top\Sigma w}",
        r"BS=\dfrac{1}{N}\sum_{i=1}^{N}\sum_{k=1}^{4}(p_{ik}-y_{ik})^2",
        r"S=\sqrt{252}\ \dfrac{\bar{r}}{s(r)}",
    ]
    Path("pilot/publication-math.json").write_text(
        json.dumps(list(map(vector, formulas)), separators=(",", ":")) + "\n"
    )
