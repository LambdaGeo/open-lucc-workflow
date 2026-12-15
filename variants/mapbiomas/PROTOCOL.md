# Variant: land use from MapBiomas

Written and committed before the run. What is measured and what counts as success do not change after it.

## Question
Can the land-use source of the workflow be replaced by another open data set by changing the declaration only, with every
later stage still running and being verified? The test is about the workflow. The resulting map is not interpreted, is not
a projection and is not compared with observed change.

## What changes and what does not
| | Reported run (v1.1.0) | Variant |
|---|---|---|
| Land use, 2000 | LuccME-BR layer, about 100 km² pixels | MapBiomas collection 11, 30 m |
| Operator | `mean` of each class share | `percentage` of the codes of each class |
| Grid, drivers and mask | `pipeline/grid/` | the same files |
| Weights, allocation and scenario | `model/parameter_weights.toml`, `model/scenario.toml` | the same files |
| Constants of the potentials | computed from the input raster | computed from the new input raster by the same rule (`scripts/make_parameters.py`) |

The declaration that changes is `land_use.toml`, which groups the legend of collection 11 into the seven classes. The
grouping is a choice of this test. `prepare.py` gives the bands the names that the workflow reads and does not change
values.

## Criteria
1. **Classes complete.** The seven shares add to 1 in every cell with data (tolerance 1e-6, `prepare.py`).
2. **Input accepted.** `scripts/complete_input.py` removes at most 2% of the cells of the boundary (its default limit) and
   `scripts/check_input.py` finds no problem.
3. **Demand met.** The criterion (i) of `acceptance.toml`, unchanged: largest error of any class in any year at most
   1,000 km², in fewer than 3,000 iterations.
4. **Repeat identical.** The criterion (ii) of `acceptance.toml`, unchanged: the second run gives the same values.
5. **Record verified.** `scripts/verify_record.py` finds the checksums and versions of the record.

The criterion (iii) of `acceptance.toml` (two resolutions) does not apply, because only the 10.56 km grid is run.

## Reported without a threshold
Run time and peak memory of each stage, cells removed, iterations per year, initial area of each class, and the checksum
of the MapBiomas file, of the input raster and of the output.

## If a criterion fails
The result is reported as it is. The tolerance, the weights and the scenario were set with the other land-use source, so
the allocation may not converge with this one, and they are not adjusted. If criterion 1 fails, the missing code is added
to `land_use.toml` in a separate commit, the run is repeated and both facts are reported.

## Commands
```
make env
make mapbiomas-grid    # about 2 hours, needs the network and about 4 GB of memory
make mapbiomas-10k     # the model twice, about 40 minutes each
```
The chain was tested before this commit with an artificial map and artificial drivers, not with the real MapBiomas data.
