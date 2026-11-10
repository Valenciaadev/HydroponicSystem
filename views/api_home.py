"""Explicit Home composition from existing API ports, not another runtime.

The application root retains these application-owned controllers until their
work finishes. Construction is inert: no login, TLS loading, SQL or HTTP.
"""
from dataclasses import dataclass

from controllers.api_account_controller import APIAccountController
from controllers.api_alert_controller import APIAlertController
from controllers.api_automation_controller import APIAutomationController
from controllers.api_control_controller import APIControlController
from controllers.api_crop_selection_controller import APICropSelectionController
from controllers.api_smart_rule_controller import APISmartRuleController
from services.api_alerts import APIAlerts
from services.api_automation_source import APIAutomationSource
from services.api_camera_playback import APICameraPlayback
from services.api_local_camera import APILocalCameraPlayback
from services.api_client import APIPrincipal
from services.api_monitoring_source import APIMonitoringSource
from services.api_smart_rule_source import APISmartRuleSource


@dataclass(frozen=True, repr=False)
class HomeAPIPorts:
    monitoring: APIMonitoringSource
    control: APIControlController
    accounts: APIAccountController
    crop_selection: APICropSelectionController
    automations: APIAutomationSource
    automation_writer: APIAutomationController
    smart_rules: APISmartRuleSource
    smart_rule_writer: APISmartRuleController
    alerts: APIAlerts
    alert_writer: APIAlertController
    camera: APICameraPlayback | APILocalCameraPlayback | None = None

    @classmethod
    def create(cls, session, *, camera=None):
        # Every QObject below already belongs to QApplication, not a page.
        # The root must reuse this one composition for both roles and keep it
        # alive through logout/exit; never create another session here.
        return cls(APIMonitoringSource(session), APIControlController(session),
                   APIAccountController(session), APICropSelectionController(session),
                   APIAutomationSource(session), APIAutomationController(session),
                   APISmartRuleSource(session), APISmartRuleController(session),
                   APIAlerts(session), APIAlertController(session), camera)

    @property
    def session(self):
        return self.monitoring.session

    @property
    def controllers(self):
        return (self.control, self.accounts, self.crop_selection,
                self.automation_writer, self.smart_rule_writer, self.alert_writer)

    def validate(self):
        # Reject mixed compositions before Home allocates any QWidget. Domain
        # ports still revalidate authority at dispatch; this is not authorization.
        expected = (
            ('monitoring', APIMonitoringSource), ('control', APIControlController),
            ('accounts', APIAccountController), ('crop_selection', APICropSelectionController),
            ('automations', APIAutomationSource), ('automation_writer', APIAutomationController),
            ('smart_rules', APISmartRuleSource), ('smart_rule_writer', APISmartRuleController),
            ('alerts', APIAlerts), ('alert_writer', APIAlertController),
        )
        if not isinstance(self.monitoring, APIMonitoringSource):
            raise ValueError('Home requires the existing API monitoring source.')
        session = self.session
        for name, kind in expected:
            port = getattr(self, name)
            # SmartRuleController derives from AutomationController but does
            # not implement the same create signature/domain. Reject swaps.
            if type(port) is not kind or port.session is not session:
                raise ValueError('All Home API ports must share one human session.')
        if self.camera is not None and (not isinstance(self.camera, (APICameraPlayback, APILocalCameraPlayback))
                                        or self.camera.session is not session):
            raise ValueError('Home camera must share the human API session.')
        principal = session.principal
        if (not isinstance(principal, APIPrincipal)
                or principal.role_key not in ('administrator', 'operator')
                or session.api.config.site_key not in principal.site_keys):
            raise ValueError('An authenticated API account and site are required.')
        self.monitoring.context()  # Pure generation/client/config check, no HTTP.
        return principal
