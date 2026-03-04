# Python Standard Library
from datetime import datetime, timedelta

# Third Party Dependencies
import requests

# Baku Dependencies
from baku.handlers.storage import StorageFileObject

# get prefix from driver type
driver_url_mapping = {
    "AWSS3": {"prefix": "s3://", "type": "S3"},
    "GCS": {"prefix": "gs://", "type": "GCS"},
    "SFTP": {"prefix": "sftp://", "type": "SFTP"},
}


# TODO: unit tests
def url_exists(url: str, url_type: str, files_list: list[StorageFileObject] | None = None) -> bool:
    """Check if a given URL exists according to it's type.

    Args:
        url (str): URL to be checked
        url_type (str): URL type. One of [S3, GCS, SFTP, HTTPS].
        files_list (Optional[List[Tuple[str, str, int]]): List[Tuple[filename, file_hash, file_mtime]]

    Returns:
        bool: True if URL exists, False otherwise.
    """
    if url_type == "HTTPS":
        try:
            response = requests.head(url)
            # Treat 405 Method Not Allowed response on Head request as if URL exists
            return response.status_code < 400 or response.status_code == 405
        except requests.ConnectionError:
            return False

    if url_type in ["S3", "GCS", "SFTP"]:
        return url in (file.file_path for file in files_list)

    raise AttributeError(f"Unknown or unsupported url type: {url_type}")


def get_templated_files_to_extract(
    url_template: str,
    template_format: str,
    max_lookback: int,
    match_type: str,
    match_mode: str,
    url_type: str,
    files_list: list[StorageFileObject] | None = None,
) -> list[StorageFileObject]:
    """Receives a templated URL, and returns available URLs matching the template.

    Args:
        url_template (str): Templated URL
        template_type (str): Type of template. One of [datetime, regex].
        template_format (str): Format string for the template.
        max_lookback (int): Maximum number of attempts to find the latest URL before stopping.
        match_type (str): Match mode for templates. One of [datetime, regex].
        match_mode (str): Match mode for templates. One of [latest, all]. `latest` returns only
        the latest URL matching the template. while `all` returns all matching URLs within
        `max_lookback`.
        url_type (str): Flag signaling the URL type. One of [S3, HTTPS].
        files_list (str, optional): List of all files and their hashes contained in a bucket key. Must be
            defined only when url_type is S3.

    Returns:
        List[Tuple[str, str, int]: List of valid matching file URLs and their hashes / mtime (if available).
    """

    # validate url_type against files_list.
    # raise an exception in two cases:
    #   - url_type is S3/GCS/SFTP and files_list was not supplied.
    #   - url_type is not S3/GCS/SFTP and a files_list was supplied.
    if (url_type in ["S3", "GCS", "SFTP"]) and (files_list is None):
        raise AttributeError("url_type must be S3/GCS/SFTP if and only if files_list is supplied")

    urls_and_hashes = []
    delta = 0

    if match_type == "datetime":
        while True:
            if delta > max_lookback:
                return urls_and_hashes

            url = url_template.format((datetime.now() - timedelta(days=delta)).strftime(template_format))

            if url_exists(url, url_type, files_list):
                urls_and_hashes.append(StorageFileObject(file_path=url, file_hash="", file_mtime=0))
                if match_mode == "latest":
                    break
            delta += 1

    if match_type == "regex":
        url = url_template.format(template_format)

        if url_exists(url, url_type):
            urls_and_hashes.append(
                StorageFileObject(file_path=url, file_hash="", file_mtime=int(round(datetime.now().timestamp())))
            )

    return urls_and_hashes
