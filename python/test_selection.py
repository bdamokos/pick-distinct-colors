"""Compares exact_minimum and greedy_selection with straightforward versions."""

import random
import unittest
from itertools import combinations

import pick_distinct_colors as pdc


def random_pool(size, seed):
    source = random.Random(seed)
    return [tuple(source.randrange(256) for _ in range(3)) for _ in range(size)]


# Random pools, then pools with many equal distances, where only the order of the colors decides.
POOLS = {
    **{f'random {seed}': random_pool(10, seed) for seed in range(4)},
    'grid': [(85 * (i % 3), 85 * (i // 4), 0) for i in range(10)],
    'greys': [(28 * i,) * 3 for i in range(10)],
    'repeated': [((255, 0, 0), (0, 0, 255), (0, 160, 0), (250, 250, 0))[i % 4] for i in range(10)],
    'identical': [(12, 34, 56)] * 10,
}


def minimum_distance(lab_colors, selection):
    return min((pdc.delta_e(lab_colors[a], lab_colors[b]) for a, b in combinations(selection, 2)),
               default=float('inf'))


def brute_force_exact(colors, count):
    lab_colors = [pdc.rgb_to_lab(color) for color in colors]
    best = max(combinations(range(len(colors)), count),
               key=lambda selection: minimum_distance(lab_colors, selection))
    return pdc.sort_colors([colors[i] for i in best])


def plain_greedy(colors, count, seed):
    lab_colors = [pdc.rgb_to_lab(color) for color in colors]
    available = list(range(len(colors)))
    selected = [available.pop(random.Random(seed).randint(0, len(colors) - 1))]
    while len(selected) < count:
        farthest = max(available, key=lambda i: min(pdc.delta_e(lab_colors[i], lab_colors[j]) for j in selected))
        available.remove(farthest)
        selected.append(farthest)
    return pdc.sort_colors([colors[i] for i in selected])


class SelectionTests(unittest.TestCase):
    def test_exact_minimum_returns_the_first_best_combination(self):
        for name, colors in POOLS.items():
            for count in range(1, len(colors) + 1):
                with self.subTest(pool=name, count=count):
                    self.assertEqual(pdc.exact_minimum(colors, count)['colors'], brute_force_exact(colors, count))

    def test_greedy_selection_takes_the_first_farthest_color(self):
        for name, colors in POOLS.items():
            for count in range(1, len(colors) + 1):
                with self.subTest(pool=name, count=count):
                    self.assertEqual(pdc.greedy_selection(colors, count, {'seed': count})['colors'],
                                     plain_greedy(colors, count, count))

    def test_exact_minimum_stays_within_its_budget_at_the_combination_limit(self):
        self.assertEqual(len(pdc.exact_minimum(random_pool(32, 1), 6)['colors']), 6)


if __name__ == '__main__':
    unittest.main()
