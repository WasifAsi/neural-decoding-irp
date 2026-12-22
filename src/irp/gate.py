"""PILOT (development data): safety gate on the unweighted prediction change U (rule: research log 2026-12-22).

Accept the update if U < t, otherwise keep the unchanged decoder (error change 0). Error changes are relative to
no update and divided by V_S; negative = better.
"""
import numpy as np

T_GRID = (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0)
MIN_ACCEPT = 0.20


def gated(change, U, t) -> np.ndarray:
    """Error change after the gate: the update's change where U < t, else 0."""
    return np.where(np.asarray(U) < t, np.asarray(change, float), 0.0)


def choose_t(all_change, U, grid=T_GRID) -> float:
    """The t with the lowest mean gated all-target change; ties go to the smallest t."""
    means = [gated(all_change, U, t).mean() for t in grid]
    return float(grid[int(np.argmin(means))])


def metrics(accept, harm, rep, all_change, harm_full) -> dict:
    """Metrics of one policy over all fits. harm / rep / all_change: the policy's own error changes (0 if refused);
    harm_full: omitted harm of the full update, which defines harmful (> 0) and helpful (< 0) updates."""
    accept, harm_full = np.asarray(accept, bool), np.asarray(harm_full)
    harmful, helpful = harm_full > 0, harm_full < 0
    return dict(n=len(accept), accepted=float(accept.mean()), n_harmful=int(harmful.sum()),
                harmful_accepted=int((harmful & accept).sum()), harmful_accepted_share=float(accept[harmful].mean()),
                n_helpful=int(helpful.sum()), helpful_rejected=int((helpful & ~accept).sum()),
                helpful_rejected_share=float((~accept[helpful]).mean()),
                omitted_harm=float(np.mean(harm)), calibrated_change=float(np.mean(rep)),
                all_target_change=float(np.mean(all_change)), omitted_harm_p90=float(np.quantile(harm, 0.9)))


def go(gate, always) -> dict:
    """GO criteria for one transfer direction (never updating = 0)."""
    a = gate["all_target_change"] < always["all_target_change"] and gate["all_target_change"] < 0
    b, c = gate["omitted_harm"] <= 0, gate["accepted"] >= MIN_ACCEPT
    return dict(a_lower_all_target=bool(a), b_harm_not_positive=bool(b), c_accepts_20pct=bool(c), go=bool(a and b and c))
