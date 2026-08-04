.PHONY: install lint test build demo

install:
	pip install -e ".[dev]"

lint:
	ruff check src tests

test:
	pytest

build:
	python -m build

demo:
	@python -m oaim init || true
	@python -m oaim add "user prefers pnpm over npm" --type preference --tags workflow
	@python -m oaim recall "package manager"
