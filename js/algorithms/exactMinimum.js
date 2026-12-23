import { rgb2lab, deltaE, sortColors } from '../utils/colorUtils.js';
import { createExecutionBudget, validateExactSelectionArgs } from '../utils/securityLimits.js';
import { selectFarthest } from './greedy.js';

// Distances calculated between two budget checks
const CHECK_INTERVAL = 10000;

/**
 * Finds the selection with the largest minimum distance. Of equally good selections, it returns
 * the first in index order.
 *
 * Selections are built one color at a time, in index order. A color is skipped as soon as it would
 * bring the minimum distance down to the best one found so far, because no selection containing it
 * could be better.
 */
function findBestSelection(labColors, selectCount, checkBudget) {
    if (selectCount === 1) return [0];

    // The best selection is at least as good as a greedy one. Starting just below the greedy
    // minimum skips most selections, but still accepts the first one that only equals it.
    const { minDistance } = selectFarthest(labColors, selectCount, 0, checkBudget);
    let best = minDistance > 0 ? minDistance * (1 - 1e-12) : -1;
    let bestSelection;

    const selection = new Array(selectCount);
    // For each depth: the colors that can still follow, and their distance to the nearest selected one.
    const candidates = Array.from({ length: selectCount }, () => new Uint32Array(labColors.length));
    const nearest = Array.from({ length: selectCount }, () => new Float64Array(labColors.length));
    candidates[0].forEach((_, i, first) => { first[i] = i; });
    nearest[0].fill(Infinity);
    let uncheckedDistances = 0;

    function extend(depth, candidateCount, selectionMinimum) {
        const missing = selectCount - depth;
        for (let i = 0; i <= candidateCount - missing; i++) {
            const minimum = Math.min(selectionMinimum, nearest[depth][i]);
            if (minimum <= best) continue;

            uncheckedDistances += candidateCount - i;
            if (depth === 0 || uncheckedDistances > CHECK_INTERVAL) {
                checkBudget();
                uncheckedDistances = 0;
            }

            const index = candidates[depth][i];
            selection[depth] = index;
            let followers = 0;
            for (let j = i + 1; j < candidateCount; j++) {
                const other = candidates[depth][j];
                const distance = Math.min(nearest[depth][j], deltaE(labColors[index], labColors[other]));
                if (distance <= best) continue;
                if (missing === 2) {
                    best = Math.min(minimum, distance);
                    selection[depth + 1] = other;
                    bestSelection = selection.slice();
                    if (minimum <= best) break;
                } else {
                    candidates[depth + 1][followers] = other;
                    nearest[depth + 1][followers] = distance;
                    followers++;
                }
            }
            if (missing > 2) extend(depth + 1, followers, minimum);
        }
    }
    extend(0, labColors.length, Infinity);
    return bestSelection;
}

export function exactMinimum(colors, selectCount) {
    console.log('Starting Exact Minimum calculation...');
    const start = performance.now();
    validateExactSelectionArgs(colors, selectCount);
    const checkBudget = createExecutionBudget('exactMinimum');

    const selection = findBestSelection(colors.map(rgb2lab), selectCount, checkBudget);

    checkBudget();
    return {
        colors: sortColors(selection.map(i => colors[i])),
        time: performance.now() - start
    };
}
