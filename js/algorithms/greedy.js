import { rgb2lab, deltaE, sortColors, mulberry32 } from '../utils/colorUtils.js';
import { createExecutionBudget, validateSelectionArgs } from '../utils/securityLimits.js';

/**
 * Starts from one color and repeatedly adds the color farthest from its nearest selected one.
 * The first color wins a tie.
 * @param {number[][]} labColors - Lab colors to select from
 * @param {number} selectCount - Number of colors to select
 * @param {number} firstIndex - Index of the first selected color
 * @param {function} checkBudget - Called before every added color
 * @returns {{selected: number[], minDistance: number}} Selected indices and their minimum distance
 */
export function selectFarthest(labColors, selectCount, firstIndex, checkBudget) {
    const selected = [firstIndex];
    // Distance from each color to its nearest selected color; -1 once it is selected itself.
    const nearest = new Float64Array(labColors.length).fill(Infinity);
    let minDistance = Infinity;

    while (selected.length < selectCount) {
        checkBudget();
        const last = selected[selected.length - 1];
        nearest[last] = -1;
        let farthest = -1;
        let farthestIndex = 0;
        for (let i = 0; i < labColors.length; i++) {
            const distance = deltaE(labColors[last], labColors[i]);
            if (distance < nearest[i]) nearest[i] = distance;
            if (nearest[i] > farthest) {
                farthest = nearest[i];
                farthestIndex = i;
            }
        }
        minDistance = Math.min(minDistance, farthest);
        selected.push(farthestIndex);
    }
    return { selected, minDistance };
}

export function greedySelection(colors, selectCount, seed) {
    console.log('Starting Greedy calculation...');
    const start = performance.now();
    validateSelectionArgs(colors, selectCount);
    const checkBudget = createExecutionBudget('greedySelection');

    // Use seeded PRNG if seed is provided
    const prng = typeof seed === 'number' ? mulberry32(seed) : Math.random;
    const firstIndex = Math.floor(prng() * colors.length);
    const { selected } = selectFarthest(colors.map(rgb2lab), selectCount, firstIndex, checkBudget);

    checkBudget();
    return {
        colors: sortColors(selected.map(i => colors[i])),
        time: performance.now() - start
    };
}
