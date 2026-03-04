# Baku UI (experimental)
This folder holds Baku's web application. Its primary functions are:
- Listing all available pipelines
- Visualizing pipeline steps
- Providing description for each step

![Baku UI](static/baku_ui.png)

All commands and paths are relative to the repo's `src/ui` folder. Therefore before running any command, we need to navigate to the mentioned folder.


# Launching web app
The application can be launched in a container, debugged locally, or launched via a makefile.

Once the application launches, we may access http://localhost:5000/ (do not use http://127.0.0.1:5000, it doesn't work) and start interacting with the UI.

Google Auth is set to allow auth requests from localhost runing on port 5000. If there's a mismatch, Google Auth is going to complain about uri mismatch.

## Baku metadata database access configuration
The application connects to Baku's metadata database. For the app to successfully establish the connection, we need to configure its access credentials:
1. Copy `configs/credentials_example.yaml` to `configs/credentials_dev_eu.yaml`

   💡 If you don't need information from the live baku database, you can use a connection to the dev database of Baku. For this - using tz3 dev eu vpn - replace `host` and `database` with values
   you can get from `vault kv get databases/psql/baku/connection` and the `user` and `password`
   with values obtained through `vault kv get databases/psql/baku/baku/reader`

   See [Vault for Developers on Confluence](https://number26-jira.atlassian.net/wiki/spaces/NTD/pages/113096564/Vault+for+Developers) for instructions how to get access to vault in Dev.
2. Put in credentials for the Baku EU metadata database.


## Docker container
Docker container is the simplest and most straightforward way of launching the app.
Building and running the container is scripted in the `Makefile`. We would simply run (when connected to tz2 and tz2-plus-eu VPNs):
```bash
# EU
make build-run-dev-docker-eu
```


## Debugging
We're using a Python 3.8 for running the application in a docker container (We don't have 3.9 version available in Artifactory yet). For this reason, we advise using Python 3.8 locally, eventhough latest 3.9 should work just fine. 🙃

To setup the dev environment, we need to:
1. Install graphviz to the operating system:

    On Mac OS
    Install graphviz using brew
    ```bash
    brew install graphviz
    ```
    On Ubuntu
    Install graphviz using apt
    ```bash
    sudo apt-get install graphviz
    ```

2. Run scripted setup to create a virtual environment, activate it and install libraries:
```bash
make setup
```

### vscode
Baku UI dev workflow is independent from the rest of Baku. It's more than convenient to launch vscode from the ./ui folder:
1. From the repo's root navigate to `/src/ui`
2. Launch vscode from there using `code .`

To setup debugging in vscode, we need to create a new debugging configuration and specify launch arguments. Copy&paste of the following definition will do:
```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Python: Baku UI",
            "type": "python",
            "request": "launch",
            "program": "ui.py",
            "console": "integratedTerminal",
            "args": [
                "--config=configs/config_dev_eu.yaml",
                "--credentials=configs/credentials_dev_eu.yaml"]
        }
    ]
}
```

### Local run
Makefile activates the virtual environment for us and launches Baku UI with `--config` and `--credentials` parameters. This option is the least preferred as it neither provides debugging capability or simplicity of a container.
```bash
# EU
make run-dev-eu
```
