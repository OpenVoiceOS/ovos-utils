# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#


import os
from collections import namedtuple
from dataclasses import dataclass
from enum import IntEnum
from threading import Event
from time import sleep, monotonic

from ovos_utils.file_utils import get_temp_path
from ovos_utils.log import LOG


@dataclass
class RuntimeRequirements:
    # to ensure backwards compatibility the default values require internet before skill loading
    # skills in the wild may assume this behaviour and require network on initialization
    # any ovos aware skills should change these as appropriate

    # xxx_before_load is used by skills service
    network_before_load: bool = True
    internet_before_load: bool = True
    gui_before_load: bool = False

    # this allows a skill/plugin to spec if it needs connectivity to handle utterances
    requires_internet: bool = True
    requires_network: bool = True
    requires_gui: bool = False

    # this allows a skill/plugin to spec if it has a fallback for temporary offline events, eg, by having a cache
    no_internet_fallback: bool = False
    no_network_fallback: bool = False
    no_gui_fallback: bool = True  # can work voice only


class MonotonicEvent(Event):
    """Event class with monotonic timeout.

    Normal Event doesn't do wait timeout in a monotonic manner and may be
    affected by changes in system time. This class wraps the Event class
    wait() method with logic guards ensuring monotonic operation.
    """

    def wait_timeout(self, timeout):
        """Wait until the event is set or ``timeout`` monotonic seconds pass.

        Returns True if the event is set.
        """
        result = False
        end_time = monotonic() + timeout

        while not result and (monotonic() < end_time):
            # Wait however many seconds are left until the timeout has passed
            sleep(0.1)  # Mainly a precaution to not busy wait
            remaining_time = end_time - monotonic()
            LOG.debug('Will wait for {} sec for Event'.format(remaining_time))
            result = super().wait(remaining_time)

        return result

    def wait(self, timeout=None):
        if timeout is None:
            return super().wait()
        return self.wait_timeout(timeout)


class ProcessState(IntEnum):
    """Oredered enum to make state checks easy.

    For example Alive can be determined using >= ProcessState.ALIVE,
    which will return True if the state is READY as well as ALIVE.
    """
    NOT_STARTED = 0
    STARTED = 1
    ERROR = 2
    STOPPING = 3
    ALIVE = 4
    READY = 5


# Process state change callback mappings.
_STATUS_CALLBACKS = [
    'on_started',
    'on_alive',
    'on_ready',
    'on_error',
    'on_stopping',
]

StatusCallbackMap = namedtuple(
    'CallbackMap',
    _STATUS_CALLBACKS,
    defaults=(None,) * len(_STATUS_CALLBACKS),
)


class ProcessStatus:
    """Process status tracker.

    The class tracks process status and execute callback methods on
    state changes as well as replies to messagebus queries of the
    process status.

    Args:
        name (str): process name, will be used to create the messagebus
                    messagetype "mycroft.{name}...".
        bus (MessageBusClient): Connection to the Mycroft messagebus.
        callback_map (StatusCallbackMap): optionally, status callbacks for the
                                          various status changes.
    """

    def __init__(self, name, bus=None, callback_map=None, namespace="mycroft"):
        self.name = name
        self._namespace = namespace
        self.callbacks = callback_map or StatusCallbackMap()
        self.state = ProcessState.NOT_STARTED

        # Messagebus connection
        self.bus = None
        if bus:
            self.bind(bus)

    def bind(self, bus):
        self.bus = bus
        self.bus.on(f'{self._namespace}.{self.name}.is_alive', self.check_alive)
        self.bus.on(f'{self._namespace}.{self.name}.is_ready', self.check_ready)

        # The next one is for backwards compatibility
        self.bus.on(f'mycroft.{self.name}.all_loaded', self.check_ready)

    def unbind(self):
        """Stop answering status queries.

        Removes only the handlers of this instance: another instance with the
        same name keeps its own.
        """
        if not self.bus:
            return
        self.bus.remove(f'{self._namespace}.{self.name}.is_alive', self.check_alive)
        self.bus.remove(f'{self._namespace}.{self.name}.is_ready', self.check_ready)
        self.bus.remove(f'mycroft.{self.name}.all_loaded', self.check_ready)

    def check_alive(self, message=None):
        """Return True if the process is alive; answer ``message`` if given."""
        is_alive = self.state >= ProcessState.ALIVE
        if message:
            self.bus.emit(message.response(data={'status': is_alive}))
        return is_alive

    def check_ready(self, message=None):
        """Return True if the process is ready; answer ``message`` if given."""
        is_ready = self.state >= ProcessState.READY
        if message:
            self.bus.emit(message.response(data={'status': is_ready}))
        return is_ready

    def set_started(self):
        """Process is started."""
        self.state = ProcessState.STARTED
        if self.callbacks.on_started:
            self.callbacks.on_started()

    def set_alive(self):
        """Basic loading is done."""
        self.state = ProcessState.ALIVE
        if self.callbacks.on_alive:
            self.callbacks.on_alive()

    def set_ready(self):
        """All loading is done."""
        self.state = ProcessState.READY
        if self.callbacks.on_ready:
            self.callbacks.on_ready()

    def set_stopping(self):
        """Process shutdown has started."""
        self.state = ProcessState.STOPPING
        if self.callbacks.on_stopping:
            self.callbacks.on_stopping()

    def set_error(self, err=''):
        """An error has occured and the process is non-functional."""
        # Intentionally leave is_started True
        self.state = ProcessState.ERROR
        if self.callbacks.on_error:
            self.callbacks.on_error(err)


