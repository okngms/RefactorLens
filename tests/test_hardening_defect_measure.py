"""A7 ana ölçüm (`experiments/hardening/defect_measure.py`): elle hesaplanmış örnekler."""

import math
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from defect_measure import (  # noqa: E402
    Unit,
    a8_row,
    auc,
    bootstrap_mean,
    check_size_signal,
    choose_caliper,
    concordance,
    file_metrics,
    is_g2,
    logistic,
    matched_pairs,
    prior_changes,
    risk_differences,
    t_interval,
    verdict_c,
    verdict_rf,
    within,
)


def unit(size, fixed, value=None, g1=False, g2=False, path=None):
    return Unit(path or f"f{size}{fixed}", size, fixed, int(fixed), {"m": value}, g1, g2)


def test_caliper_is_inclusive():
    assert within(100, 125, 1.25)
    assert within(125, 100, 1.25)
    assert not within(100, 126, 1.25)


def test_concordance_by_hand():
    """Pozitifler 100 (m=5) ve 200 (m=1); negatifler 110 (m=3), 120 (m=5), 400 (m=9).

    Sınır 1,25 ile çiftler: (100,110), (100,120); 200 ve 400 eşsiz.
    100'ün m'si 5: 3'ten büyük (1), 5'e eşit (0,5). C = 1,5 / 2 = 0,75.
    """
    units = [unit(100, True, 5), unit(200, True, 1), unit(110, False, 3), unit(120, False, 5)]
    units.append(unit(400, False, 9))
    pairs = matched_pairs(units, 1.25)
    assert pairs == [(0, 2), (0, 3)]
    c, n, positives = concordance(units, pairs, lambda u: u.metrics["m"])
    assert (c, n, positives) == (0.75, 2, 1)


def test_concordance_skips_null():
    units = [unit(100, True, None), unit(100, False, 1)]
    assert concordance(units, matched_pairs(units, 1.25), lambda u: u.metrics["m"]) == (None, 0, 0)


def test_auc_by_hand():
    # Pozitif 3: 1 ve 2'den büyük, 3'e eşit → 2,5; pozitif 1: 1'e eşit → 0,5. (2,5+0,5)/6.
    assert auc([3, 1], [1, 2, 3]) == pytest.approx(3 / 6)
    assert auc([], [1]) is None


def test_t_interval_by_hand():
    mean, lo, hi = t_interval([0.5, 0.6, 0.7])
    half = 4.303 * 0.1 / math.sqrt(3)
    assert mean == pytest.approx(0.6)
    assert (lo, hi) == pytest.approx((0.6 - half, 0.6 + half))


def test_logistic_sign_and_separation():
    sizes = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100] * 2
    metric = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9]
    y = [0, 0, 0, 1, 0, 1, 0, 1, 1, 1, 0, 0, 1, 0, 0, 1, 1, 0, 1, 1]
    beta = logistic(sizes, metric, y)
    assert beta is not None
    # Tam ayrışma: metrik sonucu kusursuz bölüyor, yakınsama yok.
    assert logistic(sizes[:10], list(range(10)), [0] * 5 + [1] * 5) is None
    # Sabit sütun standartlaştırılamaz.
    assert logistic([1] * 4, [1, 2, 3, 4], [0, 1, 0, 1]) is None


def test_risk_difference_by_hand():
    """Etiketli 100 (düzeltme aldı); eşler 90, 110, 120 (biri aldı) → 1 − 1/3.

    125 boyutundaki G2 eş sayılmaz; 1000 boyutundaki etiketli dosyanın eşi yok.
    """
    units = [
        unit(100, True, g1=True, path="a"),
        unit(1000, True, g1=True, path="b"),
        unit(90, False, path="c"),
        unit(110, True, path="d"),
        unit(120, False, path="e"),
        unit(125, True, g2=True, path="f"),
    ]
    values, unmatched = risk_differences(units, lambda u: u.g1, 1.25)
    assert values == [pytest.approx(2 / 3)]
    assert unmatched == 1


def test_bootstrap_of_one_value_per_group_is_a_point():
    assert bootstrap_mean([[0.2], [0.2], [0.2]], reps=50) == pytest.approx((0.2, 0.2))
    # İki proje, biri hep 0 öbürü hep 1: yeniden örneklemde ikisi de tek başına çıkar.
    assert bootstrap_mean([[0.0, 0.0], [1.0]], reps=2000) == pytest.approx((0.0, 1.0))


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ((0.56, 0.52, 0.60, 0.8, 0.3, 10), "Var"),
        ((0.56, 0.52, 0.60, 0.6, 0.3, 10), "Belirsiz"),  # üçte ikiden az proje
        ((0.56, 0.52, 0.60, 0.8, -0.3, 10), "Belirsiz"),  # regresyon işareti çelişiyor
        ((0.56, 0.52, 0.60, 0.8, None, 10), "Belirsiz"),  # regresyon yok
        ((0.52, 0.49, 0.54, 0.6, 0.1, 10), "Yok"),
        ((0.46, 0.44, 0.48, 0.1, -0.1, 10), "Yok (ters yönde)"),
        ((0.56, 0.52, 0.60, 0.8, 0.3, 7), "Belirsiz"),  # 8'den az proje
        ((0.54, 0.51, 0.57, 0.8, 0.3, 10), "Belirsiz"),
    ],
)
def test_verdict_c(args, expected):
    assert verdict_c(*args) == expected


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ((0.12, 0.02, 0.22, 20, 5), "Var"),
        ((0.12, -0.01, 0.22, 20, 5), "Belirsiz"),
        ((0.02, -0.05, 0.09, 20, 5), "Yok"),
        ((0.12, 0.02, 0.22, 19, 5), "Belirsiz"),
        ((0.12, 0.02, 0.22, 20, 4), "Belirsiz"),
    ],
)
def test_verdict_rf(args, expected):
    assert verdict_rf(*args) == expected


