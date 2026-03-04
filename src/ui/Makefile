.ONESHELL:

setup:
	if [ ! -d "venv" ]; then python3 -m venv venv; fi
	. ./venv/bin/activate
	pip3 install -r requirements.txt

run-dev-eu:
	. ./venv/bin/activate
	python3 ui.py --config configs/config_dev_eu.yaml --credentials configs/credentials_dev_eu.yaml

clean:
	rm -rf venv

build-run-dev-docker-eu:
	docker stop baku-frontend-eu || true && docker rm baku-frontend-eu || true
	docker build --platform linux/amd64 -t baku_ui -f ./Dockerfile ./../
	docker run -it -p 5000:5000 -e "config=./configs/config_dev_eu.yaml" -e "credentials=./configs/credentials_dev_eu.yaml" --name baku-ui-eu baku_ui
