# Python Standard Library
import io

# Third Party Dependencies
import gnupg

# Baku Dependencies
from baku import exceptions


class GPGHandler:
    """A Handler to provide a simple interface to register and use GPG keys
    to encrypt and decrypt content.
    """

    gpg = gnupg.GPG()

    """ Default trust level for trusted keys.
    @see: https://gnupg.readthedocs.io/en/latest/#setting-the-trust-level-for-imported-keys
    """
    TRUSTED_KEY_LEVEL = "TRUST_ULTIMATE"

    IMPORT_SOURCES = ("text", "file")

    def import_key(
        self, source: str, path: str | None = None, url: str | None = None, text: str | None = None, trust=False
    ):
        """Register new gpg keys

        @example:
            fingerprint = GPGHandler().import_key(source="text", text="my-key")
            fingerprint = GPGHandler().import_key(source="file", path="./foo/bar/key.txt")
        """
        key = self._fetch_key(source=source, path=path, url=url, text=text)
        import_result = GPGHandler.gpg.import_keys(key)

        if import_result.count > 0:
            if trust:
                GPGHandler.gpg.trust_keys(import_result.fingerprints, GPGHandler.TRUSTED_KEY_LEVEL)

            return import_result.fingerprints[0]
        else:
            raise exceptions.BakuError(f"Import key failed: {import_result.stderr}")

    def list_fingerprints(self, *args):
        """List the registered keys and returns it's fingerprints.
        They can be used as recipients to encrypt and decrypt with GPG.
        """
        keys = GPGHandler.gpg.list_keys(args)
        return [key["fingerprint"] for key in keys]

    def encrypt_file(self, file, recipient: str):
        """Encrypt the content of a file and returns
        Requires a file like object openned to read as bytes string.

        @example:
            GPGHandler.encrypt_file(open("my-file-path", "rb"), <recipient>)
        """
        encrypted = GPGHandler.gpg.encrypt_file(file, recipient)

        if encrypted.ok:
            return str(encrypted)
        else:
            raise exceptions.BakuError(f"Encrypt file failed: {encrypted.stderr}")

    def encrypt(self, text: str, recipient: str):
        """Encrypt a string and returns the PGP message

        @example:
            GPGHandler.encrypt("my-sample-text", <recipient>)
        """
        file_input = io.BytesIO(text.encode("ascii"))
        return self.encrypt_file(file_input, recipient)

    def decrypt_file(self, file, passphrase: str):
        """Decrypt the content of a file and returns.
        Requires a file like object openned to read as bytes string.

        @example:
            GPGHandler.decrypt_file(open("my-file-path", "rb"), "my-passphrase")
        """
        decrypted = GPGHandler.gpg.decrypt_file(file, passphrase=passphrase)

        if decrypted.ok:
            return str(decrypted)
        else:
            raise exceptions.BakuError(f"Decrypt file failed: {decrypted.stderr}")

    def decrypt(self, text: str, passphrase: str):
        """To decrypt, a private key must be registered and the appropriated passphrase provided:

        @example:
            GPGHandler.decrypt("some-encrypted-content", "my-passphrase")
        """
        decrypted = GPGHandler.gpg.decrypt(text, passphrase=passphrase)

        if decrypted.ok:
            return str(decrypted)
        else:
            raise exceptions.BakuError(f"Decrypt failed: {decrypted.stderr}")

    def _fetch_key(self, source: str, path: str, url: str, text: str):
        if source not in GPGHandler.IMPORT_SOURCES:
            raise exceptions.InvalidArgumentError(f"Invalid key source '{source}'.")

        if source == "text":
            key = text

        if source == "file":
            with open(path) as f:
                key = f.read()

        if not key:
            raise exceptions.InvalidArgumentError(f"Could not fetch GPG key from '{source}'.")

        return key
