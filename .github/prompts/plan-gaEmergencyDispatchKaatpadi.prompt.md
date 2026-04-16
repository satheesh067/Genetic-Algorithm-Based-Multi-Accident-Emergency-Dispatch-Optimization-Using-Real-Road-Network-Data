## Plan: GA Emergency Dispatch – Kaatpadi (Google Maps API)

This project builds an intelligent emergency dispatch optimizer for Kaatpadi, Tamil Nadu. It uses **Google Maps API** for real-world travel times (including traffic), a **hand-written Genetic Algorithm** for optimal accident-to-hospital assignment, and **folium + matplotlib** for visualization. The modular structure under `src/` keeps it clean for academic submission.

The core strategy: call the Distance Matrix API **once** to build a cached time matrix, then run the GA entirely in-memory — keeping API usage minimal (well within the free tier at ~$0 total cost).

---

**Project Structure**

```
SCT_project/
├── config.py                    # API key, GA parameters, location data
├── data/
│   └── (auto-generated caches)
├── src/
│   ├── __init__.py
│   ├── data_extraction.py       # Google Maps API: hospitals, distance matrix, directions
│   ├── genetic_algorithm.py     # GA from scratch: population, fitness, selection, crossover, mutation
│   ├── greedy_baseline.py       # Nearest-hospital greedy assignment for comparison
│   └── visualization.py         # folium maps + matplotlib convergence/comparison plots
├── main.py                      # Orchestrator: extract → GA → compare → visualize
├── output/
│   ├── dispatch_map.html        # Interactive folium map
│   ├── convergence_plot.png     # GA fitness over generations
│   ├── comparison_chart.png     # GA vs Greedy bar chart
│   └── results.csv              # Final assignment table
├── requirements.txt
└── README.md
```

---

**Steps**

1. **Create config.py** — Store the API key, Kaatpadi center coordinates `(12.9734, 79.1369)`, GA parameters (population=100, generations=200, mutation_rate=0.1, crossover_rate=0.8, tournament_size=5, elitism_count=2), search radius for hospitals (10,000m), and the manually curated list of 12–15 accident-prone locations with names and lat/lng:
   - Katpadi Junction (Railway Station)
   - VIT Main Gate area
   - Katpadi–Vellore Main Road (NH48)
   - Sathuvachari Junction
   - Katpadi–Chitoor Road
   - Palar Bridge / Main Road
   - Tollgate Junction
   - Bagayam Junction
   - Saidapet Junction
   - Katpadi Bypass Road
   - Brindavan Junction
   - Katpadi Old Town Road
   _(These will be geocoded to precise coordinates via the Geocoding API in the extraction step.)_

