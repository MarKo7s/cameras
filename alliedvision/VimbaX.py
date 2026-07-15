import numpy as np
from vmbpy import VmbSystem, VmbCameraError, Camera, Stream, Frame, PixelFormat, FrameStatus
from threading import Lock
from time import perf_counter_ns

from utilities.logger_helper import CameraLogger

SUPPORTED_PIXEL_FORMATS = {PixelFormat.Mono8 : {'dtype': np.uint8, 'bits': 8, 'conversion': False},
                            PixelFormat.Mono10 : {'dtype': np.uint16, 'bits': 10, 'conversion': False},
                            PixelFormat.Mono10p : {'dtype': np.uint16, 'bits': 10, 'conversion': True},
                            PixelFormat.Mono12 : {'dtype': np.uint16, 'bits': 12, 'conversion': False},
                            PixelFormat.Mono12p : {'dtype': np.uint16, 'bits': 12, 'conversion': True}
                            }

def get_pixel_format_info(pixel_format: PixelFormat) -> dict:
    """Get the information about the pixel format"""
    if pixel_format in SUPPORTED_PIXEL_FORMATS:
        return SUPPORTED_PIXEL_FORMATS[pixel_format]
    else:
        raise ValueError(f"Unsupported pixel format: {pixel_format}") from None

class VimbaXCamera:
    def __init__(self, vmb_cam):
        self._cam = vmb_cam
        self._cam.__enter__()

        self.id = self._cam.get_id()
        self.name = self._cam.get_name()
        self.serial = self._cam.get_serial()
        self.device_name = self._cam.DeviceFamilyName.get()
        self._lock = Lock()
        self._log = CameraLogger.get(self.id, self.name, self.serial, self.device_name, level = 'INFO')

        #times
        self._eTime_on_frame_callback = 0
        self._eTime_grab_tail = 0

    def _on_frame_callback(self, cam: Camera, stream: Stream, frame: Frame):
        t0 = perf_counter_ns()
        try:
            if frame.get_status() == FrameStatus.Complete:
                img = frame.as_numpy_ndarray()[...,0]
                frame_timestamp = frame.get_timestamp()
                frame_id = frame.get_id() 

                self._ring_buffer[self._next_frame_pointer] = img # Add frame to the circualr buffer
                self._ring_frame_id[self._next_frame_pointer] = frame_id

                with self._lock:
                    self._current_frame_pointer = self._next_frame_pointer

                self._next_frame_pointer = (self._next_frame_pointer + 1) % self._ring_buffer_size #Increase one and wrap around

                self._buffer_frame_counter += 1
                self._camera_frame_counter  = frame_id + 1 # there is an offset between frames and camera frame counter

                self._fps = 1/ ((frame_timestamp - self._frameTimeStamp) * 1e-9) if self._frameTimeStamp is not None else 0
                self._frameTimeStamp = frame_timestamp
                missing_frame = self._camera_frame_counter - self._buffer_frame_counter

                if missing_frame > 0:
                    self._total_lost_frames += missing_frame #accumulate

                    log_message = f"missing {missing_frame} frame(s); buffer_counter={self._buffer_frame_counter} camera_counter={self._camera_frame_counter} buffer_ptr={self._current_frame_pointer} next_ptr={self._next_frame_pointer} total_lost={self._total_lost_frames}"
                    self._log.warning(log_message)

                    self._buffer_frame_counter = self._camera_frame_counter #reset


        #make sure to return the frame to the camera even if an error occurs
        finally:
            cam.queue_frame(frame) #return
            self._eTime_on_frame_callback = perf_counter_ns() - t0

    def get_tail(self, n: int = 1):
        """Get the last n frames from the buffer"""
        t0 = perf_counter_ns()
        #return if user wants 0
        if n <= 0:
            return None

        #limit max number of frames to grab to buffer size - 1 (so there is  a free spot for the next frame)
        _max_frames_to_grab = self._ring_buffer_size - 1
        n = n if n <= _max_frames_to_grab else _max_frames_to_grab #if asking more frame than avaliable max aut to buffer size

        #return the last n frames at the back of the buffer is enought
        with self._lock:
            tail_size = self._current_frame_pointer + 1 
            
        #b_id = self._ring_frame_id[tail_size] #return the id of the last newest frame
        if n <= tail_size:
            b = self._ring_buffer[tail_size - n : tail_size].copy() #back frames +1 because the next frame is not yet in the buffer
            b_counter = self._ring_frame_id[tail_size - n : tail_size].copy() #return the id of the last newest frame
            self._eTime_grab_tail = perf_counter_ns() - t0
            return b, b_counter
        # if not, grab the remaining frames from the front of the buffer
        else:
            front_size = n - tail_size #remaining frames to grab
            a = self._ring_buffer[-front_size:] #front frames
            b = self._ring_buffer[0:tail_size] # Get all the tail
            c = np.concatenate((a, b))

            a_counter = self._ring_frame_id[-front_size:] #return the id of the last newest frame
            b_counter = self._ring_frame_id[0:tail_size] #return the id of the last newest frame
            c_counter = np.concatenate((a_counter, b_counter))

            self._eTime_grab_tail = perf_counter_ns() - t0
            return c, c_counter #contatenate from old to new (This creates a copy of the data)


    
    def _prepare_buffer(self, buffer_size: int = 100):

        self._h = self._cam.Height.get()
        self._w = self._cam.Width.get()
        self._pixel_format = self._cam.get_pixel_format()
        self._pixel_format_info = get_pixel_format_info(self._pixel_format)
        self._bits_per_pixel = self._pixel_format_info['bits']
        self._frame_dtype = self._pixel_format_info['dtype']

        if self._pixel_format_info['conversion']:
            raise ValueError("Frame needs conversion and it is not supported yet")

        self._ring_buffer = np.zeros((buffer_size, self._h, self._w), dtype=self._frame_dtype)
        self._ring_frame_id = np.zeros(buffer_size, dtype=np.int64)
        self._ring_buffer_size = buffer_size
        self._buffer_frame_counter = 0
        self._current_frame_pointer = 0
        self._next_frame_pointer = 0
        self._fps = 0
        self._total_lost_frames = 0
        self._camera_frame_counter = 0
        self._frameTimeStamp = None



    def start_streaming(self, buffer_count: int = 10, camera_buffer_count: int = 10):
        if self.isStreaming():
            print("Camera is already streaming")
            return
        log_message = f"Starting streaming with buffer_count={buffer_count} and camera_buffer_count={camera_buffer_count}"
        self._log.info(log_message)

        self._prepare_buffer(buffer_size=buffer_count)
        self._cam.start_streaming(handler = self._on_frame_callback, buffer_count = camera_buffer_count)

    def stop_streaming(self):
        log_message = f"Stopping streaming"
        self._log.info(log_message)
        self._cam.stop_streaming()

    def isStreaming(self):
        return self._cam.is_streaming()

    def __repr__(self) -> str:
        return f"VimbaXCamera(id={self.id!r}, name={self.name!r}, serial={self.serial!r}, device_name={self.device_name!r})"

    def destroy(self):
        if self.isStreaming():
            self.stop_streaming()

        if getattr(self._cam, "_context_entered", False):

            self._cam.__exit__(None, None, None)

    def __exit__(self, exc_type, exc_value, traceback):
        self.destroy()

