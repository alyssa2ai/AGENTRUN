"""Tests for agentrun_v2.agreement (raw agreement, Cohen's kappa, Gwet's AC1)."""

import pytest

from agentrun_v2.agreement import agreement, bootstrap_ci, cohen_kappa, gwet_ac1, raw_agreement


def test_perfect_agreement():
    a = ["C", "I", "C", "U"]
    assert raw_agreement(a, a) == 1.0
    assert cohen_kappa(a, a) == pytest.approx(1.0)
    assert gwet_ac1(a, a) == pytest.approx(1.0)


def test_textbook_kappa():
    # 2x2: both yes 20, A yes/B no 5, A no/B yes 10, both no 15 (n=50)
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    # po = 0.7; pA(y)=0.5, pB(y)=0.6 -> pe = 0.5*0.6 + 0.5*0.4 = 0.5 -> kappa = 0.4
    assert raw_agreement(a, b) == pytest.approx(0.7)
    assert cohen_kappa(a, b) == pytest.approx(0.4)
    # AC1: pi_y = 0.55, pi_n = 0.45; pe = (0.55*0.45 + 0.45*0.55)/1 = 0.495
    assert gwet_ac1(a, b) == pytest.approx((0.7 - 0.495) / (1 - 0.495))


def test_kappa_paradox_ac1_stays_high():
    # 48 of 50 items labelled "C" by both; the two disagreements are the rare class.
    a = ["C"] * 48 + ["I", "C"]
    b = ["C"] * 48 + ["C", "I"]
    assert raw_agreement(a, b) == pytest.approx(0.96)
    k = cohen_kappa(a, b)
    ac1 = gwet_ac1(a, b)
    assert k < 0.0  # kappa collapses despite 96% raw agreement
    assert ac1 > 0.9


def test_kappa_undefined_when_one_category_only():
    a = b = ["C"] * 10
    assert cohen_kappa(a, b) is None
    # AC1 with the full scheme (Q=3) is defined and equals 1
    assert gwet_ac1(a, b, ["C", "I", "U"]) == pytest.approx(1.0)


def test_ac1_depends_on_full_category_set():
    a = ["C", "C", "I", "C"]
    b = ["C", "I", "I", "C"]
    assert gwet_ac1(a, b, ["C", "I"]) != gwet_ac1(a, b, ["C", "I", "U"])


def test_agreement_rejects_unknown_labels_and_length_mismatch():
    with pytest.raises(ValueError):
        agreement(["C", "X"], ["C", "C"], ["C", "I"])
    with pytest.raises(ValueError):
        raw_agreement(["C"], ["C", "I"])


def test_confusion_counts():
    res = agreement(["C", "C", "I"], ["C", "I", "I"], ["C", "I"])
    assert res.confusion == {("C", "C"): 1, ("C", "I"): 1, ("I", "C"): 0, ("I", "I"): 1}


def test_bootstrap_ci_is_deterministic_and_brackets_estimate():
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    ci1 = bootstrap_ci(a, b, "kappa", n_boot=500)
    ci2 = bootstrap_ci(a, b, "kappa", n_boot=500)
    assert ci1 == ci2
    assert ci1[0] <= 0.4 <= ci1[1]
