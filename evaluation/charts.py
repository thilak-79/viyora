import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def confusion_chart(result, path):
    labels, m = result["labels"], result["matrix"]
    short = [l.replace("potentially_", "").replace("_", " ") for l in labels]
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    ax.imshow(m, cmap="Blues")
    ax.set_xticks(range(len(labels)), short, rotation=30, ha="right")
    ax.set_yticks(range(len(labels)), short)
    ax.set_xlabel("Predicted"); ax.set_ylabel("Expected")
    ax.set_title(f"Eligibility confusion matrix (n={result['n']})")
    for i, row in enumerate(m):
        for j, v in enumerate(row):
            ax.text(j, i, v, ha="center", va="center")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def targets_chart(values, targets, path):
    """values/targets: dict name -> 0..1. Shows measured result against proposal target."""
    names = list(values)
    fig, ax = plt.subplots(figsize=(5.5, 3.5))
    ax.bar(names, [values[n] * 100 for n in names], color="#534AB7")
    for i, n in enumerate(names):
        if n in targets:
            ax.hlines(targets[n] * 100, i - 0.4, i + 0.4, colors="#D85A30", linestyles="--")
    ax.set_ylim(0, 100); ax.set_ylabel("%"); ax.set_title("Measured vs target (dashed)")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def time_chart(ts, path):
    fig, ax = plt.subplots(figsize=(4.5, 3.5))
    ax.bar(["Manual", "Viyora"], [ts["manual_median"], ts["viyora_median"]],
           color=["#888780", "#0F6E56"])
    ax.set_ylabel("Median minutes")
    ax.set_title(f"Research time (n={ts['n_manual']}/{ts['n_viyora']})")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def retrieval_chart(table, path):
    systems = list(table)
    ks = sorted({k for s in table.values() for k in s})
    w = 0.8 / len(systems)
    fig, ax = plt.subplots(figsize=(5.5, 3.5))
    for i, s in enumerate(systems):
        ax.bar([j + i * w for j in range(len(ks))], [table[s].get(k, 0) * 100 for k in ks], w, label=s)
    ax.set_xticks([j + (len(systems) - 1) * w / 2 for j in range(len(ks))], [f"@{k}" for k in ks])
    ax.set_ylim(0, 100); ax.set_ylabel("Recall %"); ax.legend(); ax.set_title("Retrieval Recall@k")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)
