# Python Standard Library
import os
from datetime import datetime, timedelta

# Third Party Dependencies
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator


def generate_tree(startpath, max_depth=2):
    """
    Reproduces the behavior of the bash `tree` command and displays the PWD.
    """
    # Capture the present working directory and the absolute target path
    current_pwd = os.getcwd()
    absolute_startpath = os.path.abspath(startpath)

    # Initialize output list showing the PWD and the absolute root directory name
    output = [
        f"Present Working Directory (PWD): {current_pwd}",
        "--------------------------------------------------",
        f"{absolute_startpath}/",
    ]

    def walk(dir_path, current_depth, prefix):
        # Stop if we hit the maximum depth
        if current_depth > max_depth:
            return

        try:
            # Get directory contents, sorted (folders first, then files)
            entries = sorted(os.scandir(dir_path), key=lambda e: (not e.is_dir(), e.name.lower()))
        except PermissionError:
            output.append(prefix + "└── [Permission Denied]")
            return

        for i, entry in enumerate(entries):
            is_last = i == len(entries) - 1
            connector = "└── " if is_last else "├── "

            # Append the current item to the output
            output.append(f"{prefix}{connector}{entry.name}")

            # If it's a directory, recursively walk into it
            if entry.is_dir():
                extension = "    " if is_last else "│   "
                walk(entry.path, current_depth + 1, prefix + extension)

    # Start the recursive walk
    walk(absolute_startpath, current_depth=1, prefix="")

    # Join the list into a single string and print it to the Airflow logs
    result_string = "\n".join(output)
    print(result_string)

    return result_string


# Default arguments for the DAG
default_args = {
    "owner": "airflow",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=1),
}

with DAG(
    dag_id="Environment_Inspection_Dag",
    default_args=default_args,
    description="A simple DAG to inspect MWAA directory and python packages",
    start_date=datetime(2024, 1, 1),
    schedule=None,  # Set to None so it only runs when you manually trigger it
    catchup=False,
    tags=["debug", "inspection", "maintenance"],
) as dag:

    # Task 1: Print directory structure of /usr/local/airflow
    # It tries 'tree' first, and falls back to 'find' if 'tree' is missing
    list_files_task = PythonOperator(
        task_id="python_tree_airflow_directory",
        python_callable=generate_tree,
        op_kwargs={"startpath": "/usr/local/airflow", "max_depth": 2},
    )

    # Task 2: Print installed Python packages
    pip_freeze_task = BashOperator(
        task_id="print_pip_freeze",
        bash_command="pip freeze",
    )

    # Define the task execution order
    list_files_task >> pip_freeze_task
