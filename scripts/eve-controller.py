#!/usr/bin/env python3
import fcntl
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time


LOG_MAX_BYTES = 2 * 1024 * 1024
LOG_BACKUPS = 3


def redact(text, uri=""):
    # Wine/Proton may echo the arguments or authentication URLs themselves.
    if uri:
        text = text.replace(uri, "eveonline://[redacted]")
    text = re.sub(r"(?i)eveonline://\S*", "eveonline://[redacted]", text)
    text = re.sub(r"(?i)(authorization:\s*(?:bearer|basic)\s+)\S+", r"\1[redacted]", text)
    return re.sub(
        r"(?i)(\b(?:access_token|refresh_token|id_token|client_secret|code_verifier)=)[^&\s]+",
        r"\1[redacted]", text,
    )


def log_directory():
    directory = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share"))) / "logs"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)
    return directory


def formatter():
    result = logging.Formatter(
        "%(asctime)sZ %(levelname)s [controller pid=%(process)d] %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    result.converter = time.gmtime
    return result


def file_handler(directory, filename):
    handler = RotatingFileHandler(
        directory / filename, maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUPS,
        encoding="utf-8",
    )
    handler.setFormatter(formatter())
    return handler


def create_logger(filename):
    logger = logging.getLogger(filename)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    console = logging.StreamHandler()
    console.setFormatter(formatter())
    logger.addHandler(console)
    try:
        logger.addHandler(file_handler(log_directory(), filename))
    except OSError as error:
        logger.warning("Unable to open %s: %s", filename, error)
    return logger


def startup_error(error):
    # Failed secondary invocations and early import/bus errors have no primary
    # logger. Use their own rotating log, with an inter-process rotation lock.
    message = redact(str(error))
    print("EveController:", message, file=sys.stderr, flush=True)
    try:
        directory = log_directory()
        with (directory / ".startup.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            handler = file_handler(directory, "controller-startup.log")
            try:
                record = logging.LogRecord(
                    "controller-startup", logging.ERROR, __file__, 0, message, (), None,
                )
                handler.handle(record)
            finally:
                handler.close()
    except OSError as log_error:
        print("EveController: unable to save startup error:", log_error, file=sys.stderr)


try:
    from gi.repository import Gio, GLib
except ImportError as error:
    startup_error(error)
    raise

# Flatpak's filtered session bus already permits this app's namespace.
BUS_NAME = "com.eveonline.EveOnline.Controller"
OBJECT_PATH = "/com/eveonline/EveOnline/Controller"
IFACE = BUS_NAME
EVE_RUN_INTERNAL = "/app/bin/eve-run-internal"
PREVIEW_RUN_INTERNAL = "/app/bin/eve-o-run-internal"

DBUS_NAME = "org.freedesktop.DBus"
DBUS_PATH = "/org/freedesktop/DBus"
REQUEST_NAME_DO_NOT_QUEUE = 4
REQUEST_NAME_PRIMARY_OWNER = 1
REQUEST_NAME_EXISTS = 3

INTROSPECTION_XML = f"""
<node>
  <interface name='{IFACE}'>
    <method name='RunEve'>
      <arg type='s' name='uri' direction='in'/>
    </method>
    <method name='RunPreview'/>
  </interface>
</node>
"""


def validate_uri(uri):
    # The EVE launcher supports this scheme, or an ordinary launch with no URI.
    # Do not accept command-line options or other URL schemes over D-Bus.
    if uri and (
        not uri.startswith("eveonline://")
        or any(ord(c) < 32 or ord(c) == 127 for c in uri)
    ):
        raise ValueError("Expected an eveonline:// URI or an empty string")


def parse_request(args):
    if args and args[0] == "eve" and len(args) in (1, 2):
        uri = args[1] if len(args) == 2 else ""
        validate_uri(uri)
        return "RunEve", GLib.Variant("(s)", (uri,))
    if args == ["preview"]:
        return "RunPreview", GLib.Variant("()", ())
    raise ValueError("Usage: eve-controller eve [eveonline://URI] | preview")


class EveController:
    def __init__(self, connection):
        self.connection = connection
        self.loop = GLib.MainLoop()
        self.primary = False
        self.children = {}
        self.preview_process = None
        self.node_info = Gio.DBusNodeInfo.new_for_xml(INTROSPECTION_XML)

    def launch(self, method, parameters):
        uri = ""
        if method == "RunEve":
            (uri,) = parameters.unpack()
            validate_uri(uri)
            cmd = [EVE_RUN_INTERNAL]
            if uri:
                cmd.append(uri)
            # SSO URIs may contain credentials; never print them.
            self.logger.info("Launching EVE (URI supplied: %s)", bool(uri))
            output_logger = self.launcher_logger
        elif method == "RunPreview":
            if self.preview_process and self.preview_process.poll() is None:
                self.logger.info("EVE-O Preview is already running (pid=%d)", self.preview_process.pid)
                return
            cmd = [PREVIEW_RUN_INTERNAL]
            self.logger.info("Launching EVE-O Preview")
            output_logger = self.preview_logger
        else:
            raise ValueError("Unknown controller method")

        # Only fixed executables, with arguments passed directly (no shell).
        try:
            child = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
            )
        except OSError as error:
            self.logger.error("%s failed to start: %s", method, redact(str(error), uri))
            raise
        self.children[child] = method
        self.logger.info("%s started pid=%d", method, child.pid)
        output_logger.info("%s started pid=%d", method, child.pid)
        # Read concurrently: Wine/Proton can emit enough output to fill a pipe.
        threading.Thread(
            target=self.capture_output, args=(child, output_logger, uri), daemon=True,
        ).start()
        if method == "RunPreview":
            self.preview_process = child

    @staticmethod
    def capture_output(child, logger, uri):
        try:
            with child.stdout:
                for line in child.stdout:
                    message = redact(line.rstrip("\r\n"), uri)
                    if len(message) > 16384:
                        message = message[:16384] + " [truncated]"
                    logger.info("[child pid=%d] %s", child.pid, message)
        except OSError as error:
            logger.warning("Could not read output from pid=%d: %s", child.pid, redact(str(error), uri))

    def reap_children(self):
        for child, method in list(self.children.items()):
            code = child.poll()
            if code is None:
                continue
            output_logger = self.preview_logger if method == "RunPreview" else self.launcher_logger
            level = logging.INFO if code == 0 else logging.WARNING
            for logger in (self.logger, output_logger):
                logger.log(level, "%s pid=%d exited with status %d", method, child.pid, code)
            del self.children[child]
        if self.preview_process and self.preview_process.poll() is not None:
            self.preview_process = None
        return True

    def handle_method_call(
        self, connection, sender, object_path, interface_name, method_name,
        parameters, invocation
    ):
        if not self.primary or interface_name != IFACE or method_name not in (
            "RunEve", "RunPreview"
        ):
            invocation.return_dbus_error(
                DBUS_NAME + ".Error.UnknownMethod", "Unknown controller method"
            )
            return

        self.logger.info("Received %s via D-Bus", method_name)
        try:
            self.launch(method_name, parameters)
        except ValueError as error:
            self.logger.warning("Rejected %s: %s", method_name, redact(str(error)))
            invocation.return_dbus_error(DBUS_NAME + ".Error.InvalidArgs", str(error))
        except OSError:
            invocation.return_dbus_error(IFACE + ".Error.LaunchFailed", "Unable to start application")
        else:
            invocation.return_value(None)

    def request_name(self):
        # RequestName is atomic. Never queue a second sandbox as the controller.
        reply = self.connection.call_sync(
            DBUS_NAME, DBUS_PATH, DBUS_NAME, "RequestName",
            GLib.Variant("(su)", (BUS_NAME, REQUEST_NAME_DO_NOT_QUEUE)),
            GLib.VariantType.new("(u)"),
            Gio.DBusCallFlags.NONE, 5000, None,
        )
        return reply.unpack()[0]

    def forward(self, method, parameters):
        self.connection.call_sync(
            BUS_NAME, OBJECT_PATH, IFACE, method, parameters,
            GLib.VariantType.new("()"),
            Gio.DBusCallFlags.NO_AUTO_START, 10000, None,
        )

    def run(self, method, parameters):
        # Register before attempting ownership so an incoming request can be
        # handled as soon as this sandbox becomes the primary controller.
        registration_id = self.connection.register_object(
            OBJECT_PATH, self.node_info.interfaces[0],
            self.handle_method_call, None, None,
        )
        if not registration_id:
            raise RuntimeError("Unable to register the controller object")

        try:
            result = self.request_name()
            if result == REQUEST_NAME_EXISTS:
                # Another sandbox won. Forward exactly once and exit; don't
                # attempt a local launch even if the remote call fails.
                self.forward(method, parameters)
                return 0
            if result != REQUEST_NAME_PRIMARY_OWNER:
                raise RuntimeError(f"Unexpected D-Bus name ownership result: {result}")

            self.primary = True
            # Only the primary writes these shared, rotating application logs.
            self.logger = create_logger("controller.log")
            self.launcher_logger = create_logger("eve-launcher.log")
            self.preview_logger = create_logger("eve-o-preview.log")
            self.logger.info(
                "Primary sandbox acquired %s (Python %s, GLib %d.%d.%d)",
                BUS_NAME, sys.version.split()[0],
                GLib.MAJOR_VERSION, GLib.MINOR_VERSION, GLib.MICRO_VERSION,
            )
            self.launch(method, parameters)

            # Keep the sandbox alive even if the launcher exits: Wine clients
            # may outlive their original launcher or Proton wrapper processes.
            self.connection.connect("closed", lambda *_: self.loop.quit())
            source_id = GLib.timeout_add_seconds(2, self.reap_children)
            try:
                if not self.connection.is_closed():
                    self.loop.run()
            except KeyboardInterrupt:
                self.logger.info("Controller interrupted")
            finally:
                GLib.source_remove(source_id)
                self.logger.info("Controller shutting down")
            return 0
        finally:
            self.connection.unregister_object(registration_id)


def main():
    try:
        method, parameters = parse_request(sys.argv[1:])
        connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        return EveController(connection).run(method, parameters)
    except (ValueError, OSError, RuntimeError, GLib.Error) as error:
        startup_error(error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
