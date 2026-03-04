# Python Standard Library
import builtins
import codecs
import os
import re
import sys
import uuid
from datetime import datetime
from hashlib import md5
from io import StringIO
from stat import S_ISDIR

# Third Party Dependencies
from paramiko import PKey, RSAKey, Transport
from paramiko.sftp_client import SFTPClient
from paramiko.ssh_exception import SSHException
from smart_open.smart_open_lib import _parse_uri as parse_uri

# Baku Dependencies
from baku import exceptions
from baku.handlers.storage import StorageFileObject, StorageHandlerInterface

DEFAULT_BUFFER_SIZE = 2**15  # bytes
SYSTEM_ENCODING = sys.getdefaultencoding()


class SFTPHandler(StorageHandlerInterface):
    """Implementation of StorageHandlerInterface for SFTP servers.

    Args:
        host (str): SFTP server host
        username (str): SFTP server username
        password (str): SFTP user password
        port (int): SFTP server port. Defaults to 22.
        private_key_file (str): path to the private key file to be used when connecting
        private_key (str): raw contents of a private key to be used
        host_key (str): expected public key of the host machine, used for host key verification
        prefix (str): base prefix to be used when listing files from the server
        transport_compression (bool): enable/disable transport compression. Defaults to True.

    """

    driver = "SFTP"

    WRITE_MODES = ("overwrite", "abort", "keep")

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        port: int = 22,
        private_key_file: str | None = None,
        private_key: str | None = None,
        private_key_passphrase: str | None = None,
        private_key_type: str = "RSA",
        host_key: str | None = None,
        prefix: str = "/",
        transport_compression: bool = True,
        **handler_kwargs,
    ):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.host_key = host_key
        self.default_prefix = prefix
        self.transport_compression = transport_compression
        # TODO: support other key types (Ed25519)?
        if private_key_type == "RSA":
            self.pkey_type = RSAKey
        else:
            raise exceptions.NotImplementedError(f"Private key type {private_key_type} invalid or not supported")
        self.pkey: PKey = None
        self.handler_kwargs = handler_kwargs or {}

        # delegate SFTP client instantiation to the `login` method
        self._client_handle: SFTPClient = None

        # if we want private key authentication
        if private_key_file:
            try:
                self.pkey = self.pkey_type.from_private_key_file(private_key_file, password=private_key_passphrase)
            except (OSError, SSHException) as err:
                raise OSError(f"Unable to read private key file {private_key_file}: {err}") from err
        elif private_key:
            try:
                self.pkey = self.pkey_type.from_private_key(StringIO(private_key), private_key_passphrase)
            except (OSError, SSHException) as err:
                raise OSError(f"Unable to parse supplied private key value: {err}") from err

        # if we want host key verification
        if host_key:
            # FIXME: implement
            raise exceptions.NotImplementedError("host key verification is not yet implemented")

    def login(self):
        """Perform SSH2 negotiation with the SFTP server."""

        try:
            transport = Transport((self.host, int(self.port)), **self.handler_kwargs)
            transport.use_compression(self.transport_compression)
        except ValueError as err:
            raise exceptions.InvalidArgumentError(f'Invalid service port "{self.port}": {err}') from err
        except Exception as err:
            raise exceptions.ConnectionError(f"Unable to establish transport connection: {err}") from err

        if self.pkey:
            transport.connect(
                hostkey=self.host_key,
                username=self.username,
                pkey=self.pkey,
            )
        else:
            transport.connect(
                hostkey=self.host_key,
                username=self.username,
                password=self.password,
            )

        self._client_handle = SFTPClient.from_transport(transport)

    def close(self):
        """Close the SFTP session, underlying client and it's underlying transport."""

        if self._client_handle:
            self._client_handle.close()
            self._client_handle = None

    @property
    def client_handle(self):
        if self._client_handle is None:
            self.login()
        return self._client_handle

    def _uri_path(self, cwd, item) -> str:
        # we purposefully generate URIs without a user/password here, as these are
        # likely to be exposed further upstream in logging calls.
        #
        # the URIs are still qualified enough for us to be able to open them,
        # as long as opening is done through SFTPHandler.open, which should always be
        # the case.
        #
        # when using SFTPHandler.open, the authentication is done entirely via
        # smart_open instead, and username/password are passed from
        # SFTPHandler.username and password, respectively, into smart_open's
        # transport_params.
        return f"sftp://{self.host}{(':' + str(self.port)) or ''}" f"{os.path.join(cwd, item.filename)}"

    def list(
        self,
        prefix: str = "",
        recursive: bool = True,
        min_mod_timestamp: datetime | None = None,
        max_mod_timestamp: datetime | None = None,
        regex_pattern: str | None = None,
    ):
        """List all files under the `prefix` directory.

        Always filters on `self.default_prefix`, and optionally filters further by a
        specified prefix.

        `prefix` must then be a relative path, that will get joined to the global prefix (by
        default `"/"`).

        Optionally perform depth-first search to list all files in subdirectories (on by default).
        """
        files = set()
        stack = [os.path.join(self.default_prefix, prefix)]

        while True:
            if not stack:
                break

            cwd = stack.pop()

            try:
                for item in self.client_handle.listdir_attr(path=cwd):
                    if S_ISDIR(item.st_mode):
                        if recursive:
                            stack.append(os.path.join(cwd, item.filename))
                    else:
                        uri_path = self._uri_path(cwd, item)
                        # filter objects by min and max last modified timestamp, if defined
                        if min_mod_timestamp is not None and datetime.fromtimestamp(item.st_mtime) < min_mod_timestamp:
                            continue
                        if max_mod_timestamp is not None and datetime.fromtimestamp(item.st_mtime) > max_mod_timestamp:
                            continue
                        if regex_pattern is not None and not re.match(regex_pattern, uri_path):
                            continue

                        files.add(uri_path)
            except OSError as err:
                raise OSError(f"Error while trying to list files under {cwd}: {err}") from err

        return files

    def list_files_with_meta(
        self,
        prefix: str = "",
        recursive: bool = True,
        min_mod_timestamp: datetime | None = None,
        max_mod_timestamp: datetime | None = None,
        regex_pattern: str | None = None,
    ) -> builtins.list[StorageFileObject]:
        """List all objects and their hashes on the SFTP server"""
        return [
            StorageFileObject(
                file_path=file_path,
                file_hash=self.get_file_hash(file_path, fallback=True),
                file_mtime=int(self.get_last_modified_timestamp(file_path).timestamp()),
            )
            for file_path in self.list(prefix, recursive, min_mod_timestamp, max_mod_timestamp, regex_pattern)
        ]

    def get_file_hash(self, file_path: str, fallback: bool = False) -> str | None:
        """Return md5 hash based on files content

        Args:
            file_path (str): fully-qualified absolute filename.
            fallback (bool): flag which indicates that method return None as a fallback

        Returns:
            md5 hash as a string
        """
        if fallback:
            return
        file_obj = self.open(file_path, mode="rb").read()
        return md5(file_obj).hexdigest()

    def get_last_modified_timestamp(self, filename: str) -> datetime:
        """Get last modified timestamp for a file in the server.

        Args:
            filename (str): fully-qualified absolute filename.

        Returns:
            datetime: datetime object representing the last modified timestamp of the file.
        """

        try:
            uri = parse_uri(filename)
            file_path = uri.uri_path
            mtime = self.client_handle.stat(file_path).st_mtime
        except OSError as err:
            raise exceptions.ResourceQueryError(f"Error when querying stat for SFTP file {filename}: {err}") from err

        return datetime.fromtimestamp(mtime)

    @staticmethod
    def _validate_open_parameters(mode, uri, on_conflict) -> None:
        if not isinstance(mode, str):
            raise exceptions.IllegalArgumentError("mode must be a string")
        if mode not in ("r", "rb", "r+", "w", "wb", "w+", "wb+", "a", "ab", "a+", "ab+"):
            raise exceptions.InvalidArgumentError(f"Invalid open mode: {mode}")
        if uri.scheme not in ("file", "sftp"):
            raise exceptions.InvalidArgumentError(f"Invalid URI for SFTP: {uri}")
        if on_conflict not in SFTPHandler.WRITE_MODES:
            raise exceptions.InvalidArgumentError(
                f"Unknown 'on_conflict' option. Available options are {SFTPHandler.WRITE_MODES}"
            )

    def open(self, uri, mode="r", buffering=DEFAULT_BUFFER_SIZE, encoding=None, on_conflict="keep", **kwargs):
        """Open a file in the SFTP server.

        Expects URIs in the following format:
            [sftp://host[:port]]/path/to/file

        Returns a file-like object.

        """
        uri = parse_uri(uri)
        file_path = uri.uri_path
        encoding = encoding if encoding else SYSTEM_ENCODING
        self._validate_open_parameters(mode, uri, on_conflict)

        # Make sure path exists if is writing.
        if mode[0] in ("a", "w") or mode.endswith("+"):
            path_exists = self._path_exists(file_path)

            if path_exists and on_conflict == "abort":
                raise exceptions.BakuError("SFTP path already exists. Aborting.")

            if path_exists and on_conflict == "keep":
                file_path = self._generate_unique_path(file_path)

            self._create_path(file_path)

        try:
            file_obj = self.client_handle.open(file_path, mode=mode, bufsize=buffering)
        except OSError as err:
            raise OSError(f"Error trying to open file {file_path}: {err}") from err

        # Workaround: SFTPFile object doesn't provide an attribute for file name
        file_obj.name = file_path

        # Get file size to prefetch contents and avoid roundtrip latency.
        # the file's contents are incrementally buffered in a background thread.
        if mode[0] == "r" or mode.endswith("+"):
            file_size = self.client_handle.stat(file_path).st_size
            file_obj.prefetch(file_size)

        # If binary mode or the encoding is correct, we can return the file object.
        if "b" in mode or encoding == "utf-8":
            return file_obj

        # wrap our SFTP file object in a "codecified" StreamReader/Writer.
        # we have to do this because paramiko assumes all files are UTF-8, and uses
        # strict decoding, while offering no option to specify an encoding.
        if mode[0] == "r" or mode.endswith("+"):
            file_obj = codecs.getreader(encoding)(file_obj)
        if mode[0] in ("a", "w") or mode.endswith("+"):
            file_obj = codecs.getwriter(encoding)(file_obj)

        return file_obj

    def _path_exists(self, path):
        try:
            self.client_handle.stat(path)
            return True
        except OSError:
            return False

    def _create_path(self, path):
        folders = path.split("/")
        new_path = []

        while len(folders) > 1:  # Consider last item as filename and ignore.
            try:
                folder = folders[0]
                folders = folders[1:]
                new_path.append(folder)

                if not folder or self._path_exists("/".join(new_path)):
                    continue

                self.client_handle.mkdir("/".join(new_path))
            except PermissionError as err:
                raise exceptions.ForbiddenError(f"Permission denied to create SFTP path {path}") from err

    @staticmethod
    def _generate_unique_path(path):
        path_parts = path.split("/")
        path_parts[-1] = f"{str(uuid.uuid4())[:8]}_{path_parts[-1]}"

        return "/".join(path_parts)
