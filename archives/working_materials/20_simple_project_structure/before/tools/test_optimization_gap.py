"""Guard scientific decisions against false wins, mixed cells and bad budgets."""
import copy
import unittest
from optimization_gap import cycle_budget, gap_report


def fixture():
    def pairs(cycles):
        return [dict(repeat=repeat, input_slot=slot, candidate_cycles=101., control_cycles=cycles,
                     cycle_reduction=1 - 101 / cycles) for repeat in [1, 2, 3] for slot in [0, 1]]
    return dict(passed=True, no_performance_pooling=True, run='synthetic', candidate='test',
                comparisons={'exact': {'pairs': pairs(100.)}, 'same': {'pairs': pairs(102.)}})


class GapChecks(unittest.TestCase):
    def test_goal_budget_is_reduction_of_current_cycles(self):
        budget = cycle_budget(256, 400, 256, 1_800_000)
        self.assertEqual(budget['useful_flops'], 52_428_800)
        self.assertEqual(budget['ideal_FMA_cycles'], 1_638_400)
        self.assertAlmostEqual(budget['goal_cycles'], 1_724_631.5789473685)
        self.assertAlmostEqual(budget['required_cycle_reduction'], .0418713450292398)

    def test_same_context_win_cannot_hide_exact_baseline_loss(self):
        result = gap_report(fixture(), 'exact', 'same')
        self.assertFalse(result['all_six_improve_over_both_controls'])
        self.assertLess(result['candidate_cycle_reduction_ranges']['exact'][1], 0)
        self.assertGreater(result['candidate_cycle_reduction_ranges']['same'][0], 0)

    def test_duplicate_cell_rejected(self):
        study = fixture()
        study['comparisons']['exact']['pairs'][-1] = copy.deepcopy(study['comparisons']['exact']['pairs'][0])
        with self.assertRaises(ValueError):
            gap_report(study, 'exact', 'same')

    def test_mixed_candidate_observations_rejected(self):
        study = fixture()
        row = study['comparisons']['same']['pairs'][0]
        row['candidate_cycles'] = 99.
        row['cycle_reduction'] = 1 - 99 / row['control_cycles']
        with self.assertRaises(ValueError):
            gap_report(study, 'exact', 'same')

    def test_pooled_or_unverified_study_rejected(self):
        for flag in ['passed', 'no_performance_pooling']:
            study = fixture()
            study[flag] = False
            with self.assertRaises(ValueError):
                gap_report(study, 'exact', 'same')

    def test_no_negative_required_savings_when_goal_already_met(self):
        self.assertEqual(cycle_budget(256, 400, 256, 1_700_000)['required_cycle_reduction'], 0)


if __name__ == '__main__':
    unittest.main()
