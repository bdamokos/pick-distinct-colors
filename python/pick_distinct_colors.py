"""
pick-distinct-colors: A Python implementation of algorithms for selecting maximally distinct colors.

This module provides various optimization algorithms for selecting a subset of colors
that maximizes the minimum distance between them in the CIELAB color space.
"""

import math
import random
import time
from typing import List, Tuple, Dict, Any, Optional

__version__ = '0.3.0'

MAX_GENERATED_POOL_SIZE = 1024
MAX_COLOR_POOL_SIZE = 4096
MAX_SELECT_COUNT = 256
MAX_EXACT_COMBINATIONS = 1_000_000
MAX_PAIRWISE_COLORS = 1024
MAX_METRICS_PAIRS = 1_000_000
MAX_POPULATION_SIZE = 500
MAX_GENERATIONS = 1000
MAX_PARTICLES = 200
MAX_ANTS = 200
MAX_ITERATIONS = 2000
MAX_ANNEALING_TEMPERATURE = 1_000_000
MAX_SEARCH_WORK_UNITS = 20_000_000
MAX_SEARCH_EXECUTION_SECONDS = 2


def _normalize_positive_int(value: Any, name: str, maximum: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    if value > maximum:
        raise ValueError(f"{name} must be less than or equal to {maximum}")
    return value


def _validate_rgb_color(color: Any) -> Tuple[int, int, int]:
    if not isinstance(color, (list, tuple)) or len(color) != 3:
        raise ValueError("each color must be an RGB triple")
    rgb = tuple(color)
    if not all(isinstance(component, int) and not isinstance(component, bool) and 0 <= component <= 255 for component in rgb):
        raise ValueError("RGB components must be integers between 0 and 255")
    return rgb


def _validate_color_pool(colors: List[Tuple[int, int, int]], max_colors: int = MAX_COLOR_POOL_SIZE) -> List[Tuple[int, int, int]]:
    if not isinstance(colors, (list, tuple)) or not colors:
        raise ValueError("colors must be a non-empty list of RGB triples")
    if len(colors) > max_colors:
        raise ValueError(f"colors must contain no more than {max_colors} entries")
    return [_validate_rgb_color(color) for color in colors]


def _validate_selection_args(
    colors: List[Tuple[int, int, int]],
    select_count: int,
    max_colors: int = MAX_COLOR_POOL_SIZE
) -> Tuple[List[Tuple[int, int, int]], int]:
    validated_colors = _validate_color_pool(colors, max_colors)
    select_count = _normalize_positive_int(select_count, "select_count", MAX_SELECT_COUNT)
    if select_count > len(validated_colors):
        raise ValueError("Cannot select more colors than available")
    return validated_colors, select_count


def _combinations_exceed_limit(n: int, k: int, limit: int) -> bool:
    if k < 0 or k > n:
        return False
    r = min(k, n - k)
    total = 1
    for i in range(1, r + 1):
        total = total * (n - r + i) // i
        if total > limit:
            return True
    return False


def _validate_exact_selection_args(
    colors: List[Tuple[int, int, int]],
    select_count: int
) -> Tuple[List[Tuple[int, int, int]], int]:
    colors, select_count = _validate_selection_args(colors, select_count)
    if _combinations_exceed_limit(len(colors), select_count, MAX_EXACT_COMBINATIONS):
        raise ValueError(f"exact algorithms are limited to {MAX_EXACT_COMBINATIONS} combinations")
    # Account for constructing each selection as well as scoring every pair.
    work_per_combination = select_count + select_count * (select_count - 1) // 2
    if _combinations_exceed_limit(len(colors), select_count,
                                 MAX_SEARCH_WORK_UNITS // work_per_combination):
        raise ValueError(f"exact_minimum estimated work must be less than or equal to {MAX_SEARCH_WORK_UNITS}")
    return colors, select_count


def _create_search_budget(name: str):
    deadline = time.monotonic() + MAX_SEARCH_EXECUTION_SECONDS

    def check_budget():
        if time.monotonic() >= deadline:
            raise ValueError(f"{name} exceeded its {MAX_SEARCH_EXECUTION_SECONDS}s execution budget")

    return check_budget


def _minimum_selection_distance(lab_colors, selection, check_budget) -> float:
    min_dist = float('inf')
    for i in range(len(selection) - 1):
        for j in range(i + 1, len(selection)):
            check_budget()
            dist = delta_e(lab_colors[selection[i]], lab_colors[selection[j]])
            min_dist = min(min_dist, dist)
    return min_dist


def _validate_pairwise_selection_args(
    colors: List[Tuple[int, int, int]],
    select_count: int
) -> Tuple[List[Tuple[int, int, int]], int]:
    return _validate_selection_args(colors, select_count, MAX_PAIRWISE_COLORS)


def rgb_to_lab(rgb: Tuple[int, int, int]) -> Tuple[float, float, float]:
    """Convert RGB color to CIELAB color space."""
    r, g, b = rgb[0] / 255, rgb[1] / 255, rgb[2] / 255
    
    # Gamma correction
    r = ((r + 0.055) / 1.055) ** 2.4 if r > 0.04045 else r / 12.92
    g = ((g + 0.055) / 1.055) ** 2.4 if g > 0.04045 else g / 12.92
    b = ((b + 0.055) / 1.055) ** 2.4 if b > 0.04045 else b / 12.92
    
    # Convert to XYZ
    x = (r * 0.4124 + g * 0.3576 + b * 0.1805) * 100
    y = (r * 0.2126 + g * 0.7152 + b * 0.0722) * 100
    z = (r * 0.0193 + g * 0.1192 + b * 0.9505) * 100
    
    # Normalize by illuminant D65
    x /= 95.047
    y /= 100
    z /= 108.883
    
    # Convert to LAB
    x = x ** (1/3) if x > 0.008856 else (7.787 * x) + 16/116
    y = y ** (1/3) if y > 0.008856 else (7.787 * y) + 16/116
    z = z ** (1/3) if z > 0.008856 else (7.787 * z) + 16/116
    
    L = (116 * y) - 16
    a = 500 * (x - y)
    b = 200 * (y - z)
    
    return L, a, b


def delta_e(lab_a: Tuple[float, float, float], lab_b: Tuple[float, float, float]) -> float:
    """Calculate CIE76 Delta E distance between two LAB colors."""
    delta_L = lab_a[0] - lab_b[0]
    delta_a = lab_a[1] - lab_b[1]
    delta_b = lab_a[2] - lab_b[2]
    return math.sqrt(delta_L ** 2 + delta_a ** 2 + delta_b ** 2)


def sort_colors(colors: List[Tuple[int, int, int]]) -> List[Tuple[int, int, int]]:
    """Sort colors by LAB values (L, then a, then b)."""
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    indices = list(range(len(colors)))
    
    # Sort by L (descending), then a (descending), then b (descending)
    indices.sort(key=lambda i: (-lab_colors[i][0], -lab_colors[i][1], -lab_colors[i][2]))
    
    return [colors[i] for i in indices]


def calculate_metrics(colors: List[Tuple[int, int, int]]) -> Dict[str, float]:
    """Calculate aggregates for RGB triples, limited to MAX_METRICS_PAIRS pairs."""
    if not isinstance(colors, (list, tuple)):
        raise ValueError("colors must be a list or tuple of RGB triples")
    color_count = len(colors)
    pair_count = color_count * (color_count - 1) // 2
    if pair_count > MAX_METRICS_PAIRS:
        raise ValueError(f"calculate_metrics is limited to {MAX_METRICS_PAIRS} pairs")
    lab_colors = [rgb_to_lab(_validate_rgb_color(rgb)) for rgb in colors]
    min_distance = float('inf')
    max_distance = 0.0
    total_distance = 0.0

    for i in range(color_count - 1):
        for j in range(i + 1, color_count):
            dist = delta_e(lab_colors[i], lab_colors[j])
            min_distance = min(min_distance, dist)
            max_distance = max(max_distance, dist)
            total_distance += dist
    
    if not pair_count:
        return {'min': 0, 'max': 0, 'avg': 0, 'sum': 0}
    
    return {
        'min': min_distance,
        'max': max_distance,
        'avg': total_distance / pair_count,
        'sum': total_distance
    }


def random_color() -> Tuple[int, int, int]:
    """Generate a random RGB color."""
    return (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))


def generate_random_colors(count: int) -> List[Tuple[int, int, int]]:
    """Generate a list of random RGB colors."""
    return [random_color() for _ in range(count)]


def generate_color_palette(total_colors: int = 30, 
                          custom_colors: Optional[List[Tuple[int, int, int]]] = None,
                          mode: str = 'replace') -> List[Tuple[int, int, int]]:
    """
    Generate a color palette, optionally incorporating custom colors.
    
    Args:
        total_colors: Number of random colors to generate
        custom_colors: Optional list of custom RGB colors to include
        mode: How to handle custom colors:
            - 'replace': Use only custom colors, ignore total_colors
            - 'append': Generate random colors AND add custom colors
            - 'mixed': Replace some random colors with custom colors
    
    Returns:
        List of RGB color tuples
    """
    if custom_colors is None:
        custom_colors = []
    
    if mode == 'replace' and custom_colors:
        # Use only the custom colors
        return custom_colors[:]
    
    elif mode == 'append':
        # Generate random colors and add custom colors
        random_colors = generate_random_colors(total_colors)
        return random_colors + custom_colors
    
    elif mode == 'mixed' and custom_colors:
        # Generate random colors, then replace some with custom colors
        random_colors = generate_random_colors(total_colors)
        
        # Replace up to len(custom_colors) random colors with custom ones
        num_to_replace = min(len(custom_colors), len(random_colors))
        
        # Replace from the beginning
        for i in range(num_to_replace):
            random_colors[i] = custom_colors[i]
        
        # If we have more custom colors than random colors, add the rest
        if len(custom_colors) > len(random_colors):
            random_colors.extend(custom_colors[len(random_colors):])
        
        return random_colors
    
    else:
        # Default: just generate random colors
        return generate_random_colors(total_colors)


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Convert hex color to RGB tuple."""
    hex_color = hex_color.lstrip('#')
    if len(hex_color) != 6:
        raise ValueError(f"Invalid hex color: {hex_color}")
    
    try:
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    except ValueError:
        raise ValueError(f"Invalid hex color: {hex_color}")


def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    """Convert RGB tuple to hex color string."""
    return '#' + ''.join(f'{c:02x}' for c in rgb)


def parse_color_string(color_str: str) -> Tuple[int, int, int]:
    """
    Parse a color string in various formats to RGB tuple.
    
    Supports:
    - Hex: #RRGGBB or RRGGBB
    - RGB function: rgb(r,g,b) or RGB(r,g,b)
    - Comma-separated: r,g,b
    - Space-separated: r g b
    """
    color_str = color_str.strip()
    
    # Hex format
    if color_str.startswith('#') or (len(color_str) == 6 and all(c in '0123456789abcdefABCDEF' for c in color_str)):
        return hex_to_rgb(color_str)
    
    # RGB function format
    if color_str.lower().startswith('rgb(') and color_str.endswith(')'):
        rgb_values = color_str[4:-1].split(',')
        if len(rgb_values) == 3:
            try:
                rgb_tuple = tuple(int(v.strip()) for v in rgb_values)
                if all(0 <= c <= 255 for c in rgb_tuple):
                    return rgb_tuple
            except ValueError:
                pass
    
    # Comma or space separated
    for separator in [',', ' ']:
        if separator in color_str:
            rgb_values = color_str.split(separator)
            if len(rgb_values) == 3:
                try:
                    rgb_tuple = tuple(int(v.strip()) for v in rgb_values)
                    if all(0 <= c <= 255 for c in rgb_tuple):
                        return rgb_tuple
                except ValueError:
                    pass
    
    raise ValueError(f"Could not parse color string: {color_str}")


def parse_color_list(color_text: str) -> List[Tuple[int, int, int]]:
    """
    Parse a text containing multiple colors in various formats.
    
    Supports:
    - One color per line in any supported format
    - JavaScript array format: [[r,g,b], [r,g,b], ...]
    - JSON array format: [[r,g,b], [r,g,b], ...]
    """
    color_text = color_text.strip()
    colors = []
    
    # Try to parse as JSON/JavaScript array first
    if color_text.startswith('[') and color_text.endswith(']'):
        try:
            import json
            # Try parsing as JSON
            parsed = json.loads(color_text)
            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, list) and len(item) == 3:
                        colors.append(_validate_rgb_color(item))
                return colors
        except json.JSONDecodeError:
            pass
        
        # Try parsing as JavaScript array (without JSON)
        try:
            # Remove brackets and split by arrays
            inner = color_text[1:-1]
            # Simple parsing for [[r,g,b], [r,g,b]] format
            import re
            matches = re.findall(r'\[(\d+),\s*(\d+),\s*(\d+)\]', inner)
            for match in matches:
                colors.append(_validate_rgb_color(tuple(int(v) for v in match)))
            if colors:
                return colors
        except ValueError:
            raise
        except Exception:
            pass
    
    # Parse line by line
    lines = color_text.split('\n')
    for line in lines:
        line = line.strip()
        if line:  # Skip empty lines
            try:
                color = parse_color_string(line)
                colors.append(color)
            except ValueError:
                # Skip invalid lines
                continue
    
    return colors


def _select_farthest(lab_colors, select_count, first_index, check_budget=lambda: None) -> Tuple[List[int], float]:
    """
    Start from one color and repeatedly add the color farthest from its nearest selected one.
    The first color wins a tie. Returns the selected indices and their minimum distance.
    """
    selected = [first_index]
    # Distance from each color to its nearest selected color; -1 once it is selected itself.
    nearest = [float('inf')] * len(lab_colors)
    min_distance = float('inf')
    while len(selected) < select_count:
        check_budget()
        last = selected[-1]
        last_lab = lab_colors[last]
        nearest[last] = -1.0
        distances = [delta_e(last_lab, lab) for lab in lab_colors]
        nearest = [new if new < old else old for new, old in zip(distances, nearest)]
        farthest = max(nearest)
        min_distance = min(min_distance, farthest)
        selected.append(nearest.index(farthest))
    return selected, min_distance


def greedy_selection(colors: List[Tuple[int, int, int]], select_count: int, settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Greedy algorithm that selects colors with maximum minimum distance to already selected colors.
    """
    if settings is None:
        settings = {}
    colors, select_count = _validate_selection_args(colors, select_count)
    prng = random.Random(settings["seed"]) if "seed" in settings else random
    start_time = time.time()
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    
    # Select first color randomly
    first_index = prng.randint(0, len(colors) - 1)
    selected, _ = _select_farthest(lab_colors, select_count, first_index)
    
    selected_colors = [colors[i] for i in selected]
    return {
        'colors': sort_colors(selected_colors),
        'time': (time.time() - start_time) * 1000  # Convert to milliseconds
    }


def max_sum_distances_global(colors: List[Tuple[int, int, int]], select_count: int,
                            _settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Select colors with highest total distances to all other colors.
    """
    colors, select_count = _validate_pairwise_selection_args(colors, select_count)
    start_time = time.time()
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    
    # Calculate total distances from each color to all others
    total_distances = []
    for i in range(len(colors)):
        total_dist = sum(delta_e(lab_colors[i], lab_colors[j]) 
                        for j in range(len(colors)) if i != j)
        total_distances.append((i, total_dist))
    
    # Sort by total distance (descending) and select top colors
    total_distances.sort(key=lambda x: x[1], reverse=True)
    selected_indices = [idx for idx, _ in total_distances[:select_count]]
    selected_colors = [colors[i] for i in selected_indices]
    
    return {
        'colors': sort_colors(selected_colors),
        'time': (time.time() - start_time) * 1000
    }


def max_sum_distances_sequential(colors: List[Tuple[int, int, int]], select_count: int, settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Sequentially select colors with maximum sum of distances to already selected colors.
    """
    if settings is None:
        settings = {}
    colors, select_count = _validate_selection_args(colors, select_count)
    prng = random.Random(settings["seed"]) if "seed" in settings else random
    start_time = time.time()
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    selected = []
    available = list(range(len(colors)))
    
    def calculate_total_distance(index: int) -> float:
        return sum(delta_e(lab_colors[index], lab_colors[sel_idx]) for sel_idx in selected)
    
    # Select first color randomly
    first_idx = prng.randint(0, len(available) - 1)
    selected.append(available.pop(first_idx))
    
    # Select remaining colors
    while len(selected) < select_count:
        best_idx = 0
        best_distance = -float('inf')
        
        for i, idx in enumerate(available):
            total_distance = calculate_total_distance(idx)
            if total_distance > best_distance:
                best_distance = total_distance
                best_idx = i
        
        selected.append(available.pop(best_idx))
    
    selected_colors = [colors[i] for i in selected]
    return {
        'colors': sort_colors(selected_colors),
        'time': (time.time() - start_time) * 1000
    }


def simulated_annealing(colors: List[Tuple[int, int, int]], select_count: int, settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Simulated annealing optimization for color selection.
    """
    if settings is None:
        settings = {}
    colors, select_count = _validate_selection_args(colors, select_count)
    max_iterations = _normalize_positive_int(settings.get('maxIterations', 1000), 'maxIterations', MAX_ITERATIONS)
    initial_temp = settings.get('initialTemp', 1000)
    cooling_rate = settings.get('coolingRate', 0.995)
    min_temp = settings.get('minTemp', 0.1)

    for name, value in (('initialTemp', initial_temp), ('minTemp', min_temp)):
        # Check the range without converting arbitrarily large integers to float.
        if type(value) not in (int, float) or not 0 < value <= MAX_ANNEALING_TEMPERATURE:
            raise ValueError(f"{name} must be a finite int or float greater than 0 and less than or equal to {MAX_ANNEALING_TEMPERATURE}")
    if type(cooling_rate) not in (int, float) or not 0 < cooling_rate < 1:
        raise ValueError("coolingRate must be a finite int or float greater than 0 and less than 1")
    if min_temp > initial_temp:
        raise ValueError("minTemp must be less than or equal to initialTemp")

    prng = random.Random(settings["seed"]) if "seed" in settings else random
    start_time = time.time()
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    
    def calculate_fitness(selection: List[int]) -> float:
        min_dist = float('inf')
        for i in range(len(selection) - 1):
            for j in range(i + 1, len(selection)):
                dist = delta_e(lab_colors[selection[i]], lab_colors[selection[j]])
                min_dist = min(min_dist, dist)
        return min_dist
    
    # Generate initial solution
    current_solution = prng.sample(range(len(colors)), select_count)
    current_fitness = calculate_fitness(current_solution)
    
    best_solution = current_solution[:]
    best_fitness = current_fitness
    
    temperature = initial_temp
    
    # Main loop
    for i in range(max_iterations):
        if temperature <= min_temp:
            break
            
        # Generate neighbor by swapping one selected color with an unselected one
        neighbor_solution = current_solution[:]
        swap_index = prng.randint(0, select_count - 1)
        available_indices = [i for i in range(len(colors)) if i not in current_solution]
        new_index = prng.choice(available_indices)
        neighbor_solution[swap_index] = new_index
        
        neighbor_fitness = calculate_fitness(neighbor_solution)
        
        # Decide if we should accept the neighbor
        delta = neighbor_fitness - current_fitness
        if delta > 0 or prng.random() < math.exp(delta / temperature):
            current_solution = neighbor_solution
            current_fitness = neighbor_fitness
            
            if current_fitness > best_fitness:
                best_solution = current_solution[:]
                best_fitness = current_fitness
        
        temperature *= cooling_rate
    
    selected_colors = [colors[i] for i in best_solution]
    return {
        'colors': sort_colors(selected_colors),
        'time': (time.time() - start_time) * 1000
    }


def kmeans_plus_plus_selection(colors: List[Tuple[int, int, int]], select_count: int, settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    K-means++ initialization for color selection.
    """
    if settings is None:
        settings = {}
    colors, select_count = _validate_selection_args(colors, select_count)
    prng = random.Random(settings["seed"]) if "seed" in settings else random
    start_time = time.time()
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    
    def min_distance_to_centers(point: int, centers: List[int]) -> float:
        if not centers:
            return float('inf')
        return min(delta_e(lab_colors[point], lab_colors[center]) for center in centers)
    
    # Select initial center randomly
    selected = [prng.randint(0, len(colors) - 1)]
    
    # Select remaining centers using k-means++ initialization
    while len(selected) < select_count:
        distances = []
        for i in range(len(colors)):
            if i in selected:
                distances.append(0)
            else:
                dist = min_distance_to_centers(i, selected)
                distances.append(dist * dist)  # Square distances for k-means++
        
        total = sum(distances)
        if total == 0:
            # All remaining colors have zero distance, select randomly
            available = [i for i in range(len(colors)) if i not in selected]
            selected.append(prng.choice(available))
        else:
            random_val = prng.random() * total
            selected_index = 0
            
            while random_val > 0 and selected_index < len(distances):
                if selected_index not in selected:
                    random_val -= distances[selected_index]
                if random_val > 0:
                    selected_index += 1
            
            selected.append(selected_index)
    
    selected_colors = [colors[i] for i in selected]
    return {
        'colors': sort_colors(selected_colors),
        'time': (time.time() - start_time) * 1000
    }


def genetic_algorithm(colors: List[Tuple[int, int, int]], select_count: int, settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Genetic algorithm for color selection optimization.
    """
    if settings is None:
        settings = {}
    colors, select_count = _validate_selection_args(colors, select_count)
    prng = random.Random(settings["seed"]) if "seed" in settings else random
    start_time = time.time()
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    population_size = _normalize_positive_int(settings.get('populationSize', 100), 'populationSize', MAX_POPULATION_SIZE)
    generations = _normalize_positive_int(settings.get('generations', 100), 'generations', MAX_GENERATIONS)
    mutation_rate = settings.get('mutationRate', 0.1)
    
    def calculate_fitness(selection: List[int]) -> float:
        min_dist = float('inf')
        for i in range(len(selection) - 1):
            for j in range(i + 1, len(selection)):
                dist = delta_e(lab_colors[selection[i]], lab_colors[selection[j]])
                min_dist = min(min_dist, dist)
        return min_dist
    
    # Generate initial population
    population = []
    for _ in range(population_size):
        individual = prng.sample(range(len(colors)), select_count)
        population.append(individual)
    
    best_solution = population[0]
    best_fitness = calculate_fitness(best_solution)
    
    # Main loop
    for generation in range(generations):
        # Calculate fitness for each solution
        fitnesses = [calculate_fitness(individual) for individual in population]
        
        # Update best solution
        max_fitness_index = fitnesses.index(max(fitnesses))
        if fitnesses[max_fitness_index] > best_fitness:
            best_solution = population[max_fitness_index][:]
            best_fitness = fitnesses[max_fitness_index]
        
        # Create new population through selection and crossover
        new_population = []
        
        while len(new_population) < population_size:
            # Tournament selection
            tournament1 = [prng.randint(0, population_size - 1) for _ in range(3)]
            tournament2 = [prng.randint(0, population_size - 1) for _ in range(3)]
            
            parent1_idx = max(tournament1, key=lambda i: fitnesses[i])
            parent2_idx = max(tournament2, key=lambda i: fitnesses[i])
            
            parent1 = population[parent1_idx]
            parent2 = population[parent2_idx]
            
            # Crossover
            crossover_point = prng.randint(0, select_count - 1)
            child = list(set(parent1[:crossover_point] + parent2[crossover_point:]))
            
            # Fill up with random colors if needed
            while len(child) < select_count:
                available = [i for i in range(len(colors)) if i not in child]
                child.append(prng.choice(available))
            
            child = child[:select_count]  # Ensure exact size
            
            # Mutation
            if prng.random() < mutation_rate:
                mutation_index = prng.randint(0, select_count - 1)
                available = [i for i in range(len(colors)) if i not in child]
                if available:
                    child[mutation_index] = prng.choice(available)
            
            new_population.append(child)
        
        population = new_population
    
    selected_colors = [colors[i] for i in best_solution]
    return {
        'colors': sort_colors(selected_colors),
        'time': (time.time() - start_time) * 1000
    }


def particle_swarm_optimization(colors: List[Tuple[int, int, int]], select_count: int, settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Particle Swarm Optimization for color selection.
    """
    if settings is None:
        settings = {}
    colors, select_count = _validate_selection_args(colors, select_count)
    prng = random.Random(settings["seed"]) if "seed" in settings else random
    start_time = time.time()
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    num_particles = _normalize_positive_int(settings.get('numParticles', 30), 'numParticles', MAX_PARTICLES)
    max_iterations = _normalize_positive_int(settings.get('iterations', settings.get('psoIterations', 100)), 'iterations', MAX_ITERATIONS)
    w = settings.get('inertiaWeight', 0.7)
    c1 = settings.get('cognitiveWeight', 1.5)
    c2 = settings.get('socialWeight', 1.5)
    
    def calculate_fitness(selection: List[int]) -> float:
        min_dist = float('inf')
        for i in range(len(selection) - 1):
            for j in range(i + 1, len(selection)):
                dist = delta_e(lab_colors[selection[i]], lab_colors[selection[j]])
                min_dist = min(min_dist, dist)
        return min_dist
    
    # Initialize particles
    particles = []
    for _ in range(num_particles):
        position = prng.sample(range(len(colors)), select_count)
        particle = {
            'position': position,
            'velocity': [0] * select_count,
            'best_position': position[:],
            'best_fitness': calculate_fitness(position)
        }
        particles.append(particle)
    
    global_best_position = particles[0]['best_position'][:]
    global_best_fitness = particles[0]['best_fitness']
    
    # Find initial global best
    for particle in particles:
        if particle['best_fitness'] > global_best_fitness:
            global_best_position = particle['best_position'][:]
            global_best_fitness = particle['best_fitness']
    
    # Main loop
    for iteration in range(max_iterations):
        for particle in particles:
            # Calculate fitness
            fitness = calculate_fitness(particle['position'])
            
            # Update particle's best
            if fitness > particle['best_fitness']:
                particle['best_position'] = particle['position'][:]
                particle['best_fitness'] = fitness
                
                # Update global best
                if fitness > global_best_fitness:
                    global_best_position = particle['position'][:]
                    global_best_fitness = fitness
            
            # Update velocity and position (simplified discrete version)
            for i in range(select_count):
                r1 = prng.random()
                r2 = prng.random()
                
                # Simplified velocity update for discrete space
                if prng.random() < 0.5:  # Random component for exploration
                    available = [j for j in range(len(colors)) if j not in particle['position']]
                    if available:
                        particle['position'][i] = prng.choice(available)
    
    selected_colors = [colors[i] for i in global_best_position]
    return {
        'colors': sort_colors(selected_colors),
        'time': (time.time() - start_time) * 1000
    }


def ant_colony_optimization(colors: List[Tuple[int, int, int]], select_count: int, settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Ant Colony Optimization for color selection.
    """
    if settings is None:
        settings = {}
    colors, select_count = _validate_pairwise_selection_args(colors, select_count)
    prng = random.Random(settings["seed"]) if "seed" in settings else random
    start_time = time.time()
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    num_ants = _normalize_positive_int(settings.get('numAnts', 20), 'numAnts', MAX_ANTS)
    max_iterations = _normalize_positive_int(settings.get('acoIterations', settings.get('iterations', 100)), 'acoIterations', MAX_ITERATIONS)
    evaporation_rate = settings.get('evaporationRate', 0.1)
    alpha = settings.get('pheromoneImportance', 1)
    beta = settings.get('heuristicImportance', 2)
    
    # Initialize pheromone trails
    pheromones = [1.0] * len(colors)
    
    # Calculate heuristic information (distances between colors)
    distances = [[0.0] * len(colors) for _ in range(len(colors))]
    for i in range(len(colors)):
        for j in range(i + 1, len(colors)):
            distance = delta_e(lab_colors[i], lab_colors[j])
            distances[i][j] = distance
            distances[j][i] = distance
    
    best_solution = None
    best_fitness = -float('inf')
    
    # Main ACO loop
    for iteration in range(max_iterations):
        solutions = []
        
        # Each ant constructs a solution
        for ant in range(num_ants):
            available = list(range(len(colors)))
            solution = []
            
            # Randomly select first color
            first_index = prng.randint(0, len(available) - 1)
            solution.append(available.pop(first_index))
            
            # Select remaining colors
            while len(solution) < select_count and available:
                # Calculate probabilities for each available color
                probabilities = []
                for i in available:
                    pheromone = pheromones[i] ** alpha
                    min_dist = min(distances[i][j] for j in solution) if solution else 1
                    heuristic = min_dist ** beta
                    probabilities.append(pheromone * heuristic)
                
                # Select next color using roulette wheel selection
                total = sum(probabilities)
                if total == 0:
                    selected_index = prng.choice(available)
                else:
                    random_val = prng.random() * total
                    selected_index = 0
                    
                    while random_val > 0 and selected_index < len(probabilities):
                        random_val -= probabilities[selected_index]
                        if random_val > 0:
                            selected_index += 1
                    
                    selected_index = available[min(selected_index, len(available) - 1)]
                
                solution.append(selected_index)
                available.remove(selected_index)
            
            solutions.append(solution)
        
        # Evaluate solutions and update best
        for solution in solutions:
            if len(solution) == select_count:
                fitness = min(delta_e(lab_colors[solution[i]], lab_colors[solution[j]])
                            for i in range(len(solution) - 1)
                            for j in range(i + 1, len(solution)))
                
                if fitness > best_fitness:
                    best_fitness = fitness
                    best_solution = solution
        
        # Update pheromones
        for i in range(len(pheromones)):
            pheromones[i] *= (1 - evaporation_rate)
        
        # Add new pheromones from solutions
        for solution in solutions:
            if len(solution) == select_count:
                deposit = 1.0 / len(solution)
                for i in solution:
                    pheromones[i] += deposit
    
    if best_solution is None:
        best_solution = prng.sample(range(len(colors)), select_count)
    
    selected_colors = [colors[i] for i in best_solution]
    return {
        'colors': sort_colors(selected_colors),
        'time': (time.time() - start_time) * 1000
    }


def tabu_search(colors: List[Tuple[int, int, int]], select_count: int,
               settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Tabu Search for color selection optimization.
    """
    if settings is None:
        settings = {}
    colors, select_count = _validate_selection_args(colors, select_count)
    
    max_iterations = _normalize_positive_int(settings.get('maxIterations', settings.get('tabuIterations', 1000)), 'maxIterations', MAX_ITERATIONS)
    tabu_tenure = _normalize_positive_int(settings.get('tabuTenure', 5), 'tabuTenure', MAX_ITERATIONS)

    pair_count = select_count * (select_count - 1) // 2
    replacements = len(colors) - select_count
    # With no replacement, the first iteration scans membership and then stops.
    iterations = max_iterations if replacements else 1
    membership_work = select_count * len(colors) * select_count
    neighbor_work = select_count * replacements * (select_count + pair_count)
    # At most select_count moves are added per iteration and retained for tenure.
    move_work = select_count * (min(iterations, tabu_tenure) + 2)
    work = select_count + pair_count + iterations * (membership_work + neighbor_work + move_work)
    if work > MAX_SEARCH_WORK_UNITS:
        raise ValueError(f"tabu_search estimated work must be less than or equal to {MAX_SEARCH_WORK_UNITS}")

    start_time = time.time()
    check_budget = _create_search_budget('tabu_search')
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    check_budget()
    
    # Initialize solution
    current = list(range(select_count))
    best = current[:]
    best_fitness = _minimum_selection_distance(lab_colors, best, check_budget)
    
    # Tabu list implementation
    tabu_list = {}
    
    def get_move_key(old_color: int, new_color: int) -> str:
        return f"{old_color}-{new_color}"
    
    for iteration in range(max_iterations):
        check_budget()
        best_neighbor_solution = None
        best_neighbor_fitness = -float('inf')
        
        # Examine all possible moves
        for i in range(select_count):
            for j in range(len(colors)):
                check_budget()
                if j not in current:
                    move_key = get_move_key(current[i], j)
                    neighbor = current[:]
                    neighbor[i] = j
                    
                    fitness = _minimum_selection_distance(lab_colors, neighbor, check_budget)
                    
                    # Accept if better than current best neighbor and not tabu
                    # or if satisfies aspiration criterion (better than global best)
                    if ((fitness > best_neighbor_fitness and 
                         (move_key not in tabu_list or tabu_list[move_key] <= iteration)) or
                        fitness > best_fitness):
                        best_neighbor_solution = neighbor
                        best_neighbor_fitness = fitness
        
        if best_neighbor_solution is None:
            break
        
        # Update current solution
        current = best_neighbor_solution
        
        # Update best solution if improved
        if best_neighbor_fitness > best_fitness:
            best = current[:]
            best_fitness = best_neighbor_fitness
        
        # Update tabu list
        for i in range(select_count):
            move_key = get_move_key(current[i], best[i])
            tabu_list[move_key] = iteration + tabu_tenure
        
        # Clean expired tabu moves
        expired_keys = [key for key, expiration in tabu_list.items() if expiration <= iteration]
        for key in expired_keys:
            del tabu_list[key]
    
    selected_colors = [colors[i] for i in best]
    selected_colors = sort_colors(selected_colors)
    check_budget()
    return {
        'colors': selected_colors,
        'time': (time.time() - start_time) * 1000
    }


def _find_best_selection(lab_colors, select_count, check_budget) -> List[int]:
    """
    Find the selection with the largest minimum distance. Of equally good selections, return
    the first in index order.

    Selections are built one color at a time, in index order. A color is skipped as soon as it
    would bring the minimum distance down to the best one found so far, because no selection
    containing it could be better.
    """
    if select_count == 1:
        return [0]

    # The best selection is at least as good as a greedy one. Starting just below the greedy
    # minimum skips most selections, but still accepts the first one that only equals it.
    _, greedy_minimum = _select_farthest(lab_colors, select_count, 0, check_budget)
    best = greedy_minimum * (1 - 1e-12) if greedy_minimum > 0 else -1.0
    best_selection = []

    # candidates: the colors that can still follow, with their distance to the nearest selected one.
    def extend(selection, candidates, selection_minimum):
        nonlocal best, best_selection
        missing = select_count - len(selection)
        for i in range(len(candidates) - missing + 1):
            check_budget()
            index, distance = candidates[i]
            minimum = min(selection_minimum, distance)
            if minimum <= best:
                continue
            lab = lab_colors[index]
            followers = []
            for other, nearest in candidates[i + 1:]:
                distance = delta_e(lab, lab_colors[other])
                if nearest < distance:
                    distance = nearest
                if distance <= best:
                    continue
                if missing == 2:
                    best = min(minimum, distance)
                    best_selection = [*selection, index, other]
                    if minimum <= best:
                        break
                else:
                    followers.append((other, distance))
            if missing > 2:
                extend([*selection, index], followers, minimum)

    extend([], [(i, float('inf')) for i in range(len(lab_colors))], float('inf'))
    return best_selection


def exact_minimum(colors: List[Tuple[int, int, int]], select_count: int,
                 _settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Exact algorithm that finds the selection with the largest minimum distance.
    It skips combinations that cannot be the best, but its worst case is still exponential.
    """
    colors, select_count = _validate_exact_selection_args(colors, select_count)
    start_time = time.time()
    check_budget = _create_search_budget('exact_minimum')
    lab_colors = [rgb_to_lab(rgb) for rgb in colors]
    check_budget()
    
    best_selection = _find_best_selection(lab_colors, select_count, check_budget)
    selected_colors = [colors[i] for i in best_selection]
    selected_colors = sort_colors(selected_colors)
    check_budget()
    return {
        'colors': selected_colors,
        'time': (time.time() - start_time) * 1000
    }


# Convenience dictionary for algorithm access
ALGORITHMS = {
    'greedy': greedy_selection,
    'max_sum_global': max_sum_distances_global,
    'max_sum_sequential': max_sum_distances_sequential,
    'simulated_annealing': simulated_annealing,
    'kmeans_plus_plus': kmeans_plus_plus_selection,
    'genetic_algorithm': genetic_algorithm,
    'particle_swarm': particle_swarm_optimization,
    'ant_colony': ant_colony_optimization,
    'tabu_search': tabu_search,
    'exact_minimum': exact_minimum
}


def generate_n_colors(n: int, algorithm: str = 'greedy', 
                      settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Generate n*10 random colors and select the n most distinct ones.
    
    This is a convenience function that generates a large pool of random colors
    and then selects the most distinct subset from them.
    
    Args:
        n: Number of distinct colors to select
        algorithm: Algorithm to use for selection
        settings: Optional algorithm-specific settings
    
    Returns:
        Dictionary with 'colors' and 'time' keys
    """
    n = _normalize_positive_int(n, "n", MAX_SELECT_COUNT)
    if algorithm not in ALGORITHMS:
        raise ValueError(f"Unknown algorithm: {algorithm}. Available: {list(ALGORITHMS.keys())}")

    # Generate a bounded pool to keep convenience calls safe for API wrappers.
    pool_size = min(max(n * 16, 128), MAX_GENERATED_POOL_SIZE)
    if algorithm == 'exact_minimum':
        pool_size = max(n * 4, 20)
    color_pool = generate_random_colors(pool_size)
    
    # Select the n most distinct colors
    return select_distinct_colors(color_pool, n, algorithm, settings)


def select_distinct_colors(colors: List[Tuple[int, int, int]], 
                          select_count: int,
                          algorithm: str = 'greedy',
                          settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Main function to select distinct colors using the specified algorithm.
    
    Args:
        colors: List of RGB tuples [(r, g, b), ...]
        select_count: Number of colors to select
        algorithm: Algorithm name (see ALGORITHMS dict for options)
        settings: Optional algorithm-specific settings
    
    Returns:
        Dictionary with 'colors' and 'time' keys
    """
    if algorithm not in ALGORITHMS:
        raise ValueError(f"Unknown algorithm: {algorithm}. Available: {list(ALGORITHMS.keys())}")

    colors, select_count = _validate_selection_args(colors, select_count)
    return ALGORITHMS[algorithm](colors, select_count, settings)


def pick_distinct_colors(args=None, algorithm=None, pool_size=None, colors=None, options=None, seed=None):
    """
    Unified API for picking maximally distinct colors (matches JS version).

    Recommended usage (named arguments):
        pick_distinct_colors({
            'count': 8,
            'algorithm': 'greedy',
            'pool_size': 128,  # Optional, default: max(count * 16, 128)
            'colors': [(255,0,0), (0,255,0), ...],
            'options': {...},
            'seed': 42
        })

    Legacy positional usage is also supported for backward compatibility:
        pick_distinct_colors(8, 'greedy', 128, colors, options, seed)

    Args:
        args (dict or int): Options dict or count (legacy)
        algorithm (str): Algorithm name (legacy)
        pool_size (int): Pool size if generating random colors (legacy, default: max(count * 16, 128))
        colors (list): List of RGB tuples (legacy)
        options (dict): Algorithm-specific options (legacy)
        seed (int): Seed for deterministic random color generation (default: 42)

    Returns:
        dict: {'colors': [...], 'time': ...}
    """
    # Parse arguments
    if isinstance(args, dict):
        count = args.get('count')
        _algorithm = args.get('algorithm', 'greedy')
        _pool_size = args.get('pool_size')
        _colors = args.get('colors')
        _options = args.get('options')
        _seed = args.get('seed', 42)
    else:
        count = args
        _algorithm = algorithm or 'greedy'
        _pool_size = pool_size
        _colors = colors
        _options = options
        _seed = seed if seed is not None else 42
    if count is None:
        raise ValueError('count is required')
    count = _normalize_positive_int(count, 'count', MAX_SELECT_COUNT)
    if _algorithm not in ALGORITHMS:
        raise ValueError(f"Unknown algorithm: {_algorithm}. Available: {list(ALGORITHMS.keys())}")
    # Prepare color pool
    pool = _colors
    if not pool:
        if _pool_size is None:
            size = max(count * 4, 20) if _algorithm == 'exact_minimum' else min(max(count * 16, 128), MAX_GENERATED_POOL_SIZE)
        else:
            size = _normalize_positive_int(_pool_size, 'pool_size', MAX_GENERATED_POOL_SIZE)
        prng = random.Random(_seed)
        pool = [(prng.randint(0, 255), prng.randint(0, 255), prng.randint(0, 255)) for _ in range(size)]
    pool, count = _validate_selection_args(list(pool), count)
    return ALGORITHMS[_algorithm](pool, count, _options)
