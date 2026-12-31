import os
import shutil
import tempfile
import unittest
import importlib
import logging

from os.path import join, dirname, isfile
from unittest.mock import patch, Mock


def _forget_deprecation_logger():
    """Drop the cached OVOS.deprecation logger so a test that patches
    ``LOG.create_logger`` sees the build go through the patch: the real
    ``deprecation_logger`` reuses the cached logger after first creation."""
    from ovos_utils.log import LOG
    LOG._loggers.pop(f"{LOG.name}.deprecation", None)


class TestLog(unittest.TestCase):
    def setUp(self) -> None:
        self.test_dir = tempfile.mkdtemp(prefix="ovos_log_test_")
        self.addCleanup(shutil.rmtree, self.test_dir, ignore_errors=True)

    def test_log(self):
        import ovos_utils.log
        importlib.reload(ovos_utils.log)
        from ovos_utils.log import LOG
        # Default log config
        self.assertEqual(LOG.base_path, "stdout")
        self.assertIsInstance(LOG.fmt, str)
        self.assertIsInstance(LOG.datefmt, str)
        self.assertIsNotNone(LOG.formatter)
        self.assertIsInstance(LOG.max_bytes, int)
        self.assertIsInstance(LOG.backup_count, int)
        self.assertEqual(LOG.name, "OVOS")
        self.assertEqual(LOG.level, "INFO")
        self.assertFalse(LOG.diagnostic_mode)

        # Override from envvars
        os.environ["OVOS_DEFAULT_LOG_NAME"] = "test"
        os.environ["OVOS_DEFAULT_LOG_LEVEL"] = "DEBUG"
        importlib.reload(ovos_utils.log)
        from ovos_utils.log import LOG
        self.assertEqual(LOG.name, "test")
        self.assertEqual(LOG.level, "DEBUG")

        # init log
        test_config = {"path": self.test_dir,
                       "max_bytes": 100000,
                       "backup_count": 0,
                       "level": "WARNING",
                       "diagnostic": True}
        LOG.init(test_config)
        self.assertEqual(LOG.base_path, self.test_dir)
        self.assertEqual(LOG.max_bytes, 100000)
        self.assertEqual(LOG.backup_count, 0)
        self.assertEqual(LOG.level, "WARNING")
        self.assertTrue(LOG.diagnostic_mode)

        log_file = join(LOG.base_path, f"{LOG.name}.log")
        self.assertFalse(isfile(log_file))
        LOG.info("This won't print")
        self.assertFalse(isfile(log_file))
        LOG.warning("This will print")
        self.assertTrue(isfile(log_file))
        with open(log_file) as f:
            lines = f.readlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("This will print\n"))

        # Init with backup
        test_config['max_bytes'] = 2
        test_config['backup_count'] = 1
        test_config['level'] = 'INFO'
        LOG.init(test_config)
        LOG.name = "rotate"
        LOG.info("first")
        LOG.info("second")
        LOG.debug("third")
        log_1 = join(LOG.base_path, f"{LOG.name}.log.1")
        log = join(LOG.base_path, f"{LOG.name}.log")

        # Log rotated once
        with open(log_1) as f:
            lines = f.readlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("first\n"))
        with open(log) as f:
            lines = f.readlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("second\n"))

        LOG.info("fourth")
        # Log rotated again
        with open(log_1) as f:
            lines = f.readlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("second\n"))
        with open(log) as f:
            lines = f.readlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("fourth\n"))

        # Multiple log rotations within a short period of time
        for i in range(100):
            LOG.info(str(i))
        with open(log_1) as f:
            lines = f.readlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("98\n"))
        with open(log) as f:
            lines = f.readlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("99\n"))

    def test_disabled_levels_skip_call_site_resolution(self):
        from ovos_utils.log import LOG

        cases = [
            ("debug", logging.DEBUG, logging.INFO),
            ("info", logging.INFO, logging.WARNING),
            ("warning", logging.WARNING, logging.ERROR),
            ("error", logging.ERROR, logging.CRITICAL),
            ("exception", logging.ERROR, logging.CRITICAL),
        ]
        for method_name, _record_level, configured_level in cases:
            with self.subTest(method=method_name), \
                    patch.object(LOG, "level", configured_level), \
                    patch.object(LOG, "_get_real_logger") as get_logger:
                getattr(LOG, method_name)("not emitted")
            get_logger.assert_not_called()

    def test_enabled_levels_keep_existing_logger_path(self):
        from ovos_utils.log import LOG

        cases = [
            ("debug", logging.DEBUG),
            ("info", logging.INFO),
            ("warning", logging.WARNING),
            ("error", logging.ERROR),
            ("exception", logging.ERROR),
        ]
        for method_name, configured_level in cases:
            logger = Mock()
            with self.subTest(method=method_name), \
                    patch.object(LOG, "level", configured_level), \
                    patch.object(LOG, "_get_real_logger",
                                 return_value=logger):
                getattr(LOG, method_name)("emitted: %s", "value")
            getattr(logger, method_name).assert_called_once_with(
                "emitted: %s", "value")

    def test_is_enabled_for_accepts_named_and_numeric_levels(self):
        from ovos_utils.log import LOG

        with patch.object(LOG, "level", "DEBUG"):
            self.assertTrue(LOG.is_enabled_for(logging.DEBUG))
        with patch.object(LOG, "level", "INFO"):
            self.assertFalse(LOG.is_enabled_for(logging.DEBUG))
            self.assertTrue(LOG.is_enabled_for(logging.WARNING))
        with patch.object(LOG, "level", logging.ERROR):
            self.assertFalse(LOG.is_enabled_for(logging.WARNING))
            self.assertTrue(LOG.is_enabled_for(logging.ERROR))

    def test_is_enabled_for_honors_global_disable(self):
        from ovos_utils.log import LOG

        original_disable = logging.root.manager.disable
        try:
            logging.disable(logging.CRITICAL)
            with patch.object(LOG, "level", "DEBUG"):
                self.assertFalse(LOG.is_enabled_for(logging.DEBUG))
        finally:
            logging.disable(original_disable)

    def test_is_enabled_for_uses_effective_root_level_for_notset(self):
        from ovos_utils.log import LOG

        with patch.object(LOG, "level", logging.NOTSET), \
                patch.object(logging.root, "getEffectiveLevel",
                             return_value=logging.INFO):
            self.assertFalse(LOG.is_enabled_for(logging.DEBUG))
            self.assertTrue(LOG.is_enabled_for(logging.WARNING))

    @patch("ovos_utils.log.get_logs_config")
    @patch("ovos_config.Configuration.set_config_watcher")
    def test_init_service_logger(self, set_config_watcher, log_config):
        from ovos_utils.log import init_service_logger, LOG

        # Test log init with default config
        log_config.return_value = dict()
        LOG.level = "ERROR"
        init_service_logger("default")
        from ovos_utils.log import LOG
        set_config_watcher.assert_called_once()
        self.assertEqual(LOG.name, "default")
        self.assertEqual(LOG.level, "ERROR")

        # Test log init with config
        set_config_watcher.reset_mock()
        log_config.return_value = {"path": self.test_dir,
                                   "level": "DEBUG"}
        init_service_logger("configured")
        from ovos_utils.log import LOG
        set_config_watcher.assert_called_once()
        self.assertEqual(LOG.name, "configured")
        self.assertEqual(LOG.level, "DEBUG")
        LOG.debug("This will print")
        self.assertTrue(isfile(join(self.test_dir, "configured.log")))

    @patch("ovos_utils.log.LOG.create_logger")
    def test_log_deprecation(self, create_logger):
        _forget_deprecation_logger()
        fake_log = Mock()
        log_warning = fake_log.warning
        create_logger.return_value = fake_log
        from ovos_utils.log import log_deprecation

        log_deprecation("test")
        create_logger.assert_called_once()
        log_msg = log_warning.call_args[0][0]
        self.assertIn('version=Unknown', log_msg, log_msg)
        self.assertIn('test', log_msg, log_msg)

        log_deprecation()
        log_msg = log_warning.call_args[0][0]
        self.assertIn('version=Unknown', log_msg, log_msg)
        self.assertIn('DEPRECATED', log_msg, log_msg)

    @patch("ovos_utils.log.LOG.create_logger")
    def test_deprecated_decorator(self, create_logger):
        _forget_deprecation_logger()
        fake_log = Mock()
        log_warning = fake_log.warning
        create_logger.return_value = fake_log
        from ovos_utils.log import deprecated
        import sys
        sys.path.insert(0, dirname(__file__))
        from deprecation_helper import deprecated_function, Deprecated
        deprecated_function()
        log_warning.assert_called_once()
        log_msg = log_warning.call_args[0][0]
        self.assertIn('version=0.1.0', log_msg, log_msg)
        self.assertIn('test_log', log_msg, log_msg)
        self.assertIn('imported deprecation', log_msg, log_msg)

        Deprecated()
        log_msg = log_warning.call_args[0][0]
        self.assertIn('version=0.2.0', log_msg, log_msg)
        self.assertIn('Class Deprecated', log_msg, log_msg)

        call_arg = None

        @deprecated("test deprecation", "1.0.0")
        def _deprecated_function(test_arg):
            nonlocal call_arg
            call_arg = test_arg

        _deprecated_function("test")
        self.assertEqual(call_arg, "test")
        log_msg = log_warning.call_args[0][0]
        self.assertIn('version=1.0.0', log_msg, log_msg)
        self.assertIn('test deprecation', log_msg, log_msg)

    @patch("ovos_utils.log.LOG.create_logger")
    def test_log_deprecation_dedupe(self, create_logger):
        _forget_deprecation_logger()
        fake_log = Mock()
        log_warning = fake_log.warning
        create_logger.return_value = fake_log
        import ovos_utils.log
        from ovos_utils.log import log_deprecation, deprecated
        ovos_utils.log._logged_deprecations.clear()
        ovos_utils.log._logged_deprecations_fast.clear()

        # Repeated calls from the same caller only log once
        for _ in range(10):
            log_deprecation("repeated deprecation")
        log_warning.assert_called_once()
        log_msg = log_warning.call_args[0][0]
        self.assertIn('repeated deprecation', log_msg, log_msg)

        # A different message still logs
        log_deprecation("other deprecation")
        self.assertEqual(log_warning.call_count, 2)
        log_msg = log_warning.call_args[0][0]
        self.assertIn('other deprecation', log_msg, log_msg)

        # Deprecated decorator is also deduplicated
        @deprecated("decorated deprecation", "1.0.0")
        def _deprecated_function():
            pass

        for _ in range(10):
            _deprecated_function()
        self.assertEqual(log_warning.call_count, 3)
        log_msg = log_warning.call_args[0][0]
        self.assertIn('decorated deprecation', log_msg, log_msg)

    @patch("ovos_utils.log.LOG.create_logger")
    def test_log_deprecation_dedupe_skips_stack_walk(self, create_logger):
        _forget_deprecation_logger()
        fake_log = Mock()
        create_logger.return_value = fake_log
        import ovos_utils.log
        from ovos_utils.log import log_deprecation
        ovos_utils.log._logged_deprecations.clear()
        ovos_utils.log._logged_deprecations_fast.clear()

        with patch("ovos_utils.log.inspect.stack",
                   wraps=ovos_utils.log.inspect.stack) as stack_mock:
            for _ in range(3):
                log_deprecation("perf guard deprecation")
        # Only the first call (populating the dedup set) may walk the stack;
        # deduplicated repeats must short-circuit before `inspect.stack()`.
        self.assertLessEqual(stack_mock.call_count, 1, stack_mock.call_count)
        fake_log.warning.assert_called_once()

    @patch("ovos_utils.log.get_logs_config")
    @patch("ovos_utils.log.LOG")
    def test_monitor_log_level(self, log, get_config):
        from ovos_utils.log import _monitor_log_level

        log.name = "TEST"
        get_config.return_value = {"changed": False}

        _monitor_log_level()
        get_config.assert_called_once_with("TEST")
        log.init.assert_called_once_with(get_config.return_value)
        log.info.assert_called_once()

        # Callback with no change
        _monitor_log_level()
        self.assertEqual(get_config.call_count, 2)
        log.init.assert_called_once_with(get_config.return_value)
        log.info.assert_called_once()

        # Callback with change
        get_config.return_value["changed"] = True
        _monitor_log_level()
        self.assertEqual(get_config.call_count, 3)
        self.assertEqual(log.init.call_count, 2)
        log.init.assert_called_with(get_config.return_value)

    def test_get_logs_config(self):
        from ovos_utils.log import get_logs_config
        valid_config = {"level": "DEBUG",
                        "path": self.test_dir,
                        "max_bytes": 1000,
                        "backup_count": 2,
                        "diagnostic": False}
        valid_config_2 = {"max_bytes": 100000,
                          "diagnostic": True}
        logs_config = {"path": self.test_dir,
                       "max_bytes": 1000,
                       "backup_count": 2,
                       "diagnostic": False}
        legacy_config = {"log_level": "DEBUG",
                         "logs": logs_config}

        logging_config = {"logging": {"log_level": "DEBUG",
                                      "logs": logs_config,
                                      "test_service": {"log_level": "WARNING",
                                                       "logs": valid_config_2}
                                      }
                          }

        # Test original config with `logs` section and no `logging` section
        self.assertEqual(get_logs_config("", legacy_config), valid_config)

        # Test `logging.logs` config with no service config
        self.assertEqual(get_logs_config("service", logging_config), valid_config)

        # Test `logging.logs` config with `logging.<service>` overrides
        expected_config = {**valid_config_2, **{"level": "WARNING"}}
        self.assertEqual(get_logs_config("test_service", logging_config),
                         expected_config)

        # Test `logs` config with `logging.<service>` overrides
        logging_config["logs"] = logging_config["logging"].pop("logs")
        self.assertEqual(get_logs_config("test_service", logging_config),
                         expected_config)

        # Test `logging.<service>` config with no `logs` or `logging.logs`
        logging_config["logging"].pop("log_level")
        logging_config.pop("logs")
        self.assertEqual(get_logs_config("test_service", logging_config),
                         expected_config)

    @patch("ovos_utils.log.get_logs_config")
    def test_get_log_path(self, get_config):
        from ovos_utils.log import get_log_path

        real_log_path = join(dirname(__file__), "test_logs")
        test_paths = [self.test_dir, dirname(__file__), real_log_path]

        # Test with multiple populated directories
        self.assertEqual(get_log_path("real", test_paths), real_log_path)
        self.assertIsNone(get_log_path("fake", test_paths))

        # Test path from configuration
        get_config.return_value = {"path": self.test_dir}
        self.assertEqual(get_log_path("test"), self.test_dir)
        get_config.assert_called_once_with(service_name="test")

    def test_get_log_path_broken_symlink(self):
        from ovos_utils.log import get_log_path

        symlink_path = join(self.test_dir, "broken.log")
        os.symlink(join(self.test_dir, "does_not_exist.log"), symlink_path)
        try:
            self.assertEqual(get_log_path("broken", [self.test_dir]),
                              self.test_dir)
        finally:
            os.unlink(symlink_path)

    @patch('ovos_config.Configuration')
    def test_get_log_paths(self, config):
        from ovos_utils.log import get_log_paths

        config_no_modules = {"logging": {"logs": {"path": "default_path"}}}

        # Test default config path from Configuration (no module overrides)
        config.return_value = config_no_modules
        self.assertEqual(get_log_paths(), {"default_path"})

        # Test services with different configured paths
        config_multi_modules = {"logging": {"logs": {"path": "default_path"},
                                            "module_1": {"path": "path_1"},
                                            "module_2": {"path": "path_2"},
                                            "module_3": {"path": "path_1"}}}
        self.assertEqual(get_log_paths(config_multi_modules),
                         {"default_path", "path_1", "path_2"})


    @patch('ovos_utils.log.get_log_paths')
    def test_get_available_logs(self, get_log_paths):
        from ovos_utils.log import get_available_logs

        # Test with specified directories containing logs and other files
        real_log_path = join(dirname(__file__), "test_logs")
        get_log_paths.return_value = [dirname(__file__), real_log_path]
        self.assertEqual(get_available_logs(), ["real"])

        # Test with no log directories
        self.assertEqual(get_available_logs([dirname(__file__)]), [])
        get_log_paths.return_value = []
        self.assertEqual(get_available_logs(), [])


