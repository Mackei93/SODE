.PHONY: help install test run demo agents gates domains db-schema clean

help:
	@echo "SODE scaffold -- common tasks:"
	@echo "  make install    editable install + dev deps (pytest)"
	@echo "  make test       run the test suite"
	@echo "  make run        run one discovery cycle (expect honest zero)"
	@echo "  make demo       run with synthetic fixtures to see scoring/ranking"
	@echo "  make agents     list the 15 agent roles"
	@echo "  make gates      list the integrity gates"
	@echo "  make domains    list configured research domains"

install:
	python3 -m pip install -e ".[dev]"

test:
	python3 -m pytest -q

run:
	python3 -m sode.cli run

demo:
	python3 -m sode.cli run --demo

agents:
	python3 -m sode.cli agents

gates:
	python3 -m sode.cli gates

domains:
	python3 -m sode.cli domains

clean:
	rm -rf build dist src/*.egg-info .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
