# Reproduce the demonstration of the note, stage by stage.
#
#   make env            create .venv with every library in the version of the reported run (requirements.lock)
#   make env-latest     the same, with the current versions of the secondary libraries
#   make small          offline smoke test on a synthetic input raster (minutes; what CI runs)
#   make grids          build both cell-space grids from open data (no model run)
#   make grid-10k       build only the 10.56 km grid (~77 k cells; ~1 min)
#   make grid-5k        build only the 5.28 km grid (~307 k cells; ~3 min, peak ~1 GB RAM)
#   make run-10k        grid + model on the 10.56 km grid only (~30 min); writes runs/br_10km
#   make run-5k         grid + model on the 5.28 km grid only (~2.5 h); writes runs/br_5km
#   make mapbiomas-10k  variant with MapBiomas as the land-use source (variants/mapbiomas/PROTOCOL.md)
#   make full           Brazil, from open data (needs network; the model run at 5.28 km is the heavy step, memory not yet measured)
#   make reproduce-10k  the reviewer's path: grid + model at 10.56 km (~40 min), then compare with the reported run
#   make check-reported audit the reported runs against acceptance.toml from their recorded metrics (seconds, no model run)
#   make verify         verify the experiment records of every run (hashes, versions)
#   make report         write results/table4.md from runs/*/metrics.json
#   make numbers        write results/manuscript_numbers_<label>.md (Table S2, forest loss, hashes) for each run
#   make test           unit tests of the scripts
#   make docker-build   build the container image (software fixed by digest and SHA-256; see Dockerfile)
#   make docker-small   `make small` inside the container; also docker-reproduce-10k and docker-full
#
# Variables: PY (python), SYN_SIZE (fine synthetic grid, default 60 x 60 cells of 5.28 km),
#            SYN_BLOCK (coarse grid = SYN_BLOCK x SYN_BLOCK fine cells, default 2),
#            PYTHON (interpreter that `make env` uses to create .venv; default python3, 3.12 or newer).
PY        ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
DISSCUBE  ?= $(if $(wildcard .venv/bin/disscube),.venv/bin/disscube,disscube)
SYN_SIZE  ?= 60
SYN_BLOCK ?= 2

.PHONY: env small grids grid-10k grid-5k run-10k run-5k reproduce-10k check-reported full verify report numbers test lint lock clean help

help:
	@sed -n '2,24p' Makefile

PYTHON ?= python3

# `make env` installs every library in the version of the reported run (requirements.lock), which needs Python 3.12 or newer.
# `make env-latest` fixes only disscube, disslucc and dissmodel and takes the current versions of the other libraries
# (Python 3.11 or newer): for a fork that wants to update them, not for repeating the note.
define check_python
	@$(PYTHON) -c 'import sys; v=sys.version_info; sys.exit(0 if v >= (3, $(1)) else "Python 3.$(1) or newer is needed, found " + sys.version.split()[0] + ". On Ubuntu use 24.04 (Python 3.12), or install python3.12 and run: make $@ PYTHON=python3.12")'
endef

.PHONY: env-latest
env:
	$(call check_python,12)
	$(PYTHON) -m venv --clear .venv && .venv/bin/pip install --no-deps -r requirements.lock && .venv/bin/pip check

env-latest:
	$(call check_python,11)
	$(PYTHON) -m venv --clear .venv && .venv/bin/pip install -r requirements-dev.txt

# ── small: synthetic, no downloads ───────────────────────────────────────────
small: data/synthetic_fine.tif data/synthetic_coarse.tif
	$(PY) scripts/check_input.py data/synthetic_fine.tif
	$(PY) scripts/check_input.py data/synthetic_coarse.tif
	$(PY) scripts/run_experiment.py --input data/synthetic_fine.tif   --label synthetic_fine
	$(PY) scripts/run_experiment.py --input data/synthetic_fine.tif   --label synthetic_fine_repeat
	$(PY) scripts/run_experiment.py --input data/synthetic_coarse.tif --label synthetic_coarse
	$(PY) scripts/check_run.py --run runs/synthetic_fine --repeat runs/synthetic_fine_repeat --coarse runs/synthetic_coarse
	$(MAKE) verify report