class TestDeprecationLogger(unittest.TestCase):
    """#447: every deprecation goes to one fixed child logger a deployment
    can filter or route, and the message still names the call site."""

    def setUp(self):
        import ovos_utils.log
        ovos_utils.log._logged_deprecations.clear()
        ovos_utils.log._logged_deprecations_fast.clear()

    def _capture(self, name):
        records = []

        class _Keep(logging.Handler):
            def emit(self, record):
                records.append(record)

        handler = _Keep()
        logger = logging.getLogger(name)
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, handler)
        return records

    def test_deprecation_logs_under_the_fixed_child_logger(self):
        from ovos_utils.log import LOG, log_deprecation
        records = self._capture(f"{LOG.name}.deprecation")
        log_deprecation("child logger deprecation", "9.9.9")
        self.assertEqual(len(records), 1, records)
        record = records[0]
        self.assertEqual(record.name, f"{LOG.name}.deprecation")
        message = record.getMessage()
        self.assertIn("version=9.9.9", message)
        self.assertIn("child logger deprecation", message)
        # the call site that used to be the logger name is in the message
        self.assertIn("Origin=", message)
        self.assertIn("test_log", message)
        self.assertIn("Caller=", message)

    def test_propagate_set_by_a_deployment_survives_later_deprecations(self):
        from ovos_utils.log import LOG, deprecation_logger, log_deprecation
        name = f"{LOG.name}.deprecation"
        # the logger exists before the deployment configures it
        self.assertTrue(deprecation_logger().propagate)
        logging.getLogger(name).propagate = False
        self.addCleanup(setattr, logging.getLogger(name), "propagate", True)
        log_deprecation("first after the deployment set propagate", "9.9.9")
        log_deprecation("second after the deployment set propagate", "9.9.9")
        self.assertFalse(logging.getLogger(name).propagate)
        self.assertIs(deprecation_logger(), logging.getLogger(name))

    def test_a_filter_on_the_child_logger_drops_the_record(self):
        from ovos_utils.log import LOG, log_deprecation
        name = f"{LOG.name}.deprecation"
        records = self._capture(name)

        class _Drop(logging.Filter):
            def filter(self, record):
                return "Deprecation version=" not in record.getMessage()

        # control: without the filter the record reaches the child logger
        log_deprecation("unfiltered deprecation", "9.9.9")
        self.assertEqual(len(records), 1, records)

        logger = logging.getLogger(name)
        drop = _Drop()
        logger.addFilter(drop)
        self.addCleanup(logger.removeFilter, drop)
        log_deprecation("filtered deprecation", "9.9.9")
        self.assertEqual(len(records), 1, records)
        self.assertIn("unfiltered", records[0].getMessage())



