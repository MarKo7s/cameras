from vmbpy import VmbSystem, VmbCameraError, Camera, Stream, Frame, FrameStatus
from threading import Lock, Event
from time import perf_counter_ns

from ..utilities.buffers import RingBuffer
from ..utilities.logger_helper import CameraLogger

from .utilities.pixelTypes import get_pixel_format_info
from .CameraControl import Exposure, ROI, Trigger

class VimbaXCamera:
    def __init__(self, vmb_cam, ring_buffer_size: int = 100, camera_buffer_size: int = 10):
        self._cam = vmb_cam

        if not self._camera_connected():
            self._cam.__enter__()

        self.id = self._cam.get_id()
        self.name = self._cam.get_name()
        self.serial = self._cam.get_serial()
        self.device_name = self._cam.DeviceFamilyName.get()
        self._lock = Lock() #Lock for the ring buffer
        self._log = CameraLogger.get(self.id, self.name, self.serial, self.device_name, level = 'INFO')
        
        #! camera control featureS:
        self.exposure = Exposure(self._cam)
        self.roi = ROI(self._cam)
        self.trigger = Trigger(self._cam)
        
        #! camera auxiliary attrbutes:
        #times
        self._eTime_on_frame_callback = 0
        self._eTime_grab_tail = 0
        #Used to calculate the FPS
        self._fps = 0
        self._frameTimeStamp = None

        #! Buffer dimensions:
        self._ring_buffer_size = ring_buffer_size
        self._camera_buffer_size = camera_buffer_size

        self._batch_event = Event()
        self._batch_count = 0
        self._batch_size = None
        self._batch_timeout = 5
        
    #! Frame grabing related methofs:

    def _on_frame_callback(self, cam: Camera, stream: Stream, frame: Frame):
        t0 = perf_counter_ns()
        try:
            if frame.get_status() == FrameStatus.Complete:

                if self._pixel_format_conversion:
                    img = frame.convert_pixel_format(self._pixel_format_conversion).as_numpy_ndarray()[..., 0]
                else:
                    img = frame.as_numpy_ndarray()[..., 0]

                frame_timestamp = frame.get_timestamp() #This could return None
                frame_timestamp = frame_timestamp if frame_timestamp is not None else 0
                frame_id = frame.get_id()

                # Push frame into the ring buffer (pointers / counters live on RingBuffer)
                missing_frame = self._buffer.push(img, frame_id)
                #! This event is used for other thread to wait if need it as a new frame is ready.
                #! For instance if we do software trigger, one by one and we want to wait for the frame to be ready before processing it.
                #! If it up to the user to clear the event.
                self.trigger._wait_for_new_frame.set() #Signal that a new frame is ready

                #! This allow to get a blocking grabtail, which only return when the batch is complete.
                #! SetBatch is resposible to set the batch size and the event to wait for.
                if self._batch_size is not None:
                    self._batch_count += 1
                    if self._batch_count >= self._batch_size:
                        self._batch_event.set()
                        self._batch_size = None #reset to None to stop

                # FPS stays on the camera 
                self._fps = 1/ ((frame_timestamp - self._frameTimeStamp) * 1e-9) if self._frameTimeStamp is not None else 0
                self._frameTimeStamp = frame_timestamp

                if missing_frame > 0:
                    b = self._buffer
                    log_message = f"missing {missing_frame} frame(s); buffer_counter={b._buffer_frame_counter} camera_counter={b._camera_frame_counter} buffer_ptr={b._current_frame_pointer} next_ptr={b._next_frame_pointer} total_lost={b._total_lost_frames}"
                    self._log.warning(log_message)


        #make sure to return the frame to the camera even if an error occurs
        finally:
            cam.queue_frame(frame) #return
            self._eTime_on_frame_callback = perf_counter_ns() - t0

    
    def set_batch(self, batch_size: int, timeout: float | None = None):
        """Set the batch size for the grabtail. This makes grab tail blocking.
         Used when when want N number of new frames to be stored in the buffer"""
        if batch_size < 1:
            print("Batch size must be greater than 1")
            return
        self._batch_event.clear() #arm event
        self._batch_size = batch_size
        self._batch_count = 0
        self._batch_timeout = self._batch_timeout if timeout is None else timeout

    def update_set_batch(self, batch_size: int):
        """ Update batchsize at runtime. Example of used is when external triggering is used.
        And number of frames could vary from one trigger to another."""
        if batch_size < 1:
            print("Batch size must be greater than 1")
            return
        self._batch_size = batch_size
        #if the batchcount if greater than the batchsize, return inmediently grabtail
        if self._batch_count >= self._batch_size:
            self._batch_event.set()
            self._batch_size = None
            self._batch_count = 0

    def get_tail(self, n: int = 1, wait_for_batch: bool = True):
        """Get the last n frames from the buffer.

        When a batch is armed via ``set_batch``, callers that need those N new
        frames keep ``wait_for_batch=True`` (default) and block until the batch
        completes or times out. Live preview should pass ``wait_for_batch=False``
        so it peeks the ring without waiting on or disarming the batch event.
        """
        if self._batch_size is not None and wait_for_batch:
            ok = self._batch_event.wait(timeout = self._batch_timeout)
            self._batch_event.clear() #rearm regardles tiem timeout
            if not ok:
                self._batch_size = None  # disarm so later get_tail isn't stuck armed
                self._batch_count = 0
                return None

        t0 = perf_counter_ns()
        result = self._buffer.get_tail(n)
        self._eTime_grab_tail = perf_counter_ns() - t0
        return result

    def _reset_fps(self):
        self._fps = 0
        self._frameTimeStamp = None

    def _prepare_buffer(self, buffer_size: int = 100):
        """Read camera geometry / pixel format and create the RingBuffer."""
        self._h = self._cam.Height.get()
        self._w = self._cam.Width.get()
        self._pixel_format = self._cam.get_pixel_format()
        self._pixel_format_info = get_pixel_format_info(self._pixel_format)
        self._bits_per_pixel = self._pixel_format_info['bits'] #Will use to ajust dynamic range of the frame
        self._frame_dtype = self._pixel_format_info['dtype'] #Will use to store the frame in the buffer
        self._pixel_format_conversion = self._pixel_format_info['conversion'] #Will use to convert the frame to the desired pixel format
                
        # Create (or replace) the ring buffer; pass camera lock for thread-safe get_tail
        self._buffer = RingBuffer(
            buffer_size=buffer_size,
            height=self._h,
            width=self._w,
            dtype=self._frame_dtype,
            lock=self._lock,
        )


    #! Start and stop streaming:
    def start_streaming(self, buffer_count: int | None = None, camera_buffer_count: int | None = None):
        """Start streaming from the camera
        Args:
            buffer_count: Number of frames to store in the ring buffer
            camera_buffer_count: Number of frames to store in the camera buffer
        """

        buffer_count = buffer_count if buffer_count is not None else self._ring_buffer_size #use the default size if not provided
        camera_buffer_count = camera_buffer_count if camera_buffer_count is not None else self._camera_buffer_size #use the default size if not provided

        if buffer_count <= 0 or camera_buffer_count <= 0:
            raise ValueError("Buffer and camera buffer count must be greater than 0")
        
        if self.isStreaming():
            print("Camera is already streaming")
            return
        log_message = f"Starting streaming with buffer_count={buffer_count} and camera_buffer_count={camera_buffer_count}"
        self._log.info(log_message)

        self._prepare_buffer(buffer_size=buffer_count)
        self._reset_fps()
        self._cam.start_streaming(handler = self._on_frame_callback, buffer_count = camera_buffer_count)

    def setRingBufferSize(self, size: int):
        """Set the size of the circular buffer in RAM

        Args:
            size (int): New size of the ring buffer
        """
        if size < 1:
            raise ValueError("Ring buffer size must be greater than 0")

        self._ring_buffer_size = size
        print(f"Ring buffer size set to {size} - It will take effect on the next start_streaming. Stop and start the streaming again to apply the new size.")
    
    def setCameraBufferSize(self, size: int):
        """Set the size of the camera buffer at hte level of the camera (internal buffer)

        Args:
            size (int): New size of the camera buffer
        """
        if size < 1:
            raise ValueError("Camera buffer size must be greater than 0")
        self._camera_buffer_size = size

        print(f"Camera buffer size set to {size} - It will take effect on the next start_streaming. Stop and start the streaming again to apply the new size.")

    def stop_streaming(self):
        log_message = f"Stopping streaming"
        self._log.info(log_message)
        self._cam.stop_streaming()

    def isStreaming(self):
        return self._cam.is_streaming()

    #! Camera functionalities:





    #! Destroy the camera

    def _camera_connected(self):
        return getattr(self._cam, "_context_entered", False)

    def destroy(self):
        if self.isStreaming():
            self.stop_streaming()

        if self._camera_connected():
            self._cam.__exit__(None, None, None)


    def __repr__(self) -> str:
        return f"VimbaXCamera(id={self.id!r}, name={self.name!r}, serial={self.serial!r}, device_name={self.device_name!r})"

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