2. **Create src/data_extraction.py** — Three main functions:
   - `discover_hospitals()` → Call Places API Nearby Search with `type="hospital"` around Katpadi center within 10 km radius. Return top 5–7 hospitals with name, coordinates. Cache results to `data/hospitals.json`.
   - `geocode_accident_zones()` → For each curated accident location name, call Geocoding API to get precise lat/lng. Cache to `data/accident_zones.json`.
   - `build_distance_matrix()` → Call Distance Matrix API in a **single batch request**: all accident locations as origins, all hospitals as destinations (e.g., 15×5 = 75 elements, well within Google's 100-element-per-request limit). Use `mode="driving"`, `departure_time=now` for **traffic-aware** travel times. Parse response to build a NumPy matrix of shape `(num_accidents, num_hospitals)` with values in **seconds**. Cache to `data/distance_matrix.json`. This is the **single most important API call** — done once, used by all GA generations.
   - `get_route_polyline(origin, destination)` → Call Directions API for a specific pair, decode the polyline, return list of lat/lng points for map visualization.

3. **Create src/genetic_algorithm.py** — Full GA implementation with NumPy:
   - `Chromosome` representation: 1D NumPy array of length `num_accidents`, each gene is a hospital index (0 to num_hospitals-1).
   - `initialize_population(pop_size, num_accidents, num_hospitals)` → Random integer arrays.
   - `fitness(chromosome, distance_matrix)` → Fitness is **maximized** while total response time is **minimized**:
     $$Fitness = -\sum_{i=1}^{n} d(A_i, H_{\text{chromosome}[i]})$$
     Where $A_i$ = accident location, $H_{\text{chromosome}[i]}$ = assigned hospital, $d$ = travel time in seconds.
   - `tournament_selection(population, fitnesses, tournament_size)` → Select parent via k-way tournament.
   - `uniform_crossover(parent1, parent2, crossover_rate)` → For each gene, randomly pick from either parent.
   - `mutate(chromosome, num_hospitals, mutation_rate)` → Each gene has `mutation_rate` probability of being reassigned to a random hospital. **Adaptive mutation**: if best fitness stagnates for 15+ generations, temporarily double mutation rate to escape local optima.
   - `run_ga(distance_matrix, params)` → Main loop: initialize → evaluate → for each generation: select parents, crossover, mutate, apply elitism (preserve top 2), track best fitness per generation, monitor stagnation for adaptive mutation. Return `best_chromosome`, `best_fitness`, `fitness_history[]`.

4. **Create src/greedy_baseline.py** — Simple nearest-hospital assignment:
   - `greedy_assign(distance_matrix)` → For each accident, pick the hospital with minimum travel time: `assignment[i] = argmin(distance_matrix[i])`. Return assignment array and total time.

5. **Create src/visualization.py** — Four visualization functions:
   - `plot_network_map(accidents, hospitals)` → folium map centered on Katpadi showing accident zones (red markers) and hospitals (green markers with cross icons) with popup info.
   - `plot_dispatch_map(accidents, hospitals, assignment, routes)` → Same base map + colored polylines connecting each accident to its assigned hospital. Different colors per hospital. Save as `output/dispatch_map.html`.
   - `plot_convergence(fitness_history)` → matplotlib line plot: Generation (x) vs Total Response Time in minutes (y). Save as `output/convergence_plot.png`.
   - `plot_comparison(ga_time, greedy_time)` → matplotlib grouped bar chart showing GA vs Greedy total response time + percentage improvement annotation. Save as `output/comparison_chart.png`.

6. **Create main.py** — Orchestrator script:
   - Step A: Call `geocode_accident_zones()` and `discover_hospitals()`.
   - Step B: Call `build_distance_matrix()`.
   - Step C: Run `greedy_assign()` → print greedy total time.
   - Step D: Run `run_ga()` → print GA best total time.
   - Step E: Compute improvement: $\frac{\text{Greedy} - \text{GA}}{\text{Greedy}} \times 100\%$.
   - Step F: Fetch route polylines for the best GA assignment (15 Directions API calls).
   - Step G: Generate all visualizations.
   - Step H: Save summary to `output/results.csv` (columns: Accident, Hospital Assigned, Travel Time, Method).
   - Print final summary table to console.

7. **Create requirements.txt** — `googlemaps`, `numpy`, `matplotlib`, `folium`, `pandas`, `polyline`.

8. **Create README.md** — Project title, description, setup instructions (install deps, set API key via environment variable), usage (`python main.py`), expected outputs, mathematical formulation, GA parameters table, direction assumption note ("Travel time is assumed identical in both directions"), traffic-aware mode note, and limitations section.

---

**Verification**

- Run `python main.py` end-to-end — should produce all 4 output files
- Check `output/dispatch_map.html` opens in browser showing Kaatpadi with correct markers and routes
- Verify GA total time ≤ Greedy total time (expected **1–8% improvement** — greedy nearest-hospital is already a strong heuristic for simple assignment; GA performs **equal or better**, not guaranteed large gains)
- Verify `output/convergence_plot.png` shows decreasing fitness over generations (convergence)
- Run 5 times to check stability — GA result should be consistent within ~5% variance
- Confirm total API calls: 1 Distance Matrix + 1 Places + ~15 Geocoding + ~15 Directions = ~32 calls (well within free tier)

---

**Decisions**

- **Google Maps API over OSM**: User requirement; gains traffic-aware travel times at the cost of no local graph (acceptable since Distance Matrix API provides all needed data)
- **Cache-first strategy**: All API responses cached to JSON — GA runs offline against cached matrix, minimizing API usage and cost
- **GA from scratch with NumPy**: Better demonstrates understanding for academic submission vs using DEAP
- **Manually curated accident zones**: More academically rigorous than random points; documented rationale for each location
- **API key via environment variable**: `config.py` reads from `os.environ["GOOGLE_MAPS_API_KEY"]` with a hardcoded fallback for convenience. README instructs: `set GOOGLE_MAPS_API_KEY=...` (Windows) or `export GOOGLE_MAPS_API_KEY=...` (Linux/Mac). `.gitignore` should exclude `config.py` if a fallback key is present.
- **5–7 hospitals, 12–15 accidents**: Tractable for GA while being realistic; chromosome length 12–15, gene space 5–7
- **Direction assumption**: Travel time is assumed identical in both directions (hospital→accident ≈ accident→hospital). This is stated explicitly in README and report. In practice, Google's Distance Matrix returns near-symmetric times for urban road networks.
- **Traffic-aware mode**: `departure_time="now"` is used in the Distance Matrix API call, incorporating real-time traffic estimates. This is documented and strengthens realism over static-weight approaches (e.g., OSMnx).

---

**Limitations** (to state in report/README)

- **No capacity constraints**: Hospital bed count, ambulance fleet size, and simultaneous dispatch limits are not modeled. Each hospital is assumed to have unlimited capacity.
- **No sequential routing**: Ambulances are assigned independently; no multi-stop or vehicle routing problem (VRP) formulation.
- **Symmetric travel time assumption**: Real one-way streets and turn restrictions may cause asymmetry not captured here.
- **Snapshot traffic data**: Travel times reflect traffic at the moment of the API call, not a time-of-day model.
- **GA vs Greedy margin**: For pure assignment problems without capacity constraints, greedy nearest-hospital is already near-optimal. GA improvement is typically 1–8%, not guaranteed to be large. The GA's value increases when capacity constraints or multi-objective functions are added (future work).
