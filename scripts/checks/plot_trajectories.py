"""Real-data check of irp.trajectories on one DEVELOPMENT session (never a final session).

Loads Chewie 2016-09-28, averages sqrt spike counts per direction (all kept trials), runs PCA
(numpy SVD, columns centred) on the stacked (8 x 20, channels) matrix and plots the 8 direction
trajectories in PC1-PC2, with movement onset marked.

    M (8, 20, C) --reshape--> (160, C) --centre, SVD--> scores (160, k) --reshape--> (8, 20, k)

Writes results/trajectory_check/trajectories_<session>_pc12.png (copied to docs/figures/) and
prints the variance explained by the first 5 PCs.

Usage:  python scripts/checks/plot_trajectories.py
"""
import shutil

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from irp import data, sessions
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import direction_means

SESSION = sessions.development("Chewie")[0]    # first development session; final sessions stay untouched
# Categorical palette (dataviz reference, light mode), fixed order: direction k -> slot k + 1
COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, MUTED = "#1f1f1f", "#6b6b6b"


def pca(M2d, k=5):
    """Centre columns, SVD. Returns (scores (rows, k), variance-explained ratio (all PCs))."""
    Z = M2d - M2d.mean(0)
    U, S, _ = np.linalg.svd(Z, full_matrices=False)
    return U[:, :k] * S[:k], S ** 2 / (S ** 2).sum()


def main():
    paths = load_paths()
    sessions.check_not_final(SESSION)
    path = next(paths["data_root"].rglob(f"{SESSION}.mat"))
    s = data.load_session(path)
    M, counts = direction_means(s)                                  # (8, 20, C)
    n_dir, W, C = M.shape
    print(f"{s.name}: {len(s.direction)} trials, {C} channels; M shape {M.shape}")
    print("trials per direction:", dict(zip([f"{45 * d}°" for d in range(n_dir)], counts.tolist())))

    scores, ratio = pca(M.reshape(n_dir * W, C))
    P = scores.reshape(n_dir, W, -1)                                # (8, 20, 5)
    print("variance explained, PC1-5:", " ".join(f"{r:.1%}" for r in ratio[:5]),
          f"(cumulative {ratio[:5].sum():.1%})")

    win_ms = s.bin_start_ms[s.n_hist:]                              # (20,) bin starts, -300 .. 650
    onset = int(np.where(win_ms == 0)[0][0])

    fig, ax = plt.subplots(figsize=(7, 6.2))
    for d in range(n_dir):
        x, y = P[d, :, 0], P[d, :, 1]
        ax.plot(x, y, color=COLOURS[d], lw=2, label=f"{45 * d}°", zorder=2)
        ax.plot(x[0], y[0], "o", ms=8, mfc="white", mec=COLOURS[d], mew=2, zorder=3)
        ax.plot(x[onset], y[onset], "o", ms=9, color=COLOURS[d], mec="white", mew=2, zorder=4)
        ax.annotate(f"{45 * d}°", (x[onset], y[onset]), xytext=(7, -3), textcoords="offset points",
                    fontsize=9, color=TEXT, zorder=5)          # label at onset: ends all meet near rest
    ax.plot([], [], "o", ms=8, mfc="white", mec=MUTED, mew=2, label="window start (−300 ms)")
    ax.plot([], [], "o", ms=9, color=MUTED, mec="white", mew=2, label="movement onset (0 ms)")
    ax.set_xlabel(f"PC1 ({ratio[0]:.0%} of variance)", color=TEXT)
    ax.set_ylabel(f"PC2 ({ratio[1]:.0%} of variance)", color=TEXT)
    ax.set_title(f"{s.monkey} {s.date} (development): mean trajectory per reach direction\n"
                 f"√spike counts, {C} channels, 50 ms bins from −300 to +700 ms around onset",
                 fontsize=10, color=TEXT)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=MUTED)
    ax.grid(color="#e6e6e6", lw=0.8, zorder=0)
    ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1.0, 0.5),
              title="target direction", title_fontsize=8)
    fig.tight_layout()

    out_dir = paths["results_root"] / "trajectory_check"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_path = out_dir / f"trajectories_{s.name}_pc12.png"
    fig.savefig(fig_path, dpi=130)
    plt.close(fig)
    shutil.copy(fig_path, REPO_ROOT / "docs" / "figures" / fig_path.name)
    print(f"Saved {fig_path}\nCopied to docs/figures/{fig_path.name}")


if __name__ == "__main__":
    main()
