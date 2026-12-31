"""Notification dispatch while validation is deferred."""

from __future__ import annotations

from unittest import TestCase
from unittest.mock import Mock

from traitlets import HasTraits, Int, TraitError, Unicode, validate


class Interval(HasTraits):
    lower = Int(0)
    upper = Int(10)
    label = Unicode("initial")

    @validate("lower", "upper")
    def _check_bounds(self, proposal):
        value = proposal["value"]
        if proposal["trait"].name == "lower":
            if value > self.upper:
                raise TraitError("lower exceeds upper")
        elif value < self.lower:
            raise TraitError("upper below lower")
        return value


class TestHeldDispatch(TestCase):
    def setUp(self):
        self.interval = Interval()
        self.events = []
        self.interval.observe(self.events.append, names=["lower", "upper", "label"])

    def install_recorder(self):
        handler = Mock(wraps=self.interval.notify_change)
        self.interval.notify_change = handler
        return handler

    def test_dispatch_after_validation(self):
        interval = self.interval
        recorder = self.install_recorder()

        with interval.hold_trait_notifications():
            interval.lower = 11
            interval.lower = 12
            interval.upper = 15
            recorder.assert_not_called()
            self.assertEqual(self.events, [])

        self.assertIs(interval.notify_change, recorder)
        self.assertEqual(recorder.call_count, 2)
        self.assertEqual(
            {event.name: (event.old, event.new) for event in self.events},
            {"lower": (0, 12), "upper": (10, 15)},
        )

    def test_nested_holds_share_outer_recorder(self):
        interval = self.interval
        recorder = self.install_recorder()

        with interval.hold_trait_notifications():
            interval.label = "first"
            with interval.hold_trait_notifications():
                interval.label = "second"
            recorder.assert_not_called()
            interval.label = "last"

        recorder.assert_called_once_with(self.events[0])
        self.assertEqual(self.events[0].old, "initial")
        self.assertEqual(self.events[0].new, "last")

    def test_rejected_batch_restores_handler_and_values(self):
        interval = self.interval
        recorder = self.install_recorder()

        with self.assertRaises(TraitError), interval.hold_trait_notifications():
            interval.label = "invalid"
            interval.lower = 20

        self.assertEqual(interval.label, "initial")
        self.assertEqual(interval.lower, 0)
        self.assertEqual(self.events, [])
        recorder.assert_not_called()

        interval.label = "retry"
        recorder.assert_called_once_with(self.events[0])
        self.assertEqual(self.events[0].new, "retry")

    def test_empty_hold_preserves_instance_handler(self):
        interval = self.interval
        recorder = self.install_recorder()

        with interval.hold_trait_notifications():
            pass

        self.assertIs(interval.notify_change, recorder)
        recorder.assert_not_called()

    def test_class_handler_is_not_shadowed(self):
        interval = self.interval
        with interval.hold_trait_notifications():
            interval.lower = 1

        self.assertNotIn("notify_change", vars(interval))
        self.assertEqual(len(self.events), 1)

    def test_dispatch_can_trigger_another_change(self):
        interval = self.interval
        recorder = self.install_recorder()

        def update_label(change):
            interval.label = str(change.new)

        interval.observe(update_label, names="upper")
        with interval.hold_trait_notifications():
            interval.upper = 30

        self.assertEqual(interval.label, "30")
        self.assertEqual(recorder.call_count, 2)
        self.assertEqual([event.name for event in self.events], ["upper", "label"])

    def test_observer_exception_leaves_handler_installed(self):
        interval = self.interval
        recorder = self.install_recorder()

        def fail(change):
            raise RuntimeError("observer failed")

        interval.observe(fail, names="label")
        with (
            self.assertRaisesRegex(RuntimeError, "observer failed"),
            interval.hold_trait_notifications(),
        ):
            interval.label = "new"

        self.assertIs(interval.notify_change, recorder)
        interval.unobserve(fail, names="label")
        interval.label = "recovered"
        self.assertEqual(recorder.call_count, 2)