class Signal:
    """
    Capture and replace a signal handler with a user supplied function.
    The user supplied function is always called first then the previous
    handler, if it exists, will be called.  It is possible to chain several
    signal handlers together by creating multiply instances of objects of
    this class, providing a  different user functions for each instance.  All
    provided user functions will be called in LIFO order.
    """

    def __init__(self, sig_value, func):
        """Install ``func`` as the handler of signal ``sig_value``."""
        from signal import signal, SIG_DFL, default_int_handler, SIG_IGN

        self.__sig_value = sig_value
        self.__user_func = func  # store user passed function
        self.__previous_func = signal(sig_value, self)
        self.__previous_func = {  # Convert signal codes to functions
            SIG_DFL: default_int_handler,
            SIG_IGN: lambda a, b: None
        }.get(self.__previous_func, self.__previous_func)

    def __call__(self, signame, sf):
        """Run the user handler, then the handler it replaced."""
        self.__user_func()
        self.__previous_func(signame, sf)

    def __del__(self):
        """Restore the handler this instance replaced."""
        from signal import signal
        signal(self.__sig_value, self.__previous_func)


class PIDLock:
    """
    Create and maintains the PID lock file for this application process.
    The PID lock file is located in /tmp/mycroft/*.pid.  If another process
    of the same type is started, this class will 'attempt' to stop the
    previously running process and then change the process ID in the lock file.
    """

    @classmethod
    def init(cls):
        # TODO: Path to deprecation
        try:
            from ovos_config.meta import get_xdg_base
            base_dir = get_xdg_base()
        except ImportError:
            LOG.warning("ovos-config not available, using default "
                        "'mycroft' basedir")
            base_dir = "mycroft"
        cls.DIRECTORY = cls.DIRECTORY or get_temp_path(base_dir)

    DIRECTORY = None
    FILE = '/{}.pid'

    def __init__(self, service):
        """Lock the service named ``service`` (ie: skills, voice)."""
        PIDLock.init()
        self.__pid = os.getpid()
        self.path = PIDLock.DIRECTORY + PIDLock.FILE.format(service)
        self.set_handlers()
        self.create()

    def set_handlers(self):
        """
        Trap both SIGINT and SIGTERM to gracefully clean up PID files
        """
        from signal import SIGINT, SIGTERM
        self.__handlers = {SIGINT: Signal(SIGINT, self.delete),
                           SIGTERM: Signal(SIGTERM, self.delete)}

    def exists(self):
        """Send SIGKILL to the process named in the lock file, if any."""
        if not os.path.isfile(self.path):
            return
        with open(self.path, 'r') as L:
            try: # TODO - make it work in windows ?
                from signal import SIGKILL
                os.kill(int(L.read()), SIGKILL)
            except Exception as e:
                LOG.error(f"Failed to kill PID {L}: {e}")

    def touch(self):
        """Write the PID of this process to the lock file."""
        os.makedirs(PIDLock.DIRECTORY, exist_ok=True)
        with open(self.path, 'w') as L:
            L.write('{}'.format(self.__pid))

    def create(self):
        """Kill the process that holds the lock, then take the lock."""
        self.exists()
        self.touch()

    def delete(self, *args):
        """Delete the lock file if it holds the PID of this process.

        ``args`` are ignored: this method is a signal handler.
        """
        try:
            with open(self.path, 'r') as L:
                pid = int(L.read())
                if self.__pid == pid:
                    os.unlink(self.path)
        except IOError:
            pass


def reset_sigint_handler():
    """Reset the sigint handler to the default.

    This fixes KeyboardInterrupt not getting raised when started via
    start-mycroft.sh
    """
    from signal import signal, SIGINT, default_int_handler
    signal(SIGINT, default_int_handler)
