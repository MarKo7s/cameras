from __future__ import annotations

from typing import TYPE_CHECKING, List

from threading import Event

if TYPE_CHECKING:
    from .vimba import VimbaCamera


class Trigger:
    def __init__(self, cam: VimbaCamera):
        self._cam = cam

        self._trigger_config = {
            'selector': self.set_selector,
            'source': self.set_source,
            'mode': self.set_mode,
            'activation': self.set_activation,
            'acquisition_mode': self.set_acquisition_mode,
            'GPIO_line': self.set_GPIO_line
        }

        self._GPIO_mode_entries = ['Input', 'Output']

        self._selector_entries = self._discover_available_entries(self._cam.TriggerSelector.get_available_entries())
        self.selector = self.get_selector()

        self._source_entries = self._discover_available_entries(self._cam.TriggerSource.get_available_entries())
        self.source = self.get_source()

        self._mode_entries = self._discover_available_entries(self._cam.TriggerMode.get_available_entries())
        self.mode = self.get_mode()

        self._activation_entries = self._discover_available_entries(self._cam.TriggerActivation.get_available_entries())
        self.activation = self.get_activation()

        self._acquisition_mode_entries = self._discover_available_entries(self._cam.AcquisitionMode.get_available_entries())
        self.acquisition_mode = self.get_acquisition_mode()

        self._GPIO_lines = self._discover_available_entries(self._cam.LineSelector.get_all_entries())
        self.GPIO_line = self.get_GPIO_line()
        self.GPIO_mode = self.get_GPIO_mode()

        self._simplified_trigger_modes = ['freeRun', 'software', 'external']

        self._wait_for_new_frame = Event() #Event to signal that a triggered frame is ready

    #! Simple trigger modes to run:

    #############################Free Run#################################################################
    def freeRun(self):
        """Set Camera to run in free run mode"""
        if self._cam.is_streaming():
            print('Camera is running. Please stop it first')
            return
        self._trigger_off()
    #########################External Trigger##############################################################
    def externalTrigger(self):
        """ Set Camera to run in external trigger mode. It will use the GPIO line specified in the camera configuration
        If you need to change GPIO line, use the set_external_trigger_on_GPIO method"""
        if self._cam.is_streaming():
            print('Camera is running. Please stop it first')
            return

        self.set_source(self.GPIO_line) 
        self._trigger_on()

    def set_external_trigger_on_GPIO(self, GPIO_line: str):
        self.set_GPIO_line(GPIO_line)
        self.set_GPIO_mode('Input')
        self.set_source(GPIO_line)

    #########################Software Trigger###########################################################
    def softwareTrigger(self):
        """ Set Camera to run in software trigger mode. It will use the GPIO line specified in the camera configuration"""
        self.set_source('Software')
        self._trigger_on()

    def trigger_frame(self, wait_for_frame: bool = False, timeout: float = 1.0):
        """ This trigger a new frame manually if the camera is in software trigger mode.
        If wait_for_frame is True, the method will wait for the frame to be ready before returning.
        If timeout is provided, the method will wait for the frame to be ready for the given timeout.
        If timeout is not provided, the method will wait forever.
        """
        self._wait_for_new_frame.clear() #clear the event, trigger the frame via software trigger and wait until frame is in the buffer
        self._cam.TriggerSoftware.run()
        if wait_for_frame:
            _frame_arrived = self._wait_for_new_frame.wait(timeout)
            if not _frame_arrived:
                print(f'Timeout waiting for frame to be ready. Frame not arrived after {timeout} seconds')
                return False
            return _frame_arrived

    #########################Software Trigger###########################################################

    #! Advanced configuration methods ####################################################################
    def set_advance_configuration(self, **config):
        """Allows to configure any parameter of the trigger at once
        """

        for key, value in config.items():

            if key not in self._trigger_config:
                print(f'Attempted to set {key} to {value} but it is not a valid configuration key ({self._trigger_config.keys()})')
            else:
                self._trigger_config[key](value)

    def get_all_configuration_settings(self) -> dict:
        return {
            'selector': self.get_selector(),
            'source': self.get_source(),
            'mode': self.get_mode(),
            'activation': self.get_activation(),
            'acquisition_mode': self.get_acquisition_mode(),
            'GPIO_line': self.get_GPIO_line(),
            'GPIO_mode': self.get_GPIO_mode()
        }
    #! Private methods ##################################################################################
    def _trigger_on(self):
        if self.mode != 'On':
            self._cam.TriggerMode.set('On')
            self.mode = 'On'

    def _trigger_off(self):
        if self.mode != 'Off':
            self._cam.TriggerMode.set('Off')
            self.mode = 'Off'

    def _discover_available_entries(self, features) -> List[str]:
        return [entry.as_tuple()[0] for entry in features]

    #! Individual getters and setters ####################################################################
    def get_selector(self) -> str:
        return self._cam.TriggerSelector.get().as_tuple()[0]

    def get_source(self) -> str:
        return self._cam.TriggerSource.get().as_tuple()[0]

    def get_mode(self) -> str:
        return self._cam.TriggerMode.get().as_tuple()[0]

    def get_activation(self) -> str:
        return self._cam.TriggerActivation.get().as_tuple()[0]

    def get_acquisition_mode(self) -> str:
        return self._cam.AcquisitionMode.get().as_tuple()[0]

    def get_GPIO_line(self) -> str:
        return self._cam.LineSelector.get().as_tuple()[0]

    def get_GPIO_mode(self) -> str:
        return self._cam.LineMode.get().as_tuple()[0]

    def get_GPIO_status(self) -> List[bool]:
        """Get the status of the selected GPIO as [Line0, Line1, Line2, Line3] """

        mask_bin = self._cam.LineStatusAll.get()
        _msk = [1, 2, 4, 8]
        line_status = []
        for m in _msk:
            line_status.append(bool(mask_bin & m))

        return line_status

    def set_selector(self, selector: str):
        if selector not in self._selector_entries:
            print(f'Attempted to set selector to {selector} but it is not in the available entries ({self._selector_entries})')
            return
        self._cam.TriggerSelector.set(selector)
        self.selector = self.get_selector()

    def set_source(self, source: str):
        if source not in self._source_entries:
            print(f'Attempted to set source to {source} but it is not in the available entries ({self._source_entries})')
            return
        self._cam.TriggerSource.set(source)
        self.source = self.get_source()

    def set_mode(self, mode: str):
        if mode not in self._mode_entries:
            print(f'Attempted to set mode to {mode} but it is not in the available entries ({self._mode_entries})')
            return
        self._cam.TriggerMode.set(mode)
        self.mode = self.get_mode()

    def set_activation(self, activation: str):
        if activation not in self._activation_entries:
            print(f'Attempted to set activation to {activation} but it is not in the available entries ({self._activation_entries})')
            return
        self._cam.TriggerActivation.set(activation)
        self.activation = self.get_activation()

    def set_acquisition_mode(self, acquisition_mode: str):
        if acquisition_mode not in self._acquisition_mode_entries:
            print(f'Attempted to set acquisition mode to {acquisition_mode} but it is not in the available entries ({self._acquisition_mode_entries})')
            return
        self._cam.AcquisitionMode.set(acquisition_mode)
        self.acquisition_mode = self.get_acquisition_mode()

    def set_GPIO_line(self, GPIO_line: str):
        if GPIO_line not in self._GPIO_lines:
            print(f'Attempted to set GPIO line to {GPIO_line} but it is not in the available entries ({self._GPIO_lines})')
            return
        self._cam.LineSelector.set(GPIO_line)
        self.GPIO_line = self.get_GPIO_line() #store so it is easy to switch between modes

    def set_GPIO_mode(self, GPIO_mode: str):
        if GPIO_mode not in self._GPIO_mode_entries:
            print(f'Attempted to set GPIO mode to {GPIO_mode} but it is not in the available entries ({self._GPIO_mode_entries})')
            return

        self._cam.LineMode.set(GPIO_mode)
        self.GPIO_mode = self.get_GPIO_mode()

