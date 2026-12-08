---
name: profilerun
description: Run the repeatable performance study for supernova selection/filter services and constellation caching.
---

# /profilerun

Run the focused service tests and a deterministic repeated-conversion profile to measure the effect of the constellation cache.

## Run

From the repository root, run:

```bash
python .github/skills/profilerun/scripts/profile_services.py --output-dir /tmp/getsupernovae-profilerun
```

The script:

1. Runs `tests/test_supernova_selection_service.py` and `tests/test_supernova_filter_service.py` under `cProfile`.
2. Profiles a cold conversion and repeated conversions of the same synthetic catalog using a temporary persistent cache.
3. Prints service-method self/cumulative timings and the number of `SkyCoord.get_constellation` calls.
4. Saves `service-tests.prof`, `constellation-cold.prof`, and `constellation-warm.prof` to the output directory.

Use distinct `--output-dir` values to preserve profiles from separate runs. `--catalog-size` and `--warm-iterations` can scale the repeated-conversion workload.

## Interpretation

- Compare cold and warm conversion profiles together. With caching, constellation lookups should occur once per name in the cold run and not again in the warm run. The runner uses a temporary cache so it cannot change the user's persistent cache.
- The service test profile is a regression/smoke profile with small test fixtures; it is not a production workload benchmark.
- `cProfile` is used because the workspace's selected interpreter is below Python 3.15, which the Pylance CPU sampler requires. If the selected interpreter becomes Python 3.15+, use `pylancePythonProfiling` CPU capture for a representative application workload, then inspect the metadata with `pylancePythonProfileExplorer`.
- Report the interpreter, workload size/iterations, test result, method timings, constellation call counts, and artifact paths. Do not infer production latency from the synthetic profile.