data/synthetic_fine.tif:
	$(PY) scripts/synth_input.py --out $@ --size $(SYN_SIZE)

data/synthetic_coarse.tif:
	$(PY) scripts/synth_input.py --out $@ --size $(SYN_SIZE) --block $(SYN_BLOCK)

# ── full: Brazil on the Brazil Data Cube grid ────────────────────────────────
# Stage 1-2: DisSCube catalogs the sources (fetched and checked by SHA-256) and derives the variables.
# Stage 3-4: the model, twice on the fine grid (determinism) and once on the coarse grid.
# acceptance.toml must be frozen (see the file) before the numbers are reported.
FINE   = br_5km
COARSE = br_10km

build/pipelines/br_%.toml: pipeline/grid/derivations.template.toml
	$(PY) scripts/render_pipeline.py --name br_$* --out $@

data/cube_br_%/.cataloged: pipeline/grid/sources.toml
	$(DISSCUBE) fetch pipeline/grid/sources.toml
	$(DISSCUBE) run pipeline/grid/sources.toml --workspace data/cube_br_$*
	touch $@

# keep the exported input raster even when the next step refuses it, so it can be inspected
.PRECIOUS: data/raw_br_%.tif

data/raw_br_%.tif: build/pipelines/br_%.toml data/cube_br_%/.cataloged
	$(DISSCUBE) run build/pipelines/br_$*.toml --workspace data/cube_br_$*
	mkdir -p data && $(DISSCUBE) export build/pipelines/br_$*.toml --workspace data/cube_br_$* --output $@

# cells without a complete set of bands (coast, borders, islands) leave the mask; see the .report.json
data/br_%.tif: data/raw_br_%.tif
	$(PY) scripts/complete_input.py $< $@
	$(PY) scripts/check_input.py $@

# build the grids only (stages 1-2 and the check), without running the model
grids: grid-10k grid-5k
grid-10k: data/br_10km.tif
grid-5k: data/br_5km.tif

# the reported run to compare with (hashes, metrics and logs of the release)
REPORTED ?= reported/v1.1.0

# one resolution at a time (no acceptance check: that needs the three runs of `make full`)
run-10k: data/br_10km.tif
	$(PY) scripts/run_experiment.py --input $< --label br_10km
run-5k: data/br_5km.tif
	$(PY) scripts/run_experiment.py --input $< --label br_5km

# the reviewer's path: the 10.56 km run, checked against the reported run (prints OK or DIFFERS)
reproduce-10k: data/br_10km.tif
	$(PY) scripts/run_experiment.py --input $< --label br_10km
	$(PY) scripts/verify_record.py runs/br_10km
	$(PY) scripts/check_expected.py --label br_10km --run runs/br_10km --reported $(REPORTED)

# audit of the record: the criteria of acceptance.toml on the reported metrics, without running anything
check-reported:
	$(PY) scripts/check_reported.py --reported $(REPORTED)

full: data/$(FINE).tif data/$(COARSE).tif
	$(PY) scripts/run_experiment.py --input data/$(FINE).tif   --label $(FINE)
	$(PY) scripts/run_experiment.py --input data/$(FINE).tif   --label $(FINE)_repeat
	$(PY) scripts/run_experiment.py --input data/$(COARSE).tif --label $(COARSE)
	$(PY) scripts/check_run.py --require-frozen --run runs/$(FINE) --repeat runs/$(FINE)_repeat --coarse runs/$(COARSE)
	$(MAKE) verify report

# ── verification and report ──────────────────────────────────────────────────
verify:
	@for d in runs/*/; do test -f $$d/metrics.json && $(PY) scripts/verify_record.py $$d || true; done; \
	for d in runs/*/; do test -f $$d/metrics.json && $(PY) scripts/verify_record.py $$d >/dev/null || exit 1; done

report:
	$(PY) scripts/report.py

