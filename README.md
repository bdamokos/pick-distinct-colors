# Pick Distinct Colors

A library for analyzing and selecting maximally distinct colors. This package provides tools for working with colors in Lab color space, calculating color distances, and implementing various algorithms to select sets of colors that are maximally distinct from each other.

Available in both **JavaScript** (npm package) and **Python** implementations.

## Demo
![Demo site](docs/images/demo_site.png)

Check out the [live demo](https://bdamokos.github.io/pick-distinct-colors/) to see the algorithms in action and compare their results to find the best one for your needs or to directly get the colors you need.

![Example color selection output](docs/images/example_output.png)



## Features

- Unified `pickDistinctColors` function for easy color selection with any algorithm
- Deterministic color selection: pass a `seed` for reproducible results (default: 42)
- Convert colors between RGB and Lab color spaces
- Calculate deltaE (color difference) between colors
- Analyze color distributions in Lab space
- Multiple algorithms for selecting distinct colors:
  - Maximum Sum (Global & Sequential): Maximizes the sum of distances between all pairs
  - Exact Minimum: Finds colors with the maximum minimum distance
  - Greedy Selection: Fast algorithm that selects colors one by one
  - K-Means++: Clusters colors and selects representatives
  - Random Selection: Randomly selects colors (baseline algorithm)
  - Simulated Annealing: Probabilistic method good for escaping local optima
  - Genetic Algorithm: Population-based method for exploring multiple solutions
  - Particle Swarm: Swarm intelligence for continuous optimization
  - Ant Colony: Swarm intelligence for discrete optimization
  - Tabu Search: Local search with memory to avoid revisiting solutions

## Project Structure

```
pick-distinct-colors/
├── js/
│   ├── algorithms/           # Algorithm implementations
│   │   ├── maxSumDistances.js
│   │   ├── exactMinimum.js
│   │   ├── exactMaximum.js
│   │   ├── greedy.js
│   │   ├── kmeans.js
│   │   ├── random.js
│   │   ├── genetic.js
│   │   ├── particleSwarm.js
│   │   ├── antColony.js
│   │   ├── tabu.js
│   │   └── simulatedAnnealing.js
│   └── utils/               # Utility functions
│       ├── colorUtils.js    # Color space conversion & metrics
│       ├── timeUtils.js     # Performance timing
│       ├── plotUtils.js     # Visualization
│       ├── algorithmUtils.js # Algorithm helpers
│       ├── uiUtils.js       # UI functionality
│       ├── calculationUtils.js # Calculation helpers
│       └── importExportUtils.js # Import/export functions
├── css/
│   └── styles.css          # Application styles
└── index.html             # Main application page

## Language Implementations

### JavaScript (npm package)
The main implementation is available as an npm package with a web demo. See the sections below for JavaScript usage.

### Python Implementation
A complete Python port is available in the `python/` directory. See the [Python README](python/README.md) for installation and usage instructions.



## JavaScript Usage

### Basic Color Utilities

```javascript
import { rgb2lab, deltaE } from './js/utils/colorUtils.js';

// Convert RGB to Lab
const rgb = [255, 128, 0];
const lab = rgb2lab(rgb);
console.log(lab); // [65.48, 39.04, 67.14]

// Calculate color difference
const color1 = rgb2lab([255, 0, 0]);
const color2 = rgb2lab([0, 255, 0]);
const difference = deltaE(color1, color2);
console.log(difference); // 128.3
```

### Selecting Distinct Colors

#### Recommended: Unified API (with named arguments)

```javascript
import { pickDistinctColors } from 'pick-distinct-colors';

// Pick 8 maximally distinct colors using the default (greedy) algorithm and a fixed seed:
const { colors, time } = await pickDistinctColors({ count: 8, seed: 12345 });

// Pick 10 colors using a specific algorithm, custom pool size, and a seed:
const result = await pickDistinctColors({ count: 10, algorithm: 'maxSumDistancesGlobal', poolSize: 100, seed: 12345 });

// Pick 5 colors from a provided color pool using the genetic algorithm (seed is ignored if colors are provided):
const myColors = [ [255,0,0], [0,255,0], [0,0,255], [255,255,0], [0,255,255], [255,0,255] ];
const result2 = await pickDistinctColors({ count: 5, algorithm: 'geneticAlgorithm', colors: myColors, options: { populationSize: 50 } });
```

**Arguments:**
- `count` (number, required): Number of colors to select
- `algorithm` (string, optional): Algorithm name (default: 'greedy')
- `poolSize` (number, optional): Number of random colors to generate if no pool is provided (default: Math.max(count * 16, 128))
- `colors` (array, optional): Array of RGB colors to select from
- `options` (object, optional): Algorithm-specific options
- `seed` (number, optional): Seed for deterministic random color generation (default: 42)

> **Note:** The default pool size is chosen for best distinctiveness and speed. You can increase it for even more distinct palettes, at the cost of speed.
> If you use the same `count`, `algorithm`, `poolSize`, and `seed`, you will always get the same result. This makes color selection fully reproducible.
> 
> **Determinism:** By default, `pickDistinctColors` is deterministic (uses a default seed if none is provided). If you call the underlying algorithms directly (e.g., `greedySelection`, `geneticAlgorithm`), you can omit the `seed` parameter to get non-deterministic results, or provide a seed for reproducibility.

#### Computation limits

Algorithm tuning options must be finite numbers; numeric strings and other values requiring coercion are rejected.

Color-selection algorithms validate input sizes and enforce a two-second execution budget, including direct algorithm calls. The deadline is checked inside expensive loops; an over-budget call throws `RangeError` at the next checkpoint instead of returning a partial palette. Exact searches accept at most 1,000,000 combinations and also limit the estimated work of constructing and scoring them. `exactMinimum` skips combinations that cannot be the best, so it normally needs a small part of its time budget. Ant colony accounts for its nested candidate and selected-color scans.

These algorithms run synchronously, except for the browser worker used by `maxSumDistancesGlobal`. A server processing untrusted requests should also isolate computations in workers or processes and apply request quotas. The execution budget bounds selection calls.

JavaScript `calculateMetrics` and `findClosestPair` synchronously support at most 1,024 colors (523,776 unordered pairs per call). Larger palettes throw `RangeError` before RGB conversion. The browser applies the same limit to imports and to the combined imported/random palette before generating or analyzing it; rejected input leaves the previous palette and results available. Larger analyses are unsupported. This count limit does not bound import text parsing or other analysis utilities.

Browser rendering requires at least two colors in the combined palette. The random-color count must be a non-negative safe integer; number-input notation such as `1e3` means 1,000 colors. These browser checks do not change the helpers' empty/singleton results.

#### Legacy/Direct Algorithm Usage

```javascript
import { maxSumDistancesGlobal } from './js/algorithms/maxSumDistances.js';
import { exactMinimum } from './js/algorithms/exactMinimum.js';
import { greedySelection } from './js/algorithms/greedy.js';

// Generate some random colors
const initialColors = Array.from({ length: 100 }, () => [
  Math.floor(Math.random() * 256),
  Math.floor(Math.random() * 256),
  Math.floor(Math.random() * 256)
]);

// Using different algorithms
const result1 = maxSumDistancesGlobal(initialColors, 5);
const result2 = exactMinimum(initialColors.slice(0, 40), 5);
const result3 = greedySelection(initialColors, 5);
```

## Algorithm Comparison

| Algorithm | Time Complexity | Best For | Trade-offs |
|-----------|----------------|----------|------------|
| Maximum Sum Global | O(n choose k) | Optimal sum of distances | Very slow for large sets |
| Maximum Sum Sequential | O(n * k) | Balance of speed/quality | May miss global optimum |
| Exact Minimum | O(n choose k) at worst, usually far less | Maximum minimum distance | At most 1,000,000 combinations |
| Exact Maximum | O(n choose k) | Maximum distance | Very slow for large sets |
| Greedy | O(n * k) | Quick results | Local optimum only |
| K-Means++ | O(n * k * i) | Even distribution | Cluster-based, not distance-based |
| Random | O(k) | Baseline comparison | No optimization |
| Simulated Annealing | Variable | Escaping local optima | Results vary by parameters |
| Genetic Algorithm | O(p * g * k) | Complex spaces | Parameter-dependent |
| Particle Swarm | O(p * i * k) | Continuous spaces | Parameter tuning needed |
| Ant Colony | O(a * i * k) | Discrete spaces | Good for large sets |
| Tabu Search | O(i * k) | Avoiding local optima | Memory intensive |

Where:
- n: number of input colors
- k: number of colors to select
- i: iterations
- p: population size
- g: generations
- a: number of ants

## Development

### Setup

```bash
# Clone the repository
git clone https://github.com/bdamokos/pick-distinct-colors.git
cd pick-distinct-colors

# Install dependencies
npm install

# Start development server
npm run dev
```

### Build Tools

This project uses several build tools to ensure code quality and compatibility:

- **Rollup**: Module bundler that combines our JavaScript files into a single file, with tree-shaking to remove unused code
- **Babel**: Transpiles modern JavaScript to be compatible with older browsers
- **ESLint**: Checks code for potential errors and enforces consistent style
- **Prettier**: Formats code consistently

### Available Scripts

```bash
# Build for production
npm run build

# Run tests
npm test

# Lint code
npm run lint

# Format code
npm run format
```

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

# Alternatives
Check out the excellent [iwanthue](https://medialab.github.io/iwanthue/) project for a similar purpose.
