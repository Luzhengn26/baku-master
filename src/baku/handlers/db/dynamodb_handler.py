# Python Standard Library
from functools import cached_property

# Third Party Dependencies
import boto3
from botocore.exceptions import ClientError

# Baku Dependencies
from baku.exceptions import BakuError
from baku.handlers.db import DBHandlerInterface

DEFAULT_SCAN_LIMIT = 100_000


class DynamoDBHandler(DBHandlerInterface):
    driver = "DynamoDB"

    def connect(self):
        return boto3.client(
            "dynamodb", region_name=self.kwargs.get("aws_region"), endpoint_url=self.kwargs.get("endpoint_url")
        )

    def close(self):
        self.client = None

    @cached_property
    def client(self):
        return self.connect()

    def get_key_schema(self, table_name: str):
        """Describe a DynamoDB table and format the results in a simple dict
        :param table_name: The name of the table

        :return: A dict with the KeySchema from Dynamo API where the key is the attribute name and the value is its type
        """
        table_definition = self.client.describe_table(TableName=table_name)["Table"]
        return {i["AttributeName"]: i["KeyType"] for i in table_definition["KeySchema"]}

    def get_key_by_type(self, key_schema: dict, key_type: str = "RANGE"):
        """Find the first attribute in KeySchema with type "RANGE" (for sort key) or "HASH" for partition key
        :param key_schema: Key schema of the table ( from describe_table call)
        :param key_type: Sort keys or type RANGE, and partition keys of type HASH

        :return: The name of the columns used as sort or partition key in a DynamoDB table.
        """
        return [k for k, v in key_schema.items() if v == key_type]

    def scan(
        self,
        table_name: str,
        index_name: str = "",
        exclusive_start_key: dict | None = None,
        limit: int = DEFAULT_SCAN_LIMIT,
        filter_expression: str = "",
        expression_attribute_names: dict | None = None,
        expression_attribute_values: dict | None = None,
        segment: int | None = None,
        total_segments: int | None = None,
    ):
        """
        Scans a table sequentially with optional filters.

        :param table_name: The name of the table
        :param index_name: The name an optional index to scan
        :param exclusive_start_key: Dictionary where values will define the starting point for scanning.
             It must have same size as table's key schema.
        :param limit: Maximum number of items to return
        Warning! Parallelization only works if multiple jobs are started
        (following two parameters define parallelism level).
        :param total_segments: Is used to parallelize scan function. Number is equal to number of workers for scan.
        :param segment: Unique segment to scan.

        :return: The list of items in the DynamoDB table and the latest evaluated key in the list of items.
        """
        try:
            args = {
                "TableName": table_name,
                "Limit": limit,
                "Select": "ALL_ATTRIBUTES",
                "ConsistentRead": True,
            }

            if index_name:
                args["IndexName"] = index_name

            if filter_expression and expression_attribute_names and expression_attribute_values:
                args["FilterExpression"] = filter_expression
                args["ExpressionAttributeNames"] = expression_attribute_names
                args["ExpressionAttributeValues"] = expression_attribute_values

            if segment and total_segments:
                args["Segment"] = segment
                args["TotalSegments"] = total_segments

            if exclusive_start_key:
                start_key = exclusive_start_key
            else:
                start_key = None

            key_schema = self.get_key_schema(table_name)

            done = False
            total_count = 0
            formatted_items = []
            last_evaluated_key = None

            while not done:
                if start_key:
                    args["ExclusiveStartKey"] = start_key

                response = self.client.scan(**args)
                items = response.get("Items", [])
                total_count += response.get("Count", 0)
                last_key = response.get("LastEvaluatedKey")

                if last_key:
                    done = total_count >= limit
                    start_key = last_key
                    last_evaluated_key = last_key
                else:
                    done = True
                    # TODO remove this part
                    # scan does not preserve the order of returned events even for sort key, so take the last one
                    last_item = {k: v for k, v in items[-1].items() if k in key_schema} if items else {}
                    last_evaluated_key = last_item or last_evaluated_key or start_key or exclusive_start_key

                # Loop through items to format them and find 'LastEvaluatedKey' if necessary.
                for item in items:
                    # Get only attribute names and its values.
                    formatted = {attr: next(iter(v.values())) for attr, v in item.items()}
                    formatted_items.append(formatted)

            return formatted_items, last_evaluated_key
        except ClientError as err:
            if err.response["Error"]["Code"] in ("ProvisionedThroughputExceededException", "ThrottlingException"):
                raise BakuError("Too many requests to DynamoDB. Consider slowing down.") from err
            else:
                raise err
