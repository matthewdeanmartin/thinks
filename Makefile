.PHONY: test build serve

test:
	uv run --no-project python -m unittest discover -s tests

build:
	uv run --no-project python src/thinks/generate_own_feed.py _site

serve: build
	uv run --no-project python -m http.server -d _site 8000
