.PHONY: test mutants regen

test:
	python3 -m pytest -q

mutants:
	python3 scripts/mutants.py

regen:
	python3 -m poc.make_golden
	python3 -m design.solution_design intake/requirements.yaml
	python3 -m handoff.generate

.PHONY: selftest
selftest: mutants  ## planted-bug run: every planted bug must be caught
