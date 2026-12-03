"""Shared paths, colours, plot styles and data loading for the figure modules (used by make_figures.py)."""
import functools
import json
import re
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import yaml

ROOT = Path(__file__).resolve().parents[2]      # archive/stress_test
REPO = ROOT.parents[1]                          # repository root
RESULTS, FIGURES = ROOT / "results", ROOT / "figures"
OLD_BRIDGE = REPO / "stress_test/results/bridge_cpu_both"   # old-bridge scan, for the old vs new figures

# Colours (Tailwind-like): blue = new bridge / the fix, orange = old bridge / the problem, grey = neutral
BLUE, ORANGE, GREEN, RED, PURPLE = "#2563eb", "#d97706", "#059669", "#dc2626", "#7c3aed"
GREY, INK, LIGHT = "#6b7280", "#111827", "#e5e7eb"
ORDER = LinearSegmentedColormap.from_list("order", [BLUE, "#9ca3af", ORANGE])  # device start order, first -> last
# DUNE plot style colour cycle (Okabe-Ito variant #1): black, vermilion, sky blue, orange, green, purple, blue, yellow
DUNE = ["#000000", "#D55E00", "#56B4E9", "#E69F00", "#009E73", "#CC79A7", "#0072B2", "#F0E442"]
SLIDE = (13.33, 7.5)   # 16:9 slide in inches: font sizes are their real size on the slide

_OPEN = {"axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False}
# "Open axes" figures with 14 pt text (scaling, old vs new, bunching evidence)
STYLE_14 = {**_OPEN, "font.size": 14, "axes.labelsize": 16, "xtick.labelsize": 14, "ytick.labelsize": 14,
            "legend.fontsize": 16, "lines.linewidth": 2.5}
# Slide figures with 18 pt text, left-aligned titles (stagger, drift, request times)
STYLE_18 = {**_OPEN, "font.size": 18, "axes.labelsize": 20, "xtick.labelsize": 17, "ytick.labelsize": 17,
            "lines.linewidth": 3, "axes.linewidth": 1.2, "axes.titlesize": 20, "axes.titlelocation": "left",
            "axes.titlepad": 14, "savefig.bbox": "tight"}
# DUNE/dune_plot_style (dune.mplstyle): Okabe-Ito cycle, Helvetica-like font, inward ticks on all sides
STYLE_DUNE = {
    "font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Nimbus Sans", "Liberation Sans", "Arial"],
    "mathtext.fontset": "custom", "mathtext.rm": "Nimbus Sans", "mathtext.it": "Nimbus Sans:italic",
    "mathtext.bf": "Nimbus Sans:bold",
    "font.size": 18, "axes.labelsize": 22, "xtick.labelsize": 18, "ytick.labelsize": 18, "legend.fontsize": 17,
    "axes.linewidth": 1.3, "lines.linewidth": 3.0, "axes.prop_cycle": plt.cycler(color=DUNE),
    "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.minor.visible": True, "ytick.minor.visible": True,
    "xtick.major.size": 10, "ytick.major.size": 10, "xtick.minor.size": 5, "ytick.minor.size": 5,
    "xtick.major.width": 1.3, "ytick.major.width": 1.3, "xtick.major.pad": 8, "ytick.major.pad": 8,
    "legend.frameon": False, "savefig.bbox": "tight", "savefig.pad_inches": 0.15,
}


def style(*rcs):
    """Decorator: run a figure function inside its own matplotlib style (dicts merged in order), so styles
    never leak from one figure into the next."""
    rc = {k: v for d in rcs for k, v in d.items()}

    def wrap(fn):
        @functools.wraps(fn)
        def inner(*a, **kw):
            with plt.rc_context(rc):
                return fn(*a, **kw)
        return inner
    return wrap


def data_dir(path):
    """Resolve a run folder: absolute, relative to archive/stress_test, or just the folder name in results/."""
    path = Path(path).expanduser()
    if path.is_absolute():
        return path
    for cand in (Path.cwd() / path, ROOT / path, RESULTS / path):
        if cand.is_dir():
            return cand.resolve()
    raise SystemExit(f"run folder not found: {path}")


def out_dir(name):
    """figures/<name>/, created if needed (name = a run folder's name or a slide group)."""
    out = FIGURES / name
    out.mkdir(parents=True, exist_ok=True)
    return out


def save(fig, path, **kw):
    fig.savefig(path, **kw)
    plt.close(fig)
    print(path)
    return path


def polls_file(data):
    """polls_N<N>.csv of a --log-polls run and its N."""
    files = sorted(data.glob("polls_N*.csv"))
    if len(files) != 1:
        raise SystemExit(f"expected exactly one polls_N<N>.csv in {data} (run with --log-polls)")
    return files[0], int(re.search(r"N(\d+)", files[0].name).group(1))


def settings(data, n):
    """bridge_N<N>_settings.json, or None when the bridge hung at shutdown and it was never written."""
    path = data / f"bridge_N{n}_settings.json"
    return json.loads(path.read_text()) if path.exists() else None


def period(data, n):
    """Poll period in s: from the settings file, else from the bridge config bridge_N<N>.yaml."""
    st = settings(data, n)
    if st:
        return st["period_s"]
    return yaml.safe_load((data / f"bridge_N{n}.yaml").read_text())["devices"][0]["period"]


def scan(folder):
    """{N: path} of the bridge_N<N>.csv files of a scan folder."""
    found = {}
    for path in Path(folder).glob("bridge_N*.csv"):
        m = re.fullmatch(r"bridge_N(\d+)\.csv", path.name)
        if m:
            found[int(m.group(1))] = path
    return dict(sorted(found.items()))
