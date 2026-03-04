# Baku automated tests

## Integration tests

The following structure is suggested to organize the integration tests.

```
src/
── tests/
  └── integration/
    └─ write_to_database_job/
      ├─ fixtures/
      │ ├─ db/
      │ └─ localstack/
      ├─ test_append.py
      └─ test_override.py
```
The structure above is an example for testing a module called `write_to_database_job` , the module contains the features `append` and `override` and both have their own test file.<br/>
The **fixtures** folder holds assets used during the setup of each test case.<br/>
After each test finishes running, any changes made in dependent databases or localstack should be reseted.


#### Using fixtures

Some helper functions are provided to load the fixtures and make sure the environment is reseted after the tests runs.
The helpers are defined in the following file:
```
src/
── tests/
  └── integration/
    └─ conftest.py
```
They are imported by default for all tests.<br/>
Just inject the fixture name as argument in the test case to use it.

The fixtures' path can be overriden in the helper methods to load fixtures.
By default the fixtures path points to a folder "fixtures" in the current path of the file which uses
the helper method.
Example:

```python
def test_append(
  setup_and_reset_db,
  setup_and_reset_localstack
):
  fixtures_path = 'tests/integration/write_to_database_job/fixtures'
  with setup_and_reset_db(schema="test_schema", fixtures_path=fixtures_path):
    with setup_and_reset_localstack(handler=s3_handler, fixtures_path=fixtures_path):
      # Test runs here

```
