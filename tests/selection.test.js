import { exactMinimum } from '../js/algorithms/exactMinimum.js';
import { greedySelection } from '../js/algorithms/greedy.js';
import * as colorUtils from '../js/utils/colorUtils.js';
import { SECURITY_LIMITS } from '../js/utils/securityLimits.js';

const { deltaE, mulberry32, randomColor, rgb2lab, sortColors } = colorUtils;
const limits = { ...SECURITY_LIMITS };
const originalPerformance = globalThis.performance;

beforeEach(() => {
    jest.spyOn(console, 'log').mockImplementation(() => {});
});

afterEach(() => {
    Object.assign(SECURITY_LIMITS, limits);
    globalThis.performance = originalPerformance;
    jest.restoreAllMocks();
});

const randomPool = (size, seed) => {
    const prng = mulberry32(seed);
    return Array.from({ length: size }, () => randomColor(prng));
};
const greys = size => Array.from({ length: size }, (_, i) => Array(3).fill(Math.round((255 * i) / (size - 1))));

// Pools with many equal distances, where only the order of the colors decides.
const pools = [
    ...[1, 2, 3, 4].map(seed => [`random ${seed}`, randomPool(12, seed)]),
    ['grid', Array.from({ length: 12 }, (_, i) => [85 * (i % 3), 85 * (i >> 2), 0])],
    ['greys', greys(12)],
    ['repeated', Array.from({ length: 12 }, (_, i) => [[255, 0, 0], [0, 0, 255], [0, 160, 0], [250, 250, 0]][i % 4])],
    ['identical', Array.from({ length: 12 }, () => [12, 34, 56])]
];

// Straightforward versions: score every combination, and compare with every selected color.
function bruteForceExact(colors, selectCount) {
    const labColors = colors.map(rgb2lab);
    let best = -Infinity;
    let bestSelection;
    (function extend(selection, from) {
        if (selection.length === selectCount) {
            const distances = selection.flatMap((a, i) => selection.slice(i + 1).map(b => deltaE(labColors[a], labColors[b])));
            const minimum = Math.min(...distances);
            if (minimum > best) {
                best = minimum;
                bestSelection = selection;
            }
            return;
        }
        for (let i = from; i < colors.length; i++) extend([...selection, i], i + 1);
    })([], 0);
    return sortColors(bestSelection.map(i => colors[i]));
}

function plainGreedy(colors, selectCount, seed) {
    const labColors = colors.map(rgb2lab);
    const available = colors.map((_, i) => i);
    const selected = available.splice(Math.floor(mulberry32(seed)() * colors.length), 1);
    while (selected.length < selectCount) {
        const distances = available.map(i => Math.min(...selected.map(j => deltaE(labColors[i], labColors[j]))));
        selected.push(...available.splice(distances.indexOf(Math.max(...distances)), 1));
    }
    return sortColors(selected.map(i => colors[i]));
}

test.each(pools)('exactMinimum returns the first best combination of the %s pool', (_, colors) => {
    for (let count = 1; count <= colors.length; count++) {
        expect(exactMinimum(colors, count).colors).toEqual(bruteForceExact(colors, count));
    }
});

test.each(pools)('greedySelection takes the first farthest color of the %s pool', (_, colors) => {
    for (let count = 1; count <= colors.length; count++) {
        expect(greedySelection(colors, count, count).colors).toEqual(plainGreedy(colors, count, count));
    }
});

test('exactMinimum checks the deadline inside a long branch', () => {
    Object.assign(SECURITY_LIMITS, { MAX_EXACT_COMBINATIONS: Infinity, MAX_WORK_UNITS: Infinity });
    let elapsed = 0;
    let distances = 0;
    globalThis.performance = { now: () => elapsed };
    jest.spyOn(colorUtils, 'deltaE').mockImplementation((a, b) => {
        if (++distances === 50000) elapsed = SECURITY_LIMITS.MAX_EXECUTION_TIME_MS;
        return Math.abs(a[0] - b[0]);
    });
    expect(() => exactMinimum(greys(128), 8)).toThrow(/execution budget/);
    expect(distances).toBeLessThan(61000);
});
