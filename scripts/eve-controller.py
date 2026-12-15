#!/usr/bin/env python3
import subprocess
import sys

from gi.repository import Gio, GLib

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
        self.children = []
        self.preview_process = None
        self.node_info = Gio.DBusNodeInfo.new_for_xml(INTROSPECTION_XML)

    def launch(self, method, parameters):
        if method == "RunEve":
            (uri,) = parameters.unpack()
            validate_uri(uri)
            cmd = [EVE_RUN_INTERNAL]
            if uri:
                cmd.append(uri)
            # SSO URIs may contain credentials; never print them.
            print("EveController: launching EVE", flush=True)
        elif method == "RunPreview":
            if self.preview_process and self.preview_process.poll() is None:
                print("EveController: EVE-O Preview is already running", flush=True)
                return
            cmd = [PREVIEW_RUN_INTERNAL]
            print("EveController: launching EVE-O Preview", flush=True)
        else:
            raise ValueError("Unknown controller method")

        # Only fixed executables, with arguments passed directly (no shell).
        child = subprocess.Popen(cmd)
        self.children.append(child)
        if method == "RunPreview":
            self.preview_process = child

    def reap_children(self):
        self.children = [child for child in self.children if child.poll() is None]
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

        try:
            self.launch(method_name, parameters)
        except ValueError as error:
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
            print("EveController: primary sandbox acquired", flush=True)
            self.launch(method, parameters)

            # Keep the sandbox alive even if the launcher exits: Wine clients
            # may outlive their original launcher or Proton wrapper processes.
            self.connection.connect("closed", lambda *_: self.loop.quit())
            source_id = GLib.timeout_add_seconds(2, self.reap_children)
            try:
                if not self.connection.is_closed():
                    self.loop.run()
            except KeyboardInterrupt:
                pass
            finally:
                GLib.source_remove(source_id)
            return 0
        finally:
            self.connection.unregister_object(registration_id)


def main():
    try:
        method, parameters = parse_request(sys.argv[1:])
        connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        return EveController(connection).run(method, parameters)
    except (ValueError, OSError, RuntimeError, GLib.Error) as error:
        print("EveController:", error, file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
