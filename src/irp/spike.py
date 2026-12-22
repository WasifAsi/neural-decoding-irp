"""Spike ISO 2012 (Study 3): Jango's reader and loader with Spike's settings (research log 2026-12-22).

    window   onset − 300 → + 600 ms (18 bins; Jango + 700)
    target   2-D cursor position minus its centre-hold baseline, [go − 200 ms, go) (Jango: force)
    trials   Jango's rules, and rewarded trials with a corrupted target entry are dropped (jango.corrupted_target)

Final sessions are refused by irp.model.load (sessions.check_not_final: until FROZEN_v3.md is frozen).
"""
from irp import data, jango

POST_MS = 600


def select_trials(path, count_spikes=True) -> dict:
    """Behaviour-only trial selection (never reads spike_counts; count_spikes=False: no spike field at all)."""
    return jango.select_trials(path, post_ms=POST_MS, drop_corrupted=True, count_spikes=count_spikes)


def load_session(path, channels) -> data.Session:
    """Binned Spike trials; call through irp.model.load (it applies the final-session guard first)."""
    return jango.load_session(path, channels, post_ms=POST_MS, drop_corrupted=True, target="pos")


def common_channels(root) -> list:
    """Electrodes present in every Spike session with a role."""
    return jango.common_channels(root, "Spike")
