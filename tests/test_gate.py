"""PILOT safety gate: gating, choice rule, counts and GO criteria."""
import numpy as np

from irp import gate

U = np.array([0.005, 0.03, 0.3, 3.0])
HARM = np.array([-0.2, -0.1, 0.4, 1.0])


def test_gated_is_zero_when_refused_and_strict():
    assert np.array_equal(gate.gated(HARM, U, 0.1), [-0.2, -0.1, 0, 0])
    assert np.array_equal(gate.gated(HARM, U, 0.03), [-0.2, 0, 0, 0])          # U = t is refused


def test_choose_t_takes_smallest_on_ties():
    assert gate.choose_t(HARM, U) == 0.05                                       # 0.05, 0.1, 0.2 all accept two
    assert gate.choose_t(np.abs(HARM), U + 0.01) == 0.01                        # refusing everything is best


def test_metrics_counts():
    accept = np.array([True, False, True, False])
    m = gate.metrics(accept, np.where(accept, HARM, 0), np.zeros(4), np.zeros(4), HARM)
    assert (m["harmful_accepted"], m["n_harmful"], m["helpful_rejected"], m["n_helpful"]) == (1, 2, 1, 2)
    assert m["accepted"] == 0.5 and np.isclose(m["omitted_harm"], 0.05)


def test_go_needs_all_three():
    always = dict(all_target_change=-0.1)
    ok = dict(all_target_change=-0.2, omitted_harm=-0.01, accepted=0.2)
    assert gate.go(ok, always)["go"]
    for bad in (dict(all_target_change=-0.1), dict(omitted_harm=0.01), dict(accepted=0.19)):
        assert not gate.go({**ok, **bad}, always)["go"]
    assert not gate.go({**ok, "all_target_change": 0.0}, dict(all_target_change=0.3))["go"]     # equals never