def _level_method(log):
    # stands in for LOG.info(): the caller is two frames above _get_real_logger
    return log._get_real_logger()


def _named_caller(log):
    return _level_method(log).name


class TestRealLoggerName(unittest.TestCase):
    def test_names_the_caller_without_walking_the_stack(self):
        from unittest.mock import patch
        from ovos_utils.log import LOG
        with patch.object(LOG, "diagnostic_mode", False), \
                patch("inspect.stack", side_effect=AssertionError("inspect.stack called")), \
                patch("inspect.getmodule", side_effect=AssertionError("inspect.getmodule called")):
            name = _named_caller(LOG)
        module, function, line = name.split(" - ")[-1].split(":")
        self.assertEqual(module, __name__)
        self.assertEqual(function, "_named_caller")
        self.assertTrue(line.isdigit())


class TestCreateLoggerThreads(unittest.TestCase):
    """Two threads that make a call site's first log call at once share one logger."""

    def test_concurrent_first_calls_add_one_handler(self):
        import threading
        import time
        from ovos_utils.log import LOG

        name = "test - concurrent:first_call:1"
        LOG._loggers.pop(name, None)
        logging.getLogger(name).handlers.clear()
        real_get_logger = logging.getLogger

        def slow_get_logger(logger_name=None):
            # widens the window between the cache check and the handler add,
            # which is where two threads used to both add a handler
            time.sleep(0.02)
            return real_get_logger(logger_name)

        start = threading.Barrier(8)
        loggers = []

        def first_call():
            start.wait()
            loggers.append(LOG.create_logger(name))

        with patch("ovos_utils.log.logging.getLogger", side_effect=slow_get_logger), \
                patch.object(LOG, "base_path", "stdout"):
            threads = [threading.Thread(target=first_call) for _ in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(10)
            # every worker has stopped before the patches are undone
            self.assertFalse(any(thread.is_alive() for thread in threads))
        try:
            self.assertEqual(len(loggers), 8)
            self.assertEqual(len({id(logger) for logger in loggers}), 1)
            self.assertEqual(len(loggers[0].handlers), 1)
        finally:
            LOG._loggers.pop(name, None)
            real_get_logger(name).handlers.clear()

    def test_a_known_logger_is_returned_without_the_lock(self):
        from ovos_utils.log import LOG

        name = "test - known:logger:1"
        logger = LOG.create_logger(name)
        try:
            with patch.object(LOG, "_create_lock") as lock:
                self.assertIs(LOG.create_logger(name), logger)
            lock.__enter__.assert_not_called()
        finally:
            LOG._loggers.pop(name, None)
            logging.getLogger(name).handlers.clear()
