# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import xbmc
import xbmcgui
from contextlib import suppress
from jurialmunkey.ftools import cached_property


class SettingControls:
    """Kodi numbers the controls it creates in a settings dialog upwards from -180.
    They are only reachable through the window, as info labels and conditions cannot hold negative control ids."""

    control_ids = range(-180, -140)

    def __init__(self, window):
        self.window = window

    def get_label(self, control_id):
        # Settings with a slider are buttons. Kodi raises for unused ids and for types without a Python control.
        with suppress(RuntimeError, AttributeError):
            return self.window.getControl(control_id).getLabel()

    def get_control_id(self, label):
        return next((control_id for control_id in self.control_ids if self.get_label(control_id) == label), None)


class SettingSlider:
    """
    Opens the slider for one setting of a Kodi settings dialog, such as brightness in osdvideosettings.
    Kodi only offers some sliders from their settings dialog, so this opens the dialog, selects the setting with
    the given label, and closes the dialog again after the slider.
    SkinVariables.SettingSlider is set on the home window meanwhile so that the skin can hide the settings dialog.
    The settings dialog stays open for the user if it does not have the setting or the slider does not open.
    """

    property_name = 'SkinVariables.SettingSlider'
    slider = 'sliderdialog'
    polling = 0.05
    timeout = 2
    lookup_timeout = 0.5

    def __init__(self, window, label):
        self.window = window
        self.label = label

    @cached_property
    def home(self):
        return xbmcgui.Window(10000)

    @cached_property
    def dialog(self):
        """The settings dialog, once it is open"""
        return xbmcgui.Window(xbmcgui.getCurrentWindowDialogId())

    @cached_property
    def monitor(self):
        return xbmc.Monitor()

    @cached_property
    def control_id(self):
        return self.get_control_id()

    def get_control_id(self):
        # The dialog counts as active slightly before Kodi has created its controls, so look more than once.
        controls = SettingControls(self.dialog)
        return self.poll(lambda: controls.get_control_id(self.label), self.lookup_timeout)

    def poll(self, function, timeout=None):
        """The first true result of the function, or None after the timeout or when Kodi exits"""
        waited = 0
        while not (result := function()):
            if timeout and waited >= timeout:
                return
            if self.monitor.waitForAbort(self.polling):
                return
            waited += self.polling
        return result

    def wait_until(self, condition, timeout=None):
        return self.poll(lambda: xbmc.getCondVisibility(condition), timeout)

    def open_window(self):
        xbmc.executebuiltin(f'ActivateWindow({self.window})')
        return self.wait_until(f'Window.IsActive({self.window})', self.timeout)

    def focus_setting(self):
        if not self.control_id:
            return
        self.dialog.setFocusId(self.control_id)
        return self.poll(lambda: self.dialog.getFocusId() == self.control_id, self.timeout)

    def open_slider(self):
        xbmc.executebuiltin('Action(Select)')
        return self.wait_until(f'Window.IsVisible({self.slider})', self.timeout)

    def close_window(self):
        self.wait_until(f'!Window.IsVisible({self.slider})')
        xbmc.executebuiltin(f'Dialog.Close({self.window},true)')
        self.wait_until(f'!Window.IsVisible({self.window})', self.timeout)

    def run(self):
        # Set directly rather than through a builtin so that it is set before the settings dialog opens.
        self.home.setProperty(self.property_name, 'true')
        try:
            if self.open_window() and self.focus_setting() and self.open_slider():
                self.close_window()
        finally:
            self.home.clearProperty(self.property_name)


def run_settingslider(run_settingslider, label='', **kwargs):
    SettingSlider(run_settingslider, label).run()
