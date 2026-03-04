"""File Extract Job."""

# Python Standard Library
import hashlib
import os
import pathlib
import re
import uuid
from collections.abc import Callable
from shutil import unpack_archive
from sys import getsizeof
from tempfile import NamedTemporaryFile, TemporaryDirectory

# Third Party Dependencies
from smart_open import open as smart_open

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.storage import StorageFileObject, StorageHandlerInterface
from baku.jobs import JobInterface
from baku.utils import append_run_time
from baku.utils.url import driver_url_mapping, get_templated_files_to_extract

S3_UNSAFE_CHARACTERS_PATTERN = r"[^a-zA-Z0-9\s!_\.\*\(\)'\-;\[\]]"


def _get_batch_id() -> str:
    """Get unique batch id."""
    return str(uuid.uuid4())


class ExtractFileJob(JobInterface):
    """
    Description:
    Job that finds and extracts files from a URI/URL, and extracts all to Baku S3.

    Supported file URL formats for source:
    - https URL: https://<path>
    - S3 URL: s3://<path>
    - GCS URL: gs://<path>
    - SFTP URL: sftp://<path>

    Supported service types for destination:
    - storage
    """

    type = "extract-file"
    schema = {
        "$id": "extract-file",
        "type": "object",
        "properties": {
            "job_type": {
                "const": "ExtractFileJob",
                "description": "Job type identifier, must be 'ExtractFileJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "description": "Source configuration for file extraction",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": ["service", "HTTPS"],
                        "description": "Source type: 'service' for configured storage service, 'HTTPS' for direct URL",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured source service (required when type is 'service')",
                    },
                },
                "required": ["type"],
                "additionalProperties": False,
            },
            "destination": {
                "description": "Destination storage configuration for extracted files",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Destination type, typically 'storage'",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured destination service",
                    },
                },
                "required": ["type", "service_name"],
                "additionalProperties": False,
            },
            "params": {
                "properties": {
                    "max_batch_size": {
                        "type": "number",
                        "description": "Maximum number of files to process in a single batch",
                    },
                    "allow_insecure_http": {
                        "type": "boolean",
                        "description": "Whether to allow insecure HTTP connections (defaults to false, requiring HTTPS)",
                    },
                    "fail_on_empty": {
                        "type": "boolean",
                        "description": "Whether to fail the job if no files are found matching the pattern",
                    },
                    "minimum_modified_timestamp": {
                        "type": "string",
                        "description": "Only extract files modified after this timestamp (ISO format)",
                    },
                    "maximum_modified_timestamp": {
                        "type": "string",
                        "description": "Only extract files modified before this timestamp (ISO format)",
                    },
                    "label": {
                        "type": "string",
                        "description": "Optional label for categorizing extracted files in the catalog",
                    },
                    "source_url": {
                        "type": "object",
                        "description": "File pattern specification for identifying source files",
                        "properties": {
                            "file_template": {
                                "type": "string",
                                "description": "File pattern or URL template (regex pattern or datetime-based path)",
                            },
                            "match_type": {
                                "type": "string",
                                "enum": ["regex", "datetime"],
                                "description": "Pattern matching type: 'regex' for regex patterns, 'datetime' for date-based paths",
                            },
                            "match_mode": {
                                "type": "string",
                                "enum": ["all"],
                                "description": "Match mode, currently only 'all' is supported (extract all matching files)",
                            },
                        },
                        "required": ["file_template", "match_mode", "match_type"],
                    },
                    "input": {
                        "type": "object",
                        "description": "Input file format configuration",
                        "properties": {
                            "encoding": {
                                "type": "string",
                                "description": "Character encoding of input files (e.g., 'utf8')",
                            },
                        },
                    },
                    "output": {
                        "type": "object",
                        "description": "Output file format and storage configuration",
                        "properties": {
                            "encoding": {
                                "type": "string",
                                "description": "Character encoding for output files (e.g., 'utf8')",
                            },
                            "data_level": {
                                "type": "string",
                                "description": "Data classification level for storage organization (e.g., 'level_3')",
                            },
                            "unpack_archive": {
                                "type": "boolean",
                                "description": "Whether to unpack archive files (e.g., .zip, .tar.gz) after extraction",
                            },
                            "compression": {
                                "type": "string",
                                "description": "Compression format to apply to output files",
                            },
                        },
                        "required": ["data_level"],
                    },
                },
                "required": ["source_url", "output"],
                "additionalProperties": False,
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
        "additionalProperties": False,
    }

    """
    Example job:
    --------------
    source:
      type: service
      service_name: another_s3
    destination:
      type: service
      service_name: baku_s3
    params:
      max_batch_size: 200
      source_url:
        file_template: ".*/ABC_\\d{6}.txt$"
        match_type: regex
        match_mode: all
      input:
        encoding: utf8
      output:
        encoding: utf8
        data_level: level_3
    """

    url_regex = r"^((?:https|s3|gs|sftp(?:a|n)?|gs|sftp)://)[^/$.?#].+$"

    # handlers to be used
    _catalog_handler = None
    _source_handler = None
    _destination_handler = None

    # fetch objects parameters
    BINARY_CHUNK_SIZE: int = 1024 * 1024  # 1 MB

    # non-binary extensions
    NON_BINARY_EXTENSIONS = {
        ".txt",
        ".txt.gz",
        ".txt.bz2",
        ".tsv",
        ".tsv.gz",
        ".tsv.bz2",
        ".csv",
        ".csv.gz",
        ".csv.bz2",
    }

    def _parse_input(self):
        """Ensure source and destination are valid."""
        # parse generics
        self.source = self.params["source"].get("service_name")
        self.destination = self.params["destination"]["service_name"]
        self.max_batch_size = self.params["params"]["max_batch_size"]
        self.label = self.params["params"].get("label", None)

        # get file urls
        parsed_input = self.params["params"]
        self.source_url = parsed_input["source_url"]
        self.source_type = self.params["source"]["type"]
        source_service = self.env_config["services"].get(self.source, {})
        self.source_driver = source_service.get("driver")
        self.destination_driver = self.env_config["services"][self.destination]["driver"]
        self.min_mod_timestamp = parsed_input.get("minimum_modified_timestamp")
        self.max_mod_timestamp = parsed_input.get("maximum_modified_timestamp")

        # in / out params
        self.params_input = self.params["params"].get("input", {})
        self.params_output = self.params["params"]["output"]
        self.data_level = self.params_output["data_level"]

        # ensure match_mode is valid
        if self.source_url["match_type"] == "regex" and self.source_url["match_mode"] != "all":
            raise exceptions.InvalidArgumentError(
                f"Invalid match mode for regex match_type: {parsed_input['match_mode']}"
            )
        # special case: ensure URL is valid (according to self.url_regex)
        if self.source_type == "HTTPS":
            url_match = re.match(self.url_regex, self.source_url["file_template"])

            if not url_match:
                # check if it matches with http
                if re.match(self.url_regex.replace("https", "http"), self.source_url["file_template"]):
                    # only allow insecure HTTP explicitly
                    if not self.params["params"].get("allow_insecure_http"):
                        raise exceptions.IllegalArgumentError(
                            f"URL for ExtractFileJob uses insecure HTTP ({self.source_url['file_template']}). "
                            f"If this is intended, define allow_insecure_http: true."
                        )
                else:
                    raise exceptions.InvalidArgumentError(
                        f"Invalid or unsupported URL: {self.source_url['file_template']}"
                    )

    def _run(self):
        batch_id = _get_batch_id()

        # -------------------------------------------------------------------------------------
        # Part 1:
        # Get all existing files from Baku catalog according to Pipeline / label
        # -------------------------------------------------------------------------------------
        files_from_catalog = self.catalog_handler.get_all_extracted_files(self.label)
        self.logger.info(
            f"Files in catalog: {len(files_from_catalog)}. "
            f"Memory usage: {getsizeof(files_from_catalog) // (1024 * 1024)} MB"
        )
        # -------------------------------------------------------------------------------------
        # Part 2:
        # Get all files from Source to be uploaded
        # -------------------------------------------------------------------------------------
        to_be_fetched, calc_time = self._get_new_files_to_be_fetched(files_from_catalog)
        self._update_metrics(calc_time_for_new_files_to_be_fetched=calc_time, files_to_be_extracted=len(to_be_fetched))

        # -------------------------------------------------------------------------------------
        # Part 3:
        # Copy/extract new files and write entries of the all the new files to catalog
        # -------------------------------------------------------------------------------------
        url_mappings, extract_time = self._extract_files(to_be_fetched)
        self._update_event_info(stats="extract finished", output=str(url_mappings))
        self._update_metrics(extract_time=extract_time, files_extracted=len(url_mappings))

        # write to catalog
        catalog_time = 0
        for source_file, destination_file_uris in url_mappings.items():
            _, insert_time = self._write_to_catalog(
                source_file=source_file,
                destination_file_uris=destination_file_uris,
                batch_id=batch_id,
            )
            catalog_time = catalog_time + insert_time
        self._update_metrics(catalog_time=catalog_time)

    # specifics -------------------------------------------------------------------------------
    @append_run_time
    def _get_new_files_to_be_fetched(self, files_from_catalog: list[StorageFileObject]) -> list[StorageFileObject]:
        """
        Get files to be fetched from source after comparing with catalog.

        Parameters
        ----------
        files_from_catalog:
            - ist of file urls present in the baku file catalog

        Returns
        -------
            - files to be fetched

        """
        try:
            # if source is a bucket (S3 or GCS) or SFTP, initialize source handler
            # and get list of files present in bucket or SFTP
            file_urls_and_hashes = None
            if self.source_type == "service":
                file_urls_and_hashes = self.source_handler.list_files_with_meta(
                    min_mod_timestamp=self.min_mod_timestamp,
                    max_mod_timestamp=self.max_mod_timestamp,
                    regex_pattern=(
                        self.source_url["file_template"] if self.source_url["match_type"] == "regex" else None
                    ),
                )
                self.logger.info(f"Total amount of files in the source: {len(file_urls_and_hashes)}")

            elif self.source_type in ["HTTP", "HTTPS"]:
                # apply template for received URL
                file_urls_and_hashes = get_templated_files_to_extract(
                    url_template=self.source_url["file_template"],
                    template_format=self.source_url.get("template_format"),
                    max_lookback=self.source_url.get("max_lookback"),
                    match_type=self.source_url["match_type"],
                    match_mode=self.source_url.get("match_mode"),
                    url_type=self.url_type,
                    files_list=file_urls_and_hashes,
                )
                self.logger.info(
                    f"Total amount of files in the source according to template: {len(file_urls_and_hashes)}"
                )

        except AttributeError as err:
            raise exceptions.InvalidArgumentError(
                f"Error while trying to parse templated URL template {self.source_url['file_template']}"
            ) from err
        else:
            if not file_urls_and_hashes:
                if self.params["params"].get("fail_on_empty"):
                    raise exceptions.ResourceQueryError(
                        f"Could not find any URLs matching template: {self.source_url['file_template']}"
                    )
                self.logger.warning(
                    f"Could not find any URLs matching template: " f"{self.source_url['file_template']}"
                )

        files_to_be_fetched = self._compare_catalog_and_source_files(
            catalog_files=files_from_catalog,
            source_files=file_urls_and_hashes,
        )
        self.logger.info(f"Total amount of files to be uploaded to destination storage: {len(files_to_be_fetched)}")

        # If source is a storage service, arrange the files by timestamp
        if self.source_type == "service":
            return sorted(files_to_be_fetched, key=lambda file_obj: file_obj.file_mtime)

        return files_to_be_fetched

    def _compare_catalog_and_source_files(
        self, catalog_files: list[StorageFileObject], source_files: list[StorageFileObject]
    ) -> list[StorageFileObject]:
        if self.url_type in ["HTTP", "HTTPS"] and self.source_url["match_type"] == "regex":
            # also without datetime filter we have to actually download the files all the time
            self.logger.info(
                "Extracting all the files from the source as we can't calculate hash on HTTP/HTTPS files on the fly"
            )
            return source_files
        self.logger.info(
            f"Comparing {len(catalog_files)} files in the catalog with {len(source_files)} files in the source storage"
        )

        files_to_be_fetched = []
        catalog_file_names = {file.file_path for file in catalog_files}
        for source_file in set(source_files) - set(catalog_files):  # files with the new combination of filename+hash
            # check if it's a new file name
            if source_file.file_path not in catalog_file_names:
                # files from sftp source doesn't store a hash value because it's too expensive to calculate it,
                # so we calculate the hash only for those files that will be extracted
                if not source_file.file_hash and self.source_type == "service":
                    source_file.file_hash = self.source_handler.get_file_hash(source_file.file_path)

                files_to_be_fetched.append(source_file)
                continue

            # check hash
            if self.url_type == "SFTP":
                # Since SFTP source doesn't keep Hash in the files metadata
                # the following algorithm approach was proposed:
                # 1. Get new combinations of filename + mtime (last modified time)
                # 2. For file that is presented in baku catalog, but mtime is changed: check hash sum
                catalog_file = next(cf for cf in catalog_files if cf.file_path == source_file.file_path)
                if catalog_file.file_mtime == source_file.file_mtime:
                    # files are the same
                    continue

                source_file.file_hash = self.source_handler.get_file_hash(source_file.file_path)

                if catalog_file.file_hash == source_file.file_hash:
                    # Update file mtime in file_catalog instead of uploading
                    self.catalog_handler.update_file_catalog_mtime(file_obj=source_file, label=self.label)
                    continue

            # At this point we have files with existing filename in catalog but new hash, so we need mark
            # all previous records related to this filename as ignored
            source_file._deactivate_prev_catalog_records = True
            files_to_be_fetched.append(source_file)

        return files_to_be_fetched

    @append_run_time
    def _extract_files(self, to_be_fetched: list[StorageFileObject]) -> dict[StorageFileObject, list[str]]:
        """
        Copy/Extract files to be fetched from source after comparing with catalog.

        Parameters
        ----------
        to_be_fetched (list[str]):
                files to be copied/extracted

        Returns
        -------
            - already fetched files

        """
        # initialize list of files to be extracted
        url_mappings = {}

        tempdir = None

        if not to_be_fetched:
            self.logger.warning("No files to extract")
            return url_mappings

        # initialize file extract counter
        self.logger.info(f"Extracting: {to_be_fetched}")
        for file_counter, file in enumerate(to_be_fetched[: self.max_batch_size], 1):
            url = file.file_path
            self.logger.info(f"Extracting file: {url}")
            url_mappings[file] = []

            # stream content of source file to destination file
            try:
                with self.source_open_function(
                    url,
                    "r" + ("b" if self.is_binary_file(url) else ""),
                    encoding=self.params_input.get("encoding"),
                ) as fin:
                    if self.params_output.get("unpack_archive", False):
                        tempdir = TemporaryDirectory()
                        # shutil.unpack_archive defines archive format based on the file's extension,
                        # so we need to provide extension to temp file as a suffix argument
                        with NamedTemporaryFile(suffix=pathlib.Path(url).suffix) as temp_archive:
                            for chunk in self._read_file_by_chunks(file_obj=fin):
                                temp_archive.write(chunk)
                            temp_archive.flush()
                            unpack_archive(temp_archive.name, tempdir.name)

                        unpacked_files = os.listdir(tempdir.name)

                        for file_from_archive_counter, file_from_archive in enumerate(unpacked_files, 1):
                            dest_file_name = self._gen_destination_path(
                                url=os.path.join(pathlib.Path(url).stem, file_from_archive)
                            )
                            self._update_event_info(
                                stats=f"Extracting file {file_counter}/"
                                f"{min(len(to_be_fetched), self.max_batch_size)}: {url}::{file_from_archive}"
                                f" ({file_from_archive_counter}/{len(unpacked_files)})",
                                output=f"{dest_file_name}",
                            )
                            with open(os.path.join(tempdir.name, file_from_archive), "r") as file_from_archive_in:
                                self._upload_file_to_destination_storage(
                                    dest_file_name=dest_file_name,
                                    source_fileobj=file_from_archive_in,
                                )
                                url_mappings[file].append(dest_file_name)
                    else:
                        dest_file_name = self._gen_destination_path(url=url)
                        self._update_event_info(
                            stats=(
                                f"Extracting file {file_counter}/{min(len(to_be_fetched), self.max_batch_size)}: {url}"
                            ),
                            output=f"{dest_file_name}",
                        )
                        self._upload_file_to_destination_storage(
                            dest_file_name=dest_file_name,
                            source_fileobj=fin,
                        )
                        url_mappings[file].append(dest_file_name)
            except Exception as err:
                raise OSError(f"Unexpected error while extracting file: {err}") from err
            finally:
                if tempdir is not None:
                    tempdir.cleanup()

            self.logger.info("Extraction finished")

        return url_mappings

    def _upload_file_to_destination_storage(self, dest_file_name, source_fileobj) -> None:
        """Method upload a file to the destination storage"""
        args = {}
        if compression := self.params_output.get("compression"):
            # being defensive since pipelines don't specify compression and rely on default values
            # wich could be different in the implemented open method of the destination handler
            args["compression"] = compression

        with self.destination_open_function(
            dest_file_name,
            "w" + ("b" if self.is_binary_file(dest_file_name) else ""),
            encoding=self.params_output.get("encoding"),
            **args,
        ) as fout:
            self.logger.info(f"Saving file to {dest_file_name}")
            for chunk in self._read_file_by_chunks(file_obj=source_fileobj):
                fout.write(chunk)

    @classmethod
    def _read_file_by_chunks(cls, file_obj):
        """
        Private method which reads file by chunks and returns generator.
        Method reads and yields <binary_chunk_size> bytes in case of binary files otherwise yields rows from file
        """
        if cls.is_binary_file(file_obj.name):
            end_of_file = False
            while not end_of_file:
                chunk = file_obj.read(cls.BINARY_CHUNK_SIZE)
                if not chunk:
                    end_of_file = True
                yield chunk
        else:
            yield from file_obj

    @classmethod
    def is_binary_file(cls, filename):
        return os.path.splitext(filename)[1] not in cls.NON_BINARY_EXTENSIONS

    @property
    def source_open_function(self) -> Callable:
        # TODO: probably need an API handler for HTTPS
        if self.source_type == "HTTPS":
            return smart_open
        else:
            return self.source_handler.open

    @property
    def destination_open_function(self) -> Callable:
        # instantiate service for destination, define open function
        return self.destination_handler.open

    def _gen_destination_path(self, url: str) -> str:
        """
        Generate destination path for file URL to be extracted.

        Parameters
        ----------
        Args:
            - url (str):
                url of the file

        Returns
        -------
            - destination path

        """
        file = pathlib.Path(url)
        path_id = hashlib.sha1(str(file.parent).encode("utf-8")).hexdigest()
        return os.path.join(
            driver_url_mapping[self.destination_driver]["prefix"],
            self.destination_handler.bucket_name,
            self.destination_handler.default_prefix,
            self.pipeline_name,
            self.pipeline_id,
            self.name,
            self.id,
            path_id,
            re.sub(S3_UNSAFE_CHARACTERS_PATTERN, "_", file.name),
        )

    # generics --------------------------------------------------------------------------------
    def _get_catalog_handler(self) -> CatalogHandler:
        """Build a wrapper around the default catalog handler."""
        return CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )

    @property
    def url_type(self):
        if self.source_type == "service":
            return driver_url_mapping[self.source_driver]["type"]
        elif self.source_type == "HTTPS":
            return "HTTPS"
        return None

    @property
    def catalog_handler(self) -> CatalogHandler:
        if self._catalog_handler is None:
            self._catalog_handler = self._get_catalog_handler()
        return self._catalog_handler

    def _get_destination_handler(self) -> StorageHandlerInterface:
        """Build a wrapper around the default s3 handler."""
        return self.secrets_handler.get_service(self.destination, self.env_config, mode="write")

    @property
    def destination_handler(self) -> StorageHandlerInterface:
        if self._destination_handler is None:
            self._destination_handler = self._get_destination_handler()
        return self._destination_handler

    def _get_source_handler(self):
        return self.secrets_handler.get_service(self.source, self.env_config)

    @property
    def source_handler(self):
        if self._source_handler is None and self.source_type != "HTTPS":
            self._source_handler = self._get_source_handler()
        return self._source_handler

    @append_run_time
    def _write_to_catalog(
        self,
        source_file: StorageFileObject,
        destination_file_uris: list[str],
        batch_id,
    ):
        """Verbose."""
        source_metadata = {
            "catalog_type": "File",
            "bucket": self.source_handler.bucket_name if hasattr(self.source_handler, "bucket_name") else "",
            "file_uri": source_file.file_path,
            "source_type": self.url_type,
            "batch_id": batch_id,
            "file_hash": source_file.file_hash,
            "file_mtime": source_file.file_mtime,
            "label": self.label,
            "metadata": {
                "num_records": 1,
            },
        }

        # By default, most catalog handler methods automatically commit their changes.
        # Since we want to deactivate files and write new records in a single transaction,
        # it makes sense to disable automatic commit and invoke .commit() after all changes are made.
        try:
            if source_file._deactivate_prev_catalog_records:
                self.catalog_handler.deactivate_s3_files(source_file_name=source_file.file_path, autocommit=False)
        except AttributeError:
            pass

        # write catalog entry here
        source_ids = None
        for destination_file_uri in destination_file_uris:
            _, source_ids, _ = self.catalog_handler.write_catalog_entry(
                source_metadata=source_metadata,
                source_ids=source_ids,
                destination_metadata={
                    "catalog_type": "S3",
                    "bucket": self.destination_handler.bucket_name,
                    "file_path": destination_file_uri,
                    "data_level": self.data_level,
                    "batch_id": batch_id,
                    "source_type": self.url_type,
                    "metadata": {
                        "num_records": 1,
                    },
                },
                check_pipeline_lock=False,
                label=self.label,
                autocommit=False,
            )

        self.catalog_handler.commit()
