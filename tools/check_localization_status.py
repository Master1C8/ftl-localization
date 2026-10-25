#!/usr/bin/env python3
"""Counter compatibility regressions; no model or gameplay calls."""
from localization_status import semantic_counter


def main():
    total = 5496
    assert semantic_counter({'fullSemanticReviewedUnits': 1060}, {}, {}, total)[0] == 1060
    assert semantic_counter({'counts': {'fullSemanticReviewedUnits': 2540}},
                            {'fullSemanticReviewedUnits': 1060}, {}, total)[0] == 2540
    assert semantic_counter({'fullSemanticReviewedUnits': 0}, {}, {}, total)[0] == 0
    assert semantic_counter({}, {}, {}, total)[0] is None
    assert semantic_counter({}, {}, {}, total, no_work=True)[0] == 0
    assert semantic_counter({'fullSemanticReviewedUnits': 100, 'counts': {'fullSemanticReviewedUnits': 200}}, {}, {}, total)[0] is None
    assert semantic_counter({'fullSemanticReviewedUnits': True}, {}, {}, total)[0] is None
    assert semantic_counter({}, {}, {'fullSemanticAudit': 'Author-complete: all 5496 units read and corrections applied'}, total)[0] == total
    print('PASS: scalar/nested/current/legacy counters; unknown is not zero; conflicting counters are not silently maximized. Metadata fixtures only; no semantic acceptance.')


if __name__ == '__main__':
    main()
