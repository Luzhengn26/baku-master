# About
The `csv` extract pipelines are those which bring -- manually uploaded `csv` files from `s3://n26-etl/@data-uploads` namespace or via-service uploaded `csv` files in `s3://n26-etl/@data-services` namespace to the DWH

## Steps

- Install the requirements with the `./requirements/core-requirements.txt` file (skip this step if the python3 libraries are already setup in your local environment)
    ```bash
    pip3 install -r requirements/core-requirements.txt
    ```

- Create a `config.ini` file in the `automation` directory (find an example at `n26_csv_extracts/config.ini.example`)
    where the config stand as:
    - `s3_file_url`: the url of the the file in s3
    - `table_name`: target table name in the DWH
    - `delimiter`: verbose (must be inside double quotes `"` e.g. "," or "\t")
    - `region`: verbose
    - `owner` (optional): the pipeline owner who will take responsibility of the created pipeline
- Run the script as (if "," is the delimiter)
    ```bash
    python3 -m n26_csv_extracts --s3_file_url=s3://n26-etl-local/@data_uploads/bank/mpe_disputes_2022-06-09.csv --table_name=mpe_disputes --delimiter=\",\"
    ```
- Run the script as (if "\t" is the delimiter)
    ```bash
    python3 -m n26_csv_extracts --s3_file_url=s3://n26-etl-local/@data_uploads/bank/mpe_disputes_2022-06-09.csv --table_name=mpe_disputes --delimiter=\"\\t\"
    ```
- Once the pipeline is generated you'll have 4 files generated/modified: the pipeline file in `yaml` format, the `etl_reporting` table definition file in `sql.jinja2` format, the `public` view definition file in `sql.jinja2` format and in addition adding the public view definition in `pipelines/maintenance/redshift/public-schema/redshift-manage-public-schema-eu.yaml`
- you can always move the pipeline to different directories other than `./pipelines/n26-csv-extracts`

- Initially all the columns related to the public view in the `.sql.jinja` templated file will be commented out and you have to uncomment the columns carefully keeping in mind that uncommented columns should not have any personal customer information of `pii` data