class VimbaXInterface:
    def __init__(self, camera_id: str | int | list[str | int] | None = None):
        self.camera_id = camera_id
        self.vmb = self.__init_VmbpySDK()

        self._cameras_found = []
        self.discover_cameras()

        self.cameras_connected = []

        if camera_id is not None:
            #connect to all the cameras in the list
            ids = camera_id if isinstance(camera_id, list) else [camera_id]

            for cid in ids:
                self.connect_to_camera(cid)
        


    def __init_VmbpySDK(self):
        vmb = VmbSystem.get_instance()  # inferred as VmbSystem.__Impl
        vmb.__enter__()
        return vmb

    def discover_cameras(self):
        self._cameras_found = self.vmb.get_all_cameras()
        for idx, cam in enumerate(self._cameras_found):

            print(f"Camera {idx}:")
            print("--------------------------------")
            print(" id     :", cam.get_id())
            print(" name   :", cam.get_name())      # e.g. 'Allied Vision Alvium 1800 U-500m'
            print(" model  :", cam.get_model())     # e.g. 'Alvium 1800 U-500m'
            print(" serial :", cam.get_serial())
            print(" interface :", cam.get_interface_id())   # e.g. 'VimbaUSBInterface_0x0'
            print(" interface type :", cam.get_interface().get_type())  # TransportLayerType.U3V
            print(" transport layer :", cam.get_transport_layer().get_name())
            print(" transport layer type:", cam.get_transport_layer().get_type())
            print("--------------------------------")

    def connect_to_camera(self, camera_id: str | int): 
        
        """Connect to the camera by id or index and add it to the list
        """
 
        if isinstance(camera_id, str):
            try:
                camera = self.vmb.get_camera_by_id(camera_id)
            except VmbCameraError as e:
                raise VmbCameraError(f"Failed to get camera by id: {camera_id}") from e

        elif isinstance(camera_id, int):
            try:
                camera = self._cameras_found[camera_id]
            except IndexError as e:
                raise IndexError(f"Camera index out of range: {camera_id} - {len(self._cameras_found)}") from e

        else:
            raise TypeError(f"Invalid camera id: {camera_id}")

        #if we got the camera, check that is not open already:
        if getattr(camera, "_context_entered", False):
            print(f"Camera {camera.get_id()} was already opened")
            return None

        else:
            wrapper_cam = VimbaXCamera(camera)
            self.cameras_connected.append(wrapper_cam)
            print(f"Camera {wrapper_cam} opened")

            return wrapper_cam

    
    def remove_camera(self, camera_idx: int):
        """ Destroy camera and remove it from the list"""
        if camera_idx < 0 or camera_idx >= len(self.cameras_connected):
            print(f"No camera at index {camera_idx}")
            return

        cam = self.cameras_connected.pop(camera_idx)
        cam.destroy()


    def destroyInterface(self):
        """Destroy the VimbaX interface and all cameras"""

        #Close all cameras first
        for cam in self.cameras_connected:
            cam.destroy()
        self.cameras_connected = []

        self.vmb.__exit__(None, None, None)
        print('VimbaX interface closed')

    def __exit__(self, exc_type, exc_value, traceback):
        self.destroyInterface()





