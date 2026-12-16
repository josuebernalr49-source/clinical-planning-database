# Common tasks. On Windows run them from Git Bash, or use the plain commands in CONTRIBUTING.md.
PY ?= python

.PHONY: install lint format test cov build check docs sample case site demo notebook clean

install:
	$(PY) -m pip install -e ".[dev]"

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --fix .
	ruff format .

test:
	pytest

cov:
	pytest --cov --cov-report=term-missing

build:
	planning-db build

check: build
	planning-db check
	planning-db docs --check

docs: build
	planning-db docs

sample: build
	planning-db export csv --rows 12 --out data/sample

case: build
	planning-db case

site: build
	planning-db site
	$(PY) -m http.server --directory output/site

demo:
	planning-db demo

notebook: build
	jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb

clean:
	rm -rf .pytest_cache .ruff_cache .coverage coverage.xml htmlcov build dist output
