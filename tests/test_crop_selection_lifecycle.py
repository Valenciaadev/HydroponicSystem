"""Queued crop intents belong to one visible page lifetime, not just a user ID."""
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QEvent
from PyQt5.QtTest import QSignalSpy

from tests import test_crop_read_responsiveness as fixtures
from views import crop_management_view as crops


class CropSelectionLifecycleTests(unittest.TestCase):
    setUpClass = fixtures.CropReadResponsivenessTests.__dict__['setUpClass']
    setUp = fixtures.CropReadResponsivenessTests.setUp
    tearDown = fixtures.CropReadResponsivenessTests.tearDown
    view = fixtures.CropReadResponsivenessTests.view
    wait = fixtures.CropReadResponsivenessTests.wait

    def reopen(self, view):
        with patch.object(crops, 'get_crops', return_value=fixtures.ROWS), \
                patch.object(crops, 'get_sensors_data', return_value=fixtures.RANGES):
            view.show()
            self.wait(lambda: not view._reader.running and not view._selection_writer.running)

    def test_same_user_hide_and_reopen_cannot_revive_queued_mutation(self):
        view = self.view()
        with patch.object(view, '_queue_crop_selection') as queue:
            view.handle_crop_selection(8)
        callback = queue.call_args.args[0]
        view.hide()
        self.reopen(view)
        spy = QSignalSpy(view.crop_changed)
        with patch.object(crops, 'update_crop_selection') as write:
            callback()
        write.assert_not_called()
        self.assertFalse(view._selection_pending)
        self.assertEqual(list(spy), [])
        self.assertEqual(view._loaded_crops, fixtures.ROWS)

    def test_hidden_page_cannot_queue_a_new_mutation_via_direct_call(self):
        view = self.view()
        view.hide()
        with patch.object(view, '_queue_crop_selection') as queue, \
                patch.object(crops, 'update_crop_selection') as write:
            view.handle_crop_selection(8)
        queue.assert_not_called()
        write.assert_not_called()
        self.assertFalse(view._selection_pending)

    def test_old_callback_cannot_clear_or_execute_new_selection(self):
        view = self.view()
        with patch.object(view, '_queue_crop_selection') as queue:
            view.handle_crop_selection(8)
        old = queue.call_args.args[0]
        view.hide()
        self.reopen(view)
        with patch.object(view, '_queue_crop_selection') as queue:
            view.handle_crop_selection(7)
        queue.assert_called_once()
        current = queue.call_args.args[0]
        spy = QSignalSpy(view.crop_changed)
        with patch.object(crops, 'update_crop_selection', return_value=True) as write, \
                patch.object(crops, 'get_crops', return_value=fixtures.ROWS), \
                patch.object(crops, 'get_sensors_data', return_value=fixtures.RANGES):
            old()
            write.assert_not_called()
            self.assertTrue(view._selection_pending)
            current()
            self.wait(lambda: not view._reader.running and not view._selection_writer.running)
        write.assert_called_once_with(7)
        self.assertEqual(list(spy), [[7]])
        self.assertFalse(view._selection_pending)

    def test_callback_is_one_shot_even_if_delivered_again(self):
        view = self.view()
        with patch.object(view, '_queue_crop_selection') as queue:
            view.handle_crop_selection(8)
        callback = queue.call_args.args[0]
        with patch.object(crops, 'update_crop_selection', return_value=True) as write, \
                patch.object(crops, 'get_crops', return_value=fixtures.SELECTED), \
                patch.object(crops, 'get_sensors_data', return_value=fixtures.RANGES):
            callback()
            self.wait(lambda: not view._reader.running and not view._selection_writer.running)
            callback()
            self.wait(lambda: not view._reader.running and not view._selection_writer.running)
        write.assert_called_once_with(8)

    def test_hide_during_postwrite_read_drops_confirmation_and_releases_guard(self):
        view = self.view()
        read, entered, release = fixtures.CropReadResponsivenessTests.delayed(self, fixtures.SELECTED)
        spy = QSignalSpy(view.crop_changed)
        with patch.object(view, '_queue_crop_selection') as queue:
            view.handle_crop_selection(8)
        with patch.object(crops, 'update_crop_selection', return_value=True) as write, \
                patch.object(crops, 'get_crops', side_effect=read), \
                patch.object(crops, 'get_sensors_data', return_value=fixtures.RANGES):
            queue.call_args.args[0]()
            self.wait(entered.is_set)
            view.hide()
            self.assertFalse(view._selection_pending)
            release.set()
            self.wait(lambda: not view._reader.running)
        write.assert_called_once_with(8)
        self.assertEqual(list(spy), [])
        self.reopen(view)
        self.assertTrue(view.select_crop_button.isEnabled())
        self.assertEqual(view._loaded_crops, fixtures.ROWS)

    def test_lifetime_change_inside_write_does_not_emit_or_schedule_old_refresh(self):
        for confirmed in (True, False):
            with self.subTest(confirmed=confirmed):
                view = self.view()
                spy = QSignalSpy(view.crop_changed)
                with patch.object(view, '_queue_crop_selection') as queue:
                    view.handle_crop_selection(8)
                def write(crop_id):
                    view.hide()
                    self.reopen(view)
                    return confirmed
                with patch.object(crops, 'update_crop_selection', side_effect=write) as update, \
                        patch.object(view, 'load_crops_async', wraps=view.load_crops_async) as refresh, \
                        patch.object(view, '_start_crop_write', side_effect=lambda crop_id, context, op:
                                     view.finalize_db_update(crop_id, _context=context)):
                    # This reentrant probe targets the synchronous compatibility
                    # entrypoint. Worker lifecycle changes occur on Qt in the
                    # separate async-write suite, never from a worker QWidget.
                    queue.call_args.args[0]()
                update.assert_called_once_with(8)
                # Exactly the explicit reopen read, not a second postwrite read.
                self.assertEqual(refresh.call_count, 1)
                self.assertEqual(list(spy), [])
                self.assertIsNone(view._selection_refresh)
                self.assertFalse(view._selection_pending)
                view.close()

    def test_close_and_reopen_does_not_execute_a_prior_click(self):
        view = self.view()
        with patch.object(view, '_queue_crop_selection') as queue:
            view.handle_crop_selection(8)
        view.close()
        self.reopen(view)
        with patch.object(crops, 'update_crop_selection') as write:
            queue.call_args.args[0]()
        write.assert_not_called()
        self.assertFalse(view._selection_pending)

    def test_sync_compatibility_still_confirms_only_once(self):
        view = self.view()
        view._defer_load = False
        spy = QSignalSpy(view.crop_changed)
        with patch.object(view, '_queue_crop_selection') as queue, \
                patch.object(crops, 'update_crop_selection', return_value=True) as write, \
                patch.object(crops, 'get_crops', return_value=fixtures.SELECTED), \
                patch.object(crops, 'get_sensors_data', return_value=fixtures.RANGES):
            view.handle_crop_selection(8)
            queue.call_args.args[0]()
        write.assert_called_once_with(8)
        self.assertEqual(list(spy), [[8]])
        self.assertFalse(view._selection_pending)

    def test_destroyed_view_never_enters_queued_callback(self):
        view = self.view()
        with patch.object(view, '_finalize_queued_selection') as finalize, \
                patch.object(crops, 'update_crop_selection') as write:
            view.handle_crop_selection(8)
            self.views.remove(view)
            view.deleteLater()
            self.app.sendPostedEvents(None, QEvent.DeferredDelete)
            self.app.processEvents()
        finalize.assert_not_called()
        write.assert_not_called()

    def test_real_owned_timer_cannot_revive_intent_on_reopen(self):
        view = self.view()
        with patch.object(crops, 'update_crop_selection') as write:
            view.handle_crop_selection(8)
            view.hide()
            self.reopen(view)
            self.app.processEvents()
        write.assert_not_called()
        self.assertFalse(view._selection_pending)

    def test_identity_provider_reentry_cannot_recapture_new_page_lifetime(self):
        view = self.view()
        def identity():
            view.hide()
            return 7
        with patch.object(self.parent, 'get_authenticated_user_id', side_effect=identity), \
                patch.object(view, '_queue_crop_selection') as queue:
            view.handle_crop_selection(8)
        queue.assert_not_called()
        self.assertFalse(view._selection_pending)

    def test_old_finalizer_cannot_release_new_intent_created_inside_write(self):
        view = self.view()
        spy = QSignalSpy(view.crop_changed)
        callbacks = []
        with patch.object(view, '_queue_crop_selection') as queue:
            view.handle_crop_selection(8)
        old = queue.call_args.args[0]
        def write(crop_id):
            if crop_id == 8:
                view.hide()
                self.reopen(view)
                with patch.object(view, '_queue_crop_selection') as queue:
                    view.handle_crop_selection(7)
                callbacks.append(queue.call_args.args[0])
            return True
        with patch.object(crops, 'update_crop_selection', side_effect=write) as update, \
                patch.object(crops, 'get_crops', return_value=fixtures.ROWS), \
                patch.object(crops, 'get_sensors_data', return_value=fixtures.RANGES), \
                patch.object(view, '_start_crop_write', side_effect=lambda crop_id, context, op:
                             view.finalize_db_update(crop_id, _context=context)):
            old()
            self.assertTrue(view._selection_pending)
            self.assertEqual(list(spy), [])
            callbacks[0]()
            self.wait(lambda: not view._reader.running)
        self.assertEqual([call.args for call in update.call_args_list], [(8,), (7,)])
        self.assertEqual(list(spy), [[7]])
        self.assertFalse(view._selection_pending)
