import os
from collections import Counter
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def generate_admin_charts(static_charts_dir: str, exams, slots, bookings) -> dict:
    """
    Generate server-side PNG charts for the Admin Dashboard using Matplotlib
    (zero JavaScript required).
    Returns a dict of relative static paths for available charts.
    """
    os.makedirs(static_charts_dir, exist_ok=True)
    chart_files = {}

    # 1. Booking Status Breakdown
    booking_counts = Counter(b.status for b in bookings)
    statuses = ["Booked", "Completed", "Cancelled"]
    values = [booking_counts.get(s, 0) for s in statuses]

    fig, ax = plt.subplots(figsize=(5.2, 3.2), dpi=110)
    colors = ["#0d6efd", "#198754", "#dc3545"]
    bars = ax.bar(statuses, values, color=colors, width=0.55)
    ax.set_title("Booking Overview", fontsize=11, fontweight="bold")
    ax.set_ylabel("Bookings")
    ax.set_ylim(0, max(values + [1]) * 1.25)
    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.08,
            str(val),
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    booking_chart_path = os.path.join(static_charts_dir, "booking_status.png")
    fig.savefig(booking_chart_path)
    plt.close(fig)
    chart_files["booking_status"] = "charts/booking_status.png"

    # 2. Examiner Workload (Slots per Examiner)
    examiner_counts = Counter(
        s.examiner.full_name for s in slots if s.examiner is not None
    )
    fig, ax = plt.subplots(figsize=(5.2, 3.2), dpi=110)
    if examiner_counts:
        names = list(examiner_counts.keys())[:6]
        counts = [examiner_counts[n] for n in names]
        y_pos = range(len(names))
        ax.barh(y_pos, counts, color="#0dcaf0", height=0.55)
        ax.set_yticks(list(y_pos))
        ax.set_yticklabels(names, fontsize=9)
        ax.invert_yaxis()
        ax.set_xlabel("Slots Created")
        ax.set_xlim(0, max(counts + [1]) * 1.25)
        for idx, val in enumerate(counts):
            ax.text(val + 0.08, idx, str(val), va="center", fontsize=9, fontweight="bold")
    else:
        ax.text(0.5, 0.5, "No slots created yet", ha="center", va="center", fontsize=10)
        ax.set_xticks([])
        ax.set_yticks([])
    ax.set_title("Examiner Workload (Slots)", fontsize=11, fontweight="bold")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    workload_chart_path = os.path.join(static_charts_dir, "examiner_workload.png")
    fig.savefig(workload_chart_path)
    plt.close(fig)
    chart_files["examiner_workload"] = "charts/examiner_workload.png"

    # 3. Examination Status Distribution
    exam_counts = Counter(e.status for e in exams)
    exam_statuses = ["Draft", "Slot Creation", "Booking Open", "Closed", "Completed"]
    exam_vals = [exam_counts.get(s, 0) for s in exam_statuses]

    fig, ax = plt.subplots(figsize=(5.2, 3.2), dpi=110)
    bar_colors = ["#6c757d", "#0dcaf0", "#0d6efd", "#ffc107", "#198754"]
    bars = ax.bar(exam_statuses, exam_vals, color=bar_colors, width=0.55)
    ax.set_title("Examinations by Stage", fontsize=11, fontweight="bold")
    ax.set_ylabel("Examinations")
    ax.tick_params(axis="x", labelsize=8)
    ax.set_ylim(0, max(exam_vals + [1]) * 1.25)
    for bar, val in zip(bars, exam_vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.08,
            str(val),
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    exam_chart_path = os.path.join(static_charts_dir, "exam_stages.png")
    fig.savefig(exam_chart_path)
    plt.close(fig)
    chart_files["exam_stages"] = "charts/exam_stages.png"

    return chart_files
