#!/usr/bin/env python3
"""Plot the Mandel consolidation fields on the exaggerated current configuration.

Every pane is rendered on the displacement-exaggerated current configuration so
that the finite-deformation poroelastic coupling is legible in a layer whose
thickness is one tenth of its length.  All panes in a figure share one colour
scale and one colour bar, and the pane geometry and figure sizes match the
companion finite-strain Biot paper.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LogNorm, Normalize
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon, Rectangle


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "validation/results/mandel_implicit_biot/field_snapshots" / "large_fine"
DEFAULT_OUTPUT = ROOT / "validation/reports/figures/mandel_implicit_biot/deformed_snapshots"
DEFAULT_DOCS = ROOT / "docs/assets/mandel_implicit_biot"

WIDTH = 1.0
HEIGHT = 0.1
ORDINATE = HEIGHT / 2.0

# The exaggeration is chosen so that the lateral expansion of the drained edge
# spans this fraction of the layer length; the same factor then applies to the
# vertical compression, so both components of the coupling stay visible.
EXAGGERATION_OF_LENGTH = 0.10

# Companion-paper figure geometry.
FIELD_FIGSIZE = (6.35, 3.56)
FIELD_BOX_ASPECT = 0.38

COMPANION_RCPARAMS = {
    "pgf.texsystem": "lualatex",
    "pgf.rcfonts": False,
    "font.family": "serif",
    "font.size": 9.0,
    "axes.labelsize": 9.0,
    "axes.titlesize": 9.0,
    "axes.linewidth": 0.8,
    "xtick.labelsize": 8.0,
    "ytick.labelsize": 8.0,
    "legend.fontsize": 8.0,
    "lines.linewidth": 1.2,
    "figure.dpi": 180,
}

# Reference solid Biot coefficient of the undeformed state, used to normalize the
# coupling pane.  It follows from the input constitutive data of the tracked deck.
BIOT_COEFFICIENT_REFERENCE = 1.0 - 1.0e9 / 2.5e9

# A shared logarithmic scale spans the whole pressure decay, which is more than two
# decades across the snapshot window; the drained boundary holds the field at
# exactly zero, so the scale floor is this fraction of the figure peak and the few
# values below it take the lowest colour.
LOG_SCALE_FLOOR_FRACTION = 1.0e-6


@dataclass(frozen=True)
class Panel:
    """One field figure: shared scale, shared colour bar, six current-configuration panes."""

    stem: str
    field: str
    per: str
    label: str
    unit_scale: float = 1.0
    scale: str = "linear"
    reference: float | None = None


# Pressure decays by a factor of 113 across the snapshot window, so a shared
# linear scale would render the last panes indistinguishable from the drained
# boundary; a shared logarithmic scale keeps every pane legible while remaining
# one scale for the figure.  The two solid-state panes vary by a few per cent and
# use a shared linear scale.
PANELS = (
    Panel(
        "mandel_deformed_pressure_contours",
        "pressure",
        "node",
        "Water pressure, $p$ [MPa] (logarithmic scale)",
        1.0e-6,
        "log",
    ),
    Panel(
        "mandel_deformed_biot_contours",
        "biot_coefficient",
        "element",
        r"Solid Biot coefficient, $B/B_{0}$",
        reference=BIOT_COEFFICIENT_REFERENCE,
    ),
    Panel(
        "mandel_deformed_density_contours",
        "intrinsic_density_ratio",
        "element",
        r"Intrinsic solid density, $\rho_{s}/\rho_{s0}$",
    ),
)


def make_norm(scale: str, limits: tuple[float, float]) -> Normalize:
    if scale == "log":
        if limits[0] <= 0.0 or limits[0] == limits[1]:
            raise SystemExit(f"log scaling needs a positive, non-degenerate range: {limits}")
        return LogNorm(vmin=limits[0], vmax=limits[1])
    if scale == "linear":
        return Normalize(vmin=limits[0], vmax=limits[1])
    raise SystemExit(f"unsupported shared scale: {scale}")


def shared_limits(scale: str, values: list[float]) -> tuple[float, float]:
    lowest = min(values)
    highest = max(values)
    if scale == "log":
        positive = [value for value in values if value > 0.0]
        positive_lowest = min(positive) if positive else highest
        lowest = max(lowest if lowest > 0.0 else positive_lowest, highest * LOG_SCALE_FLOOR_FRACTION)
    return (lowest, highest)


def read_rows(path: Path) -> list[dict[str, float]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return [
            {name: float(value) for name, value in row.items()} for row in csv.DictReader(stream)
        ]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_field_data(data: Path) -> dict[str, object]:
    provenance_path = data / "provenance.json"
    if not provenance_path.is_file():
        provenance_path = data.parent / "provenance.json"
    if not provenance_path.is_file():
        raise SystemExit(
            f"missing provenance under {data}; run "
            "validation/scripts/run_mandel_field_snapshots.py first"
        )
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))

    nodes = {
        row["node"]: {"x": row["x"], "y": row["y"]} for row in read_rows(data / "mesh_nodes.csv")
    }
    connectivity = {
        row["element"]: [int(row[f"node{corner}"]) for corner in range(len(row) - 1)]
        for row in read_rows(data / "mesh_elements.csv")
    }

    nodal: dict[float, dict[int, dict[str, float]]] = {}
    for row in read_rows(data / "nodal_fields.csv"):
        nodal.setdefault(row["time"], {})[int(row["node"])] = {
            "ux": row["ux"],
            "uy": row["uy"],
            "pressure": row["pressure"],
        }

    element: dict[float, dict[int, dict[str, float]]] = {}
    element_path = data / "element_fields.csv"
    if element_path.is_file():
        for row in read_rows(element_path):
            element.setdefault(row["time"], {})[int(row["element"])] = {
                name: value
                for name, value in row.items()
                if name not in ("time", "element")
            }

    snapshot_times = tuple(sorted(nodal))
    if not snapshot_times:
        raise SystemExit(f"no snapshot times found under {data}")

    return {
        "provenance": provenance,
        "data_directory": str(data),
        "nodal_fields_sha256": sha256(data / "nodal_fields.csv"),
        "nodes": nodes,
        "connectivity": connectivity,
        "nodal": nodal,
        "element": element,
        "snapshot_times": snapshot_times,
    }


def exaggeration_scale(data: dict[str, object], times: tuple[float, ...]) -> float:
    peak = max(abs(record["ux"]) for time in times for record in data["nodal"][time].values())
    if peak <= 0.0:
        raise SystemExit("the extracted displacement field is identically zero")
    return EXAGGERATION_OF_LENGTH * WIDTH / peak


def element_polygons(nodes, connectivity, displacement, scale):
    """Corner-node polygon of every element on the exaggerated current configuration."""
    return [
        [
            (
                nodes[node]["x"] + scale * displacement[node]["ux"],
                nodes[node]["y"] + scale * displacement[node]["uy"],
            )
            for node in connectivity[element][:4]
        ]
        for element in sorted(connectivity)
    ]


def panel_values(data: dict[str, object], panel: Panel, time: float) -> list[float]:
    """One value per element, aligned with ``sorted(connectivity)``.

    Nodal fields are averaged over the four corner nodes of each element, matching
    the linear interpolation the contour pane displays.  Element fields are taken
    directly from the quadrature average the material records.
    """
    connectivity = data["connectivity"]
    if panel.per == "element":
        records = data["element"][time]
        values = [records[element][panel.field] for element in sorted(connectivity)]
    elif panel.per == "node":
        nodal = data["nodal"][time]
        values = [
            sum(nodal[node][panel.field] for node in connectivity[element][:4]) / 4.0
            for element in sorted(connectivity)
        ]
    else:
        raise SystemExit(f"unsupported field location: {panel.per}")
    if panel.reference is not None:
        values = [value / panel.reference for value in values]
    return [value * panel.unit_scale for value in values]


def perimeter_nodes(nodes) -> list[int]:
    """Ordered node loop around the quarter-domain perimeter."""
    tolerance = 1.0e-9
    x_max = max(nodes[node]["x"] for node in nodes)
    y_max = max(nodes[node]["y"] for node in nodes)
    segments = (
        sorted((n for n in nodes if abs(nodes[n]["y"]) < tolerance), key=lambda n: nodes[n]["x"]),
        sorted(
            (n for n in nodes if abs(nodes[n]["x"] - x_max) < tolerance),
            key=lambda n: nodes[n]["y"],
        ),
        sorted(
            (n for n in nodes if abs(nodes[n]["y"] - y_max) < tolerance), key=lambda n: -nodes[n]["x"]
        ),
        sorted((n for n in nodes if abs(nodes[n]["x"]) < tolerance), key=lambda n: -nodes[n]["y"]),
    )
    loop: list[int] = []
    for segment in segments:
        for node in segment:
            if not loop or loop[-1] != node:
                loop.append(node)
    loop.append(loop[0])
    return loop


def draw_field_panels(
    data: dict[str, object],
    panel: Panel,
    output_stem: Path,
    times: tuple[float, ...],
) -> dict[str, object]:
    plt.rcParams.update(COMPANION_RCPARAMS)
    scale = exaggeration_scale(data, times)
    loop = perimeter_nodes(data["nodes"])

    figure = plt.figure(figsize=FIELD_FIGSIZE, constrained_layout=True)
    grid = figure.add_gridspec(2, 4, width_ratios=(1.0, 1.0, 1.0, 0.07))
    axes = [figure.add_subplot(grid[row, column]) for row in range(2) for column in range(3)]
    colorbar_axis = figure.add_subplot(grid[:, 3])

    panels = []
    for axis, time in zip(axes, times):
        displacement = data["nodal"][time]
        panels.append(
            (
                axis,
                time,
                element_polygons(data["nodes"], data["connectivity"], displacement, scale),
                panel_values(data, panel, time),
            )
        )

    limits = shared_limits(panel.scale, [value for _, _, _, values in panels for value in values])
    normalization = make_norm(panel.scale, limits)
    color_map = plt.get_cmap("viridis").copy()
    # The drained boundary holds the pressure at exactly zero, which a logarithmic
    # normalization leaves unmapped; those values take the lowest colour of the
    # shared scale.
    color_map.set_bad(color_map(0.0))

    # Axis limits cover both the undeformed domain and the deformed envelope of every
    # pane, so no pane clips the exaggerated current configuration.
    deformed_x = [0.0, WIDTH]
    deformed_y = [0.0, HEIGHT]
    for _, _, polygons, _ in panels:
        for polygon in polygons:
            deformed_x.extend(point[0] for point in polygon)
            deformed_y.extend(point[1] for point in polygon)
    x_pad = 0.02 * (max(deformed_x) - min(deformed_x))
    y_pad = 0.05 * (max(deformed_y) - min(deformed_y))
    x_limits = (min(deformed_x) - x_pad, max(deformed_x) + x_pad)
    y_limits = (min(deformed_y) - y_pad, max(deformed_y) + y_pad)

    for axis, time, polygons, values in panels:
        for polygon, value in zip(polygons, values):
            axis.add_patch(
                Polygon(
                    polygon,
                    closed=True,
                    facecolor=color_map(normalization(value)),
                    edgecolor="none",
                    linewidth=0.0,
                    antialiased=False,
                )
            )
        axis.add_patch(
            Rectangle(
                (0.0, 0.0),
                WIDTH,
                HEIGHT,
                fill=False,
                edgecolor="0.4",
                linewidth=0.5,
                linestyle=(0.0, (2.0, 2.0)),
                zorder=4,
            )
        )
        displacement = data["nodal"][time]
        axis.plot(
            [data["nodes"][node]["x"] + scale * displacement[node]["ux"] for node in loop],
            [data["nodes"][node]["y"] + scale * displacement[node]["uy"] for node in loop],
            color="0.15",
            linewidth=0.6,
            zorder=5,
        )
        axis.set_xlim(*x_limits)
        axis.set_ylim(*y_limits)
        axis.set_box_aspect(FIELD_BOX_ASPECT)
        axis.set_xticks((0.0, 0.5, 1.0))
        axis.set_yticks((0.0, 0.05, 0.1))
        axis.tick_params(length=2.0, width=0.6)
        axis.set_title(fr"$t={time:g}$ s", fontsize=8.5, pad=3.0)

    figure.legend(
        handles=(
            Line2D(
                [0],
                [0],
                color="0.4",
                linewidth=0.5,
                linestyle=(0.0, (2.0, 2.0)),
                label="undeformed domain",
            ),
            Line2D([0], [0], color="0.15", linewidth=0.6, label="current configuration"),
        ),
        loc="outside upper center",
        ncols=2,
        frameon=False,
        borderaxespad=0.0,
    )

    colorbar = figure.colorbar(ScalarMappable(normalization, cmap=color_map), cax=colorbar_axis)
    # The continuous bar exceeds Colorbar.n_rasterize, so the PGF backend would
    # emit a sidecar image referenced by \includegraphics and the paper build
    # would need that extra file next to main.tex. Keep the bar vector instead.
    colorbar.solids.set_rasterized(False)
    colorbar.set_label(panel.label, fontsize=8.5)
    colorbar_axis.tick_params(length=2.0, width=0.6)
    colorbar_axis.yaxis.set_label_position("right")

    figure.supxlabel(
        f"current coordinate, $x$ [m]   "
        f"(displacements exaggerated $\\times${scale:,.1f})",
        fontsize=8.0,
    )
    figure.supylabel("current coordinate, $y$ [m]", fontsize=8.0)
    save_figure(figure, output_stem)
    plt.close(figure)
    return {
        "figure": output_stem.name,
        "field": panel.field,
        "field_location": panel.per,
        "reference": panel.reference,
        "unit_scale": panel.unit_scale,
        "exaggeration": scale,
        "color_limits": list(limits),
        "color_scale": panel.scale,
        "snapshot_times": list(times),
    }


def save_figure(figure, stem: Path) -> None:
    stem.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".pdf", ".pgf", ".png", ".svg"):
        target = stem.with_suffix(suffix)
        options = (
            {} if suffix == ".pgf" else {"metadata": {"Creator": "plot_mandel_field_figures.py"}}
        )
        figure.savefig(target, **options)
        print(target.relative_to(ROOT))
    for suffix in (".png", ".svg"):
        target = (DEFAULT_DOCS / stem.name).with_suffix(suffix)
        target.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(target, metadata={"Creator": "plot_mandel_field_figures.py"})
        print(target.relative_to(ROOT))
    for sidecar in stem.parent.glob(f"{stem.name}-img*.png"):
        sidecar.unlink()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--times",
        default="0.04,0.10,0.20,0.30,0.50,0.70",
        help="six snapshot times shared by every field figure",
    )
    args = parser.parse_args()

    times = tuple(float(value) for value in args.times.split(","))
    if len(times) != 6:
        raise SystemExit(f"exactly six snapshot times are required, received {len(times)}")

    data = load_field_data(args.data)
    missing = [time for time in times if time not in data["snapshot_times"]]
    if missing:
        raise SystemExit(
            f"snapshot times {missing} are absent from {args.data}; "
            f"available: {data['snapshot_times']}"
        )

    records = [
        draw_field_panels(data, panel, args.output / panel.stem, times) for panel in PANELS
    ]

    record_path = args.output / "figure_provenance.json"
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(
        json.dumps(
            {
                "case_directory": data["data_directory"],
                "nodal_fields_sha256": data["nodal_fields_sha256"],
                "deck_sha256": data["provenance"].get("deck_sha256"),
                "exaggeration_of_length": EXAGGERATION_OF_LENGTH,
                "figures": records,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    print(record_path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
