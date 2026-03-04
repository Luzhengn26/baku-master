# Baku API
A root folder of Baku's Automation module. It enables to automate repetitive tasks, such as pipeline creation and schema evolution.

The module is writen in FlaskAPI. At this point, we're using FastAPI's `docs` url for interactions.

## Development and debugging a container (recommended)
The most practical way of development is using the local containeraized environment. For a detailed guide, refer to [README.md](https://github.com/n26/baku/blob/master/README.md#debugging), section `Using VSCode and containerized environment (recommended)` in the project root.


## Local development

### Python environment setup

Initiate and source Python environment:

```bash
python3 -m venv env
source ./env/bin/activate
```

Once in the environment, install libraries from the requiremetns.txt file:

```bash
pip3 install -r ../requirements/api-requirements.txt
```

### Run the application

#### Start the webserver.

```bash
bin/run
```

By default it will start on `http://127.0.0.1:8000`

Go to [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) to see a list of endpoints.

#### Run automated tests.

```bash
bin/test
```