# the numbers quoted in the manuscript (Table S2, forest loss, protected cells, hashes), one file per run
numbers:
	@for d in runs/*/; do l=$$(basename $$d); case $$l in *_repeat) continue;; esac; \
	test -f $$d/metrics.json && $(PY) scripts/manuscript_numbers.py --label $$l >/dev/null && echo results/manuscript_numbers_$$l.md || true; done

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check scripts tests

# pins every transitive dependency with hashes, on the machine that produced the results
lock:
	$(PY) -m pip freeze --exclude-editable > requirements.lock

# ── variant: another land-use source (variants/mapbiomas/PROTOCOL.md) ─────────
# Only the land-use block of the pipeline changes. The run is repeated to check that it gives the same file.
.PHONY: mapbiomas-grid mapbiomas-10k
MB = variants/mapbiomas

build/pipelines/mapbiomas_10km.toml: pipeline/grid/derivations.template.toml $(MB)/land_use.toml
	$(PY) scripts/render_pipeline.py --name br_10km --land-use $(MB)/land_use.toml --out $@

data/cube_mapbiomas_10km/.cataloged: pipeline/grid/sources.toml
	$(DISSCUBE) fetch pipeline/grid/sources.toml
	$(DISSCUBE) run pipeline/grid/sources.toml --workspace data/cube_mapbiomas_10km
	touch $@

.PRECIOUS: data/raw_mapbiomas_10km.tif data/named_mapbiomas_10km.tif
data/raw_mapbiomas_10km.tif: build/pipelines/mapbiomas_10km.toml data/cube_mapbiomas_10km/.cataloged
	$(DISSCUBE) run build/pipelines/mapbiomas_10km.toml --workspace data/cube_mapbiomas_10km
	$(DISSCUBE) export build/pipelines/mapbiomas_10km.toml --workspace data/cube_mapbiomas_10km --output $@

data/named_mapbiomas_10km.tif: data/raw_mapbiomas_10km.tif
	$(PY) $(MB)/prepare.py $< $@

data/mapbiomas_10km.tif: data/named_mapbiomas_10km.tif
	$(PY) scripts/complete_input.py $< $@
	$(PY) scripts/check_input.py $@

mapbiomas-grid: data/mapbiomas_10km.tif

mapbiomas-10k: data/mapbiomas_10km.tif
	mkdir -p results/mapbiomas
	$(PY) scripts/make_parameters.py --input $< --out results/mapbiomas/model.toml --derivation results/mapbiomas/parameters_derivation.json
	$(PY) scripts/run_experiment.py --input $< --label mapbiomas_10km --model results/mapbiomas/model.toml
	$(PY) scripts/run_experiment.py --input $< --label mapbiomas_10km_repeat --model results/mapbiomas/model.toml
	$(PY) scripts/verify_record.py runs/mapbiomas_10km
	$(PY) scripts/check_run.py --require-frozen --run runs/mapbiomas_10km --repeat runs/mapbiomas_10km_repeat

# ── the same targets inside the container (Dockerfile) ───────────────────────
# Outputs and downloads stay in container-output/, apart from those of a run without the container.
# PLATFORM is linux/amd64 on every computer, so that the hashes can be compared with the reported run.
IMAGE      ?= open-lucc-workflow:1.2.0
PLATFORM   ?= linux/amd64
DOCKER_OUT  = $(CURDIR)/container-output
DOCKER_RUN  = docker run --rm --platform $(PLATFORM) --user $$(id -u):$$(id -g) \
	$(foreach d,data build runs results,-v "$(DOCKER_OUT)/$(d):/work/$(d)") -v "$(DOCKER_OUT)/cache:/cache"

.PHONY: docker-build docker-versions docker-small docker-reproduce-10k docker-full
docker-build:
	docker build --platform $(PLATFORM) -t $(IMAGE) .
docker-versions:
	@mkdir -p $(foreach d,data build runs results cache,"$(DOCKER_OUT)/$(d)")
	$(DOCKER_RUN) --entrypoint python3 $(IMAGE) container/library_versions.py > "$(DOCKER_OUT)/results/library_versions.json"
	@cat "$(DOCKER_OUT)/results/library_versions.json"
docker-small docker-reproduce-10k docker-full: docker-%: docker-versions
	$(DOCKER_RUN) $(IMAGE) $*

clean:
	rm -rf runs/* build results data/synthetic_*.tif
