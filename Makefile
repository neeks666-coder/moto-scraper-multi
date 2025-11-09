.PHONY: venv install scrape load demo clean

VENV=.venv
PY=$(VENV)/bin/python
PIP=$(VENV)/bin/pip

venv:
	python3 -m venv $(VENV)

install: venv
	. $(VENV)/bin/activate && $(PIP) install -r requirements.txt

scrape:
	. $(VENV)/bin/activate && $(PY) -m moto_scraper.cli scrape --brand honda --limit 5 --out ./out/records.jsonl

load:
	. $(VENV)/bin/activate && $(PY) -m moto_scraper.cli load --db ./out/quickref.db --in ./out/records.jsonl

demo: install scrape load

clean:
	rm -rf out __pycache__ */__pycache__