def test_a8_table():
    assert a8_row("Var", "Yok").startswith("LCOM4 koşulu işini yapıyor")
    assert a8_row("Yok", "Yok").startswith("god_class bir risk işareti değil")
    assert a8_row("Belirsiz", "Var").startswith("A7, A8'i belirlemez")


def test_checks():
    assert check_size_signal(0.60)
    assert not check_size_signal(0.599)
    assert choose_caliper(lambda c: 0.52) == 1.25
    assert choose_caliper(lambda c: 0.54 if c == 1.25 else 0.53) == 1.10
    assert choose_caliper(lambda c: 0.54) is None


def test_random_control_is_near_half():
    """Denetim 3'ün mantığı: rastgele metrikte C yarıya yakın."""
    import random

    rng = random.Random(1)
    units = [unit(rng.randint(50, 60), i % 3 == 0, rng.random(), path=str(i)) for i in range(300)]
    c, n, _ = concordance(units, matched_pairs(units, 1.25), lambda u: u.metrics["m"])
    assert n > 1000
    assert abs(c - 0.5) < 0.05


def test_file_metrics_and_groups():
    big = {"nom": 25, "wmc": 60, "lcom4": 2, "smells": []}
    god = {"nom": 25, "wmc": 60, "lcom4": 4, "smells": [{"label": "god_class"}]}
    assert is_g2(big) and not is_g2(god)
    assert not is_g2({"nom": 25, "wmc": 60, "lcom4": None, "smells": []})
    module = {
        "classes": [
            {**big, "dcc": 3, "methods": [{"cyclomatic_complexity": 7, "loc": 30}]},
            {
                "nom": 2,
                "wmc": 2,
                "lcom4": None,
                "dcc": 0,
                "smells": [],
                "methods": [{"cyclomatic_complexity": 1, "loc": 2}],
            },
        ],
        "functions": [{"cyclomatic_complexity": 12, "loc": 50, "param_count": 6}],
        "smells": [{"label": "long_method"}, {"label": "too_many_params"}],
        "total_complexity": 30,
        "ca": 1,
        "ce": None,
        "function_count": 1,
        "class_count": 2,
    }
    metrics, g1, g2 = file_metrics(module, findings=4, prior=3)
    assert (g1, g2) == (False, True)
    assert metrics["lcom4"] == 2  # null olan sınıf atlanır
    assert (metrics["cc"], metrics["function_loc"], metrics["params"]) == (12, 50, 6)
    assert (metrics["wmc"], metrics["nom"], metrics["dcc"]) == (60, 25, 3)
    assert metrics["ce"] is None and metrics["nesting"] is None
    assert (metrics["long_method"], metrics["feature_envy_candidate"]) == (1, 0)
    assert metrics["prior_changes_x_total_complexity"] == 90
    _, g1, g2 = file_metrics({**module, "classes": [god, big]}, findings=0, prior=0)
    assert (g1, g2) == (True, False)  # G1 varsa dosya G2 sayılmaz


@pytest.mark.skipif(__import__("shutil").which("git") is None, reason="git is not installed")
def test_prior_changes_counts_commits_in_the_year_before_t0(tmp_path):
    """Elle kurulmuş depo: T0'dan 400 gün önceki commit sayılmaz, birleştirme yok."""
    from test_hardening_defect_history import commit, git

    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    commit(tmp_path, "old", "2023-01-01T00:00:00+00:00", {"a.py": "x = 0\n"})
    commit(tmp_path, "one", "2024-03-01T00:00:00+00:00", {"a.py": "x = 1\n", "b.py": "y = 1\n"})
    commit(tmp_path, "two", "2024-06-01T00:00:00+00:00", {"a.py": "x = 2\n"})
    t0 = commit(tmp_path, "t0", "2024-12-31T00:00:00+00:00", {})
    commit(tmp_path, "after", "2025-02-01T00:00:00+00:00", {"b.py": "y = 2\n"})
    assert prior_changes(tmp_path, t0) == {"a.py": 2, "b.py": 1}
