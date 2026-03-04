# Python Standard Library
import logging.handlers


class ELKHandler(logging.handlers.DatagramHandler):
    def emit(self, record):
        """
        Emit a record over an UDP socket.

        Formats the record and writes it to the socket in binary format.
        The formatter used with this handler should always be baku.logger.JSONFormatter.

        If there is an error with the socket, silently drop the packet.
        If there was a problem with the socket, re-establishes the
        socket.
        """
        try:
            s = self.format(record)
            s = s.encode("utf-8")
            self.send(s)
        except Exception:
            self.handleError(record)
