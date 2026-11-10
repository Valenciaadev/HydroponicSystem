import re
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGING = ROOT / "packaging" / "linux"


class LinuxPackagingTests(unittest.TestCase):
    def test_normal_native_camera_uses_canonical_protocol_and_runs_on_both_architectures(self):
        self.assertEqual((ROOT/'services/camera_local_protocol.py').read_bytes(),
                         (ROOT/'edge/src/hydrobox_edge/camera/local_media_protocol.py').read_bytes())
        workflow = (ROOT/'.github/workflows/linux-package.yml').read_text(encoding='utf-8')
        for module in ('tests.test_api_local_camera ', 'tests.test_api_local_camera_ui ',
                       'tests.test_api_local_camera_native '):
            self.assertEqual(workflow.count(module), 2)

    def test_development_camera_codec_import_needs_no_edge_pythonpath_or_http_adapter(self):
        result = subprocess.run([sys.executable, '-I', '-B', '-c',
            'import sys; from runpy import run_path; '
            'codec = run_path('+repr(str(ROOT/'services/camera_local_protocol.py'))+'); '
            'assert codec["header_length"](b"\\x00\\x00\\x00\\x01") == 1; '
            'assert not any("hydrobox_edge.camera" in name for name in sys.modules)'],
            capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_canonical_calendar_changes_trigger_both_package_jobs(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(workflow.count('      - "edge/src/hydrobox_edge/domain/schedule_calculator.py"'), 2)

    def test_local_camera_parser_is_packaged_without_edge_and_tests_run_on_both_architectures(self):
        builder = (ROOT/'packaging/linux/build-deb.sh').read_text(encoding='utf-8')
        self.assertIn('"$SOURCE_ROOT/edge/src/hydrobox_edge/camera/local_media_protocol.py"', builder)
        self.assertIn('"$APP_DIR/services/camera_local_protocol.py"', builder)
        workflow = (ROOT/'.github/workflows/linux-package.yml').read_text(encoding='utf-8')
        self.assertEqual(workflow.count('      - "edge/src/hydrobox_edge/camera/local_media_protocol.py"'), 2)
        self.assertEqual(workflow.count('      - "tests/test_local_camera_ui.py"'), 2)
        for module in ('tests.test_camera_frame_expiry', 'tests.test_camera_local_receiver', 'tests.test_local_camera_client', 'tests.test_local_camera_ui',
                       'tests.integration.test_local_media_receiver', 'tests.integration.test_camera_runtime_preview'):
            self.assertEqual(workflow.count(module), 2)

    def test_api_user_forms_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_user_views.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_user_views \\\n"), 2)

    def test_api_profile_form_runs_in_both_jobs_and_triggers_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_profile_view.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_profile_view \\\n"), 2)

    def test_api_account_controller_runs_in_both_jobs_and_triggers_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_account_controller.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_account_controller \\\n"), 2)

    def test_api_accounts_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_accounts.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_accounts \\\n"), 2)

    def test_api_alert_panel_runs_in_both_jobs_and_triggers_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_alert_views.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_alert_views \\\n"), 2)

    def test_api_alerts_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_alerts.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_alerts \\\n"), 2)

    def test_api_smart_rule_views_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_smart_rule_views.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_smart_rule_views \\\n"), 2)

    def test_api_smart_rule_preparation_runs_in_both_jobs_and_triggers_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        for module in ('test_api_smart_rule_controller', 'test_api_smart_rule_source'):
            self.assertEqual(len(re.findall(
                r'^      - "tests/' + module + r'.py"$', workflow, re.MULTILINE,
            )), 2)
            self.assertEqual(workflow.count('tests.' + module + ' \\\n'), 2)

    def test_api_smart_rules_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_smart_rules.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_smart_rules \\\n"), 2)

    def test_api_automation_history_runs_in_both_jobs_and_triggers_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_automation_history.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_automation_history \\\n"), 2)

    def test_api_automation_views_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_automation_views.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_automation_views \\\n"), 2)

    def test_api_automation_controller_runs_in_both_jobs_and_triggers_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_automation_controller.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_automation_controller \\\n"), 2)

    def test_api_automation_writes_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_automation_writes.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_automation_writes \\\n"), 2)

    def test_api_automation_reads_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_automations.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_automations \\\n"), 2)

    def test_api_control_views_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_control_views.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_control_views \\\n"), 2)

    def test_api_control_controller_runs_in_both_jobs_and_triggers_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_control_controller.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_control_controller \\\n"), 2)

    def test_api_control_runs_in_both_jobs_and_triggers_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_control.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_control \\\n"), 2)

    def test_api_monitoring_views_run_in_both_jobs_and_trigger_ci(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_monitoring_views.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_monitoring_views \\\n"), 2)

    def test_api_history_runs_in_both_ci_jobs_and_triggers_on_test_changes(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_history.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_history \\\n"), 2)

    def test_api_monitoring_source_runs_in_both_ci_jobs_and_triggers_on_test_changes(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_monitoring_source.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_monitoring_source \\\n"), 2)

    def test_api_crop_selection_runs_in_both_ci_jobs_and_triggers_on_test_changes(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_crop_selection.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_crop_selection \\\n"), 2)

    def test_api_monitoring_runs_in_both_ci_jobs_and_triggers_on_test_changes(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_monitoring.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_monitoring \\\n"), 2)

    def test_shared_api_identity_runs_in_both_ci_jobs_and_triggers_on_test_changes(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_identity.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_identity \\\n"), 2)

    def test_api_login_runs_in_both_ci_jobs_and_triggers_on_test_changes(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_login.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_login \\\n"), 2)

    def test_api_catalogs_run_in_both_ci_jobs_and_trigger_on_test_changes(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_api_catalogs.py"$', workflow, re.MULTILINE,
        )), 2)
        self.assertEqual(workflow.count("tests.test_api_catalogs \\\n"), 2)

    def test_timezone_data_is_private_in_both_profiles_not_apt_dependent(self):
        builder = (PACKAGING / "build-deb.sh").read_text(encoding="utf-8")
        self.assertNotIn("python3-tz", builder)
        self.assertIn('"$VENDOR_DIR"', builder)
        launcher = (PACKAGING / "hydrobox-desktop").read_text(encoding="utf-8")
        self.assertIn('PYTHONPATH="$VENDOR_DIR:$APP_DIR', launcher)

    def test_both_ci_runtimes_check_vendor_origin_and_civil_time(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertEqual(workflow.count('pytz.__file__).resolve().is_relative_to'), 2)
        for module in ("tests.test_timezone_data", "tests.test_schedule_calculator"):
            self.assertEqual(workflow.count(module), 2)

    def test_arm64_unit_tests_use_the_same_system_python_as_the_launcher(self):
        workflow = (ROOT / ".github/workflows/linux-package.yml").read_text(encoding="utf-8")
        self.assertIn("/usr/bin/python3 -m unittest -v tests.test_camera_api", workflow)

    def test_both_ci_jobs_retain_sensor_and_history_regression_modules(self):
        workflow = (ROOT / '.github/workflows/linux-package.yml').read_text(encoding='utf-8')
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_actuator_toggle_lifecycle.py"$', workflow, re.MULTILINE,
        )), 2, 'toggle lifecycle trigger must retain the paths-list indentation in push and PR')
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_control_executor.py"$', workflow, re.MULTILINE,
        )), 2, 'control executor trigger must retain paths-list indentation in push and PR')
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_control_bridge.py"$', workflow, re.MULTILINE,
        )), 2, 'control bridge trigger must retain paths-list indentation in push and PR')
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_control_preparation.py"$', workflow, re.MULTILINE,
        )), 2, 'control preparation trigger must retain paths-list indentation in push and PR')
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_control_telemetry_contract.py"$', workflow, re.MULTILINE,
        )), 2, 'telemetry contract trigger must retain paths-list indentation in push and PR')
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_control_telemetry.py"$', workflow, re.MULTILINE,
        )), 2, 'telemetry inbox trigger must retain paths-list indentation in push and PR')
        self.assertEqual(len(re.findall(
            r'^      - "tests/test_control_telemetry_bridge.py"$', workflow, re.MULTILINE,
        )), 2, 'telemetry bridge trigger must retain paths-list indentation in push and PR')
        for module in ('control_controller', 'control_reads', 'application_control', 'application_alerts',
                       'alert_runtime', 'alert_tick_controller', 'alert_review', 'history_graph_cooperative',
                       'history_pdf_job', 'history_pdf_controller', 'application_pdf', 'history_active_retention'):
            self.assertEqual(len(re.findall(
                rf'^      - "tests/test_{module}.py"$', workflow, re.MULTILINE,
            )), 2, f'{module} trigger must retain paths-list indentation in push and PR')
        for job in ('verify-amd64-deb', 'verify-arm64-deb'):
            with self.subTest(job=job):
                body = workflow.split(f'  {job}:', 1)[1].split('\n  verify-', 1)[0]
                joined = re.sub(r'\\\n\s*', ' ', body)
                commands = re.findall(r'(?:/usr/bin/)?python3? -m unittest -v [^\n]+', joined)
                executed = set(re.findall(r'tests\.test_\w+', '\n'.join(commands)))
                for module in ('tests.test_sensor_read_responsiveness',
                               'tests.test_dose_modal_lifecycle',
                               'tests.test_actuator_toggle_lifecycle',
                               'tests.test_control_executor',
                               'tests.test_control_bridge',
                               'tests.test_control_preparation',
                               'tests.test_control_telemetry_contract',
                               'tests.test_control_telemetry',
                               'tests.test_control_telemetry_bridge',
                               'tests.test_control_controller',
                               'tests.test_application_control',
                               'tests.test_application_alerts',
                               'tests.test_alert_review',
                               'tests.test_alert_runtime',
                               'tests.test_alert_tick_controller',
                               'tests.test_control_reads',
                               'tests.test_sensor_info_lifecycle', 'tests.test_operational_status_views',
                               'tests.test_alert_view',
                               'tests.test_history_read_responsiveness', 'tests.test_history_pdf_responsiveness',
                               'tests.test_history_graph_demand', 'tests.test_history_snapshot_volume',
                               'tests.test_history_graph_cooperative',
                               'tests.test_history_pdf_job',
                               'tests.test_history_pdf_controller',
                               'tests.test_application_pdf',
                               'tests.test_history_active_retention',
                               'tests.test_history_pdf_staging', 'tests.test_compact_history_read',
                               'tests.test_history_stream_read', 'tests.test_history_pdf_page_volume',
                               'tests.test_background_retention', 'tests.test_visual_followup',
                               'tests.test_home_view_smoke', 'tests.test_api_home_view', 'tests.test_api_application',
                               'tests.test_local_read_client', 'tests.test_local_read_ui', 'tests.test_local_read_linux',
                               'tests.test_profile_error_boundary',
                               'tests.test_theme_compatibility', 'tests.test_history_pdf_stage_retention',
                               'tests.test_desktop_review_followup',
                               'tests.test_history_pdf_input_stream', 'tests.test_crop_selection_lifecycle',
                               'tests.test_crop_write_responsiveness',
                               'tests.test_user_modal_lifecycle',
                               'tests.test_user_write_responsiveness',
                               'tests.test_user_edit_responsiveness',
                               'tests.test_user_registration_responsiveness',
                               'tests.test_rule_write_responsiveness',
                               'tests.test_rule_creation_responsiveness',
                               'tests.test_smart_rule_creation_responsiveness',
                               'tests.test_smart_rule_edit_responsiveness',
                               'tests.test_automation_edit_responsiveness',
                               'tests.test_rule_toggle_responsiveness',
                               'tests.test_rule_delete_responsiveness',
                               'tests.test_visual_test_isolation'):
                    self.assertIn(module, executed, f'{job} lost {module}')

    def test_launcher_uses_xdg_paths_and_no_manual_venv(self):
        launcher = (PACKAGING / "hydrobox-desktop").read_text(encoding="utf-8")

        self.assertIn("XDG_CONFIG_HOME", launcher)
        self.assertIn("XDG_STATE_HOME", launcher)
        self.assertIn("HYDROBOX_ENV_FILE", launcher)
        self.assertIn("XDG_RUNTIME_DIR", launcher)
        self.assertIn('flock -n "$LOCK_FD"', launcher)
        self.assertIn("exit 2", launcher)
        self.assertIn("exec /usr/bin/python3 main.py", launcher)
        self.assertNotIn(".venv", launcher)

    def test_desktop_entry_targets_installed_launcher_and_icon(self):
        entry = (PACKAGING / "hydrobox-desktop.desktop").read_text(
            encoding="utf-8"
        )

        self.assertIn("Exec=hydrobox-desktop", entry)
        self.assertIn("Icon=hydrobox-desktop", entry)
        self.assertIn("Terminal=false", entry)

    def test_installed_template_contains_placeholders_not_secrets(self):
        template = (PACKAGING / "desktop.env.example").read_text(
            encoding="utf-8"
        )

        self.assertIn("HYDROBOX_MODE=production", template)
        self.assertIn("HYDROBOX_DB_PASSWORD=replace_with_local_password", template)
        self.assertRegex(template, r"(?m)^HYDROBOX_ADMIN_ACCESS_CODE=$")
        self.assertNotRegex(template, re.compile(r"(?i)(token|private_key)=\S+"))

    def test_builder_excludes_local_configuration_and_hardware_components(self):
        builder = (PACKAGING / "build-deb.sh").read_text(encoding="utf-8")

        self.assertNotIn('"$SOURCE_ROOT/.env"', builder)
        self.assertNotIn('"$SOURCE_ROOT/edge"', builder)
        self.assertNotIn('"$SOURCE_ROOT/firmware"', builder)
        self.assertIn("--profile desktop|jetson", builder)
        self.assertIn('"$PROFILE" == "jetson"', builder)
        self.assertIn('ARCH" != "arm64"', builder)
        self.assertIn('HOST_ARCH" != "arm64"', builder)
        self.assertIn('rm -f -- "$APP_DIR/models/hardware_thread.py"', builder)

        requirements = (ROOT / "requirements" / "linux-package.txt").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("pyserial", requirements)

    def test_lifecycle_verifier_covers_install_upgrade_and_remove(self):
        verifier = (PACKAGING / "verify-package-lifecycle.sh").read_text(
            encoding="utf-8"
        )

        self.assertGreaterEqual(verifier.count("dpkg -i"), 2)
        self.assertIn("dpkg --remove hydrobox-desktop", verifier)
        self.assertIn("user-owned-marker", verifier)
        self.assertIn('XDG_CONFIG_HOME="$TEST_CONFIG_HOME"', verifier)
        self.assertIn('XDG_STATE_HOME="$TEST_STATE_HOME"', verifier)
        self.assertIn("-u HYDROBOX_ENV_FILE", verifier)
        self.assertIn("-u HYDROBOX_LOG_DIR", verifier)

    def test_runtime_smoke_requires_live_first_and_rejected_second_instance(self):
        verifier = (PACKAGING / "verify-runtime-smoke.sh").read_text(
            encoding="utf-8"
        )

        self.assertIn('kill -0 "$APP_PID"', verifier)
        self.assertIn('SECOND_STATUS" -ne 2', verifier)
        self.assertIn("timeout --signal=KILL 30s", verifier)
        self.assertIn(
            "HydroBox Desktop ya está ejecutándose para este usuario.",
            verifier,
        )
        self.assertIn(
            'logs=$TEST_HOME/.local/state/hydrobox/logs',
            verifier,
        )
        self.assertIn(
            'test -d "$TEST_HOME/.local/state/hydrobox/logs"',
            verifier,
        )
        self.assertNotIn(
            'test -s "$TEST_HOME/.local/state/hydrobox/logs/hydrobox-desktop.log"',
            verifier,
        )
        self.assertNotIn(
            'test -f "$TEST_HOME/.local/state/hydrobox/logs/hydrobox-desktop.log"',
            verifier,
        )
        self.assertIn("QT_QPA_PLATFORM=offscreen", verifier)

    def test_runtime_dependencies_include_early_launcher_lock_tool(self):
        builder = (PACKAGING / "build-deb.sh").read_text(encoding="utf-8")

        self.assertGreaterEqual(builder.count("util-linux"), 2)
        self.assertIn("libglib2.0-0", builder)
        self.assertIn("libfontconfig1", builder)
        self.assertIn("libfreetype6", builder)


if __name__ == "__main__":
    unittest.main()
