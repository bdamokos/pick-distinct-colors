export function formatExecutionTime(timeInMs) {
    if (timeInMs < 0.001) {
        const timeInNs = timeInMs * 1000000;
        return `${timeInNs.toFixed(0)}ns`;
    } else if (timeInMs < 1) {
        const timeInUs = timeInMs * 1000;
        return `${timeInUs.toFixed(1)}µs`;
    } else if (timeInMs < 1000) {
        return `${timeInMs.toFixed(2)}ms`;
    } else {
        return `${(timeInMs / 1000).toFixed(2)}s`;
    }
}
