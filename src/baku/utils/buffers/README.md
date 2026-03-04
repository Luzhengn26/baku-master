# Buffers

We introduced the idea of buffers in Baku to accumulate results in memory and flush them according to a set of configurations. Buffers are used in Baku jobs to allow them to work with a fixed amount of memory and also split the output in parts with limited size.

The PRs that first introduced this feature:
https://github.com/n26/baku/pull/1421
https://github.com/n26/baku/pull/1488

## RowBuffer:

The **RowBuffer** is the basic class that implements the logic of buffering. It holds the following properties:

-   *content*: A python array to store a list of objects in memory
-   *on_flush*: A callback function to be called when the RowBuffer reaches one of its limits.
-   *time_limit*: A [`timedelta`](https://docs.python.org/3/library/datetime.html#timedelta-objects) object.
-   *size_limit*: This limit considers [the size of the python object in memory](https://docs.python.org/3/library/sys.html#sys.getsizeof) for each row added in the buffer.
-   *count_limit*: The maximum number of rows the buffer will accumulate before flushing.
-   *auto_flush*: If `True`, the buffer will automatically flush when one of the limits is reached.

##### .add()
Use this method to add new content to the buffer. Every time this method is called it will append the content to the buffer and update the buffer metrics.

##### .flush()
Public method to manually flush the content of the Buffer. If the property *auto_flush* is set, it will be called automatically by the method `.add()` when one of the limits is reached.

## PartitionedBuffer:

The **PartitionedBuffer** has the same principle of the **RowBuffer**, accumulating data and having configurable limits of time, size and number of records. The major difference is that the **PartitionedBuffer** accually holds the reference for list of buffers and each time a new row is added to the **PartitionedBuffer**, it will delegate the buffering to the correct **RowBuffer**.
This class has the following properties:

-   *partition_time_limit*: A [`timedelta`](https://docs.python.org/3/library/datetime.html#timedelta-objects) object to be passed to the each underlaying RowBuffer.
-   *partition_size_limit*: The size limit to be passed to the each underlaying RowBuffer.
-   *partition_count_limit*: The maximum number of rows to be passed to the each underlaying RowBuffer.
-   *size_limit*: Setup a limit to all RowBuffers' sizes. If the total size of all Buffers reach this limit, the content will be flushed. It's a important property to control the overall usage of memory.

Before adding data to the **PartitionedBuffer** it's required to setup the partitions first, this will create an instance of RowBuffer for a given partition name and use it when a record is added to the buffer.

##### .setup_partition()
Creates a new instance of RowBuffer for a given partition name.

##### .add()
Add a new record to the correct **RowBuffer** based on a given partition name.

##### .flush()
Iterate over the **RowBuffers** that and flush those that can be flushed.

# Usage
```python
from baku.utils import PartitionedBuffer
from datetime import timedelta

buffer = PartitionedBuffer(
    size_limit=10,
    partition_time_limit=timedelta(seconds=10),
    partition_size_limit=10,
    partition_count_limit=2,
    auto_flush=True,
)

flush_callback = lambda content: print(f"Flushing... content: {content}")
buffer.setup_partition(
    partition_key="partition1",
    on_flush=flush_callback
)

buffer.add("partition1", "test")

>>> Flushing... content: ['test']
```

Having the content being flush in smaller chuncks can help to manage the overall usage of memory in the application and also help to set a better partitioning for the output of a large batch.

