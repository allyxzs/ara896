.PHONY: test demo grafico serve assets check clean

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara896 demo

grafico:
	./bin/ara896 grafico assets/grafico.svg

serve:
	./bin/ara896 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara896 grafico /tmp/grafico-896.svg
	diff assets/grafico.svg /tmp/grafico-896.svg
	./bin/ara896 instalacao exemplo/instalacao.json > /dev/null
	./bin/ara896 wav exemplo/instalacao.json /tmp/paisagem-896.wav
	./bin/ara896 mapa exemplo/instalacao.json /tmp/mapa-896.svg

clean:
	find . -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
