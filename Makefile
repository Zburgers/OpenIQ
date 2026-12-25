.PHONY: help bootstrap-external r-smoke study-001 check-provenance

help:
	@echo "OpenIQ research tasks"
	@echo "  make bootstrap-external  Clone/pin open Git research sources locally"
	@echo "  make r-smoke             Load the R reference environment (after renv bootstrap)"
	@echo "  make study-001           Run Study 001 wrapper when implemented"
	@echo "  make check-provenance    Basic provenance-file presence checks"
	@echo "  make test-forms          Verify OMIB inputs and build private forms"
	@echo "  make iq                  Serve the sealed form on loopback"
	@echo "  make iq-dev              Serve the development form on loopback"
	@echo "  make app-test            Run the server tests using the dev form"
	@echo "  make form-check          Check the sealed form by hash, without showing items"

bootstrap-external:
	./scripts/bootstrap_external.sh

r-smoke:
	@if [ -f psychometrics/R/smoke_test.R ]; then Rscript psychometrics/R/smoke_test.R; else echo "psychometrics/R/smoke_test.R not bootstrapped yet"; exit 2; fi

study-001:
	@if [ -x studies/001-mars-replication/run.sh ]; then studies/001-mars-replication/run.sh; else echo "Study 001 runner not implemented yet; follow PROTOCOL.md"; exit 2; fi

check-provenance:
	./scripts/check_provenance.sh

.PHONY: test-forms iq iq-dev app-test form-check

APP_RUN = uv run --no-project

test-forms:
	$(APP_RUN) --with-editable ./app openiq-app build-forms

iq:
	$(APP_RUN) --with-editable ./app openiq-app serve

iq-dev:
	OPENIQ_FORM=dev $(APP_RUN) --with-editable ./app openiq-app serve

app-test: test-forms
	OPENIQ_FORM=dev $(APP_RUN) --with-editable './app[test]' pytest -c app/pyproject.toml app/tests -m "not sealed"

# Integrity of the sealed form. Compares hashes and counts, and never prints items.
form-check: test-forms
	$(APP_RUN) --with-editable './app[test]' pytest -c app/pyproject.toml app/tests -m sealed
