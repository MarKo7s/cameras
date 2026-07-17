"""Circular frame ring buffer shared by camera backends."""

from __future__ import annotations

from contextlib import nullcontext
from threading import Lock

import numpy as np


class RingBuffer:
    """Circular (ring) buffer for mono frames and their camera frame ids.

    Owns the storage arrays, pointers and counters previously prepared in
    VimbaXCamera._prepare_buffer. Cameras create a RingBuffer and call push /
    get_tail; an optional lock protects the published current pointer.
    """

    def __init__(
        self,
        buffer_size: int,
        height: int,
        width: int,
        dtype,
        lock: Lock | None = None,
    ):
        """Allocate ring arrays and zero pointers / counters.

        Parameters
        ----------
        buffer_size : int
            Number of slots in the ring.
        height, width : int
            Frame height and width in pixels.
        dtype :
            NumPy dtype for stored frames (e.g. np.uint8, np.uint16).
        lock : Lock | None
            Optional lock. If None, pointer publish/read is unlocked.
        """
        # Ring storage (same layout as former _prepare_buffer)
        self._ring_buffer = np.zeros((buffer_size, height, width), dtype=dtype)
        self._ring_frame_id = np.zeros(buffer_size, dtype=np.int64)
        self._ring_buffer_size = buffer_size
        self._buffer_frame_counter = 0
        self._current_frame_pointer = 0
        self._next_frame_pointer = 0
        self._total_lost_frames = 0
        self._camera_frame_counter = 0
        # Optional lock for publishing / reading _current_frame_pointer
        self._lock = lock

    def _lock_ctx(self):
        """Return the lock context, or a no-op if no lock was provided."""
        return self._lock if self._lock is not None else nullcontext()

    def push(self, img, frame_id) -> int:
        """Write one frame into the ring and advance pointers / counters.

        Parameters
        ----------
        img : ndarray
            HxW frame to store at the next slot.
        frame_id :
            Camera-side frame id for this frame.

        Returns
        -------
        int
            Number of missing frames detected (0 if none). Caller may log.
        """
        self._ring_buffer[self._next_frame_pointer] = img  # Add frame to the circualr buffer
        self._ring_frame_id[self._next_frame_pointer] = frame_id

        with self._lock_ctx():
            self._current_frame_pointer = self._next_frame_pointer

        self._next_frame_pointer = (self._next_frame_pointer + 1) % self._ring_buffer_size  # Increase one and wrap around

        self._buffer_frame_counter += 1
        self._camera_frame_counter = frame_id + 1  # there is an offset between frames and camera frame counter

        missing_frame = self._camera_frame_counter - self._buffer_frame_counter

        if missing_frame > 0:
            self._total_lost_frames += missing_frame  # accumulate
            self._buffer_frame_counter = self._camera_frame_counter  # reset

        return missing_frame

    def get_tail(self, n: int = 1):
        """Get the last n frames from the buffer.

        Parameters
        ----------
        n : int
            Number of frames to return (oldest-to-newest). Clamped to
            buffer size - 1 so one slot stays free for the next write.

        Returns
        -------
        tuple[ndarray, ndarray] | None
            (frames, frame_ids), or None if n <= 0.
        """
        # return if user wants 0
        if n <= 0:
            return None

        # limit max number of frames to grab to buffer size - 1 (so there is  a free spot for the next frame)
        _max_frames_to_grab = self._ring_buffer_size - 1
        n = n if n <= _max_frames_to_grab else _max_frames_to_grab  # if asking more frame than avaliable max aut to buffer size

        # return the last n frames at the back of the buffer is enought
        with self._lock_ctx():
            tail_size = self._current_frame_pointer + 1

        # b_id = self._ring_frame_id[tail_size] #return the id of the last newest frame
        if n <= tail_size:
            b = self._ring_buffer[tail_size - n : tail_size].copy()  # back frames +1 because the next frame is not yet in the buffer
            b_counter = self._ring_frame_id[tail_size - n : tail_size].copy()  # return the id of the last newest frame
            return b, b_counter
        # if not, grab the remaining frames from the front of the buffer
        else:
            front_size = n - tail_size  # remaining frames to grab
            a = self._ring_buffer[-front_size:]  # front frames
            b = self._ring_buffer[0:tail_size]  # Get all the tail
            c = np.concatenate((a, b))

            a_counter = self._ring_frame_id[-front_size:]  # return the id of the last newest frame
            b_counter = self._ring_frame_id[0:tail_size]  # return the id of the last newest frame
            c_counter = np.concatenate((a_counter, b_counter))

            return c, c_counter  # contatenate from old to new (This creates a copy of the data)

    def reset(self) -> None:
        """Zero pointers and counters without reallocating the ring arrays.

        Call before streaming if an existing RingBuffer should be cleared.
        """
        self._ring_buffer.fill(0)
        self._ring_frame_id.fill(0)
        self._buffer_frame_counter = 0
        self._current_frame_pointer = 0
        self._next_frame_pointer = 0
        self._total_lost_frames = 0
        self._camera_frame_counter = 0
