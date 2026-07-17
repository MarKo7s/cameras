from typing import Tuple

from typings.cameras.backends.AlliedVision import VimbaCamera


class ROI:
    def __init__(self, cam: VimbaCamera):
        self._cam = cam
        self.width_min, self.width_max = cam.Width.get_range()
        self.width_inc = cam.Width.get_increment()
        self.height_min, self.height_max = cam.Height.get_range()
        self.height_inc = cam.Height.get_increment()
        self.offset_x_min, self.offset_x_max = cam.OffsetX.get_range()
        self.offset_x_inc = cam.OffsetX.get_increment()
        self.offset_y_min, self.offset_y_max = cam.OffsetY.get_range()
        self.offset_y_inc = cam.OffsetY.get_increment()
        self.width, self.height, self.offset_x, self.offset_y = self.get()

    def get(self) -> Tuple[int, int, int, int]:
        self.width = self._cam.Width.get()
        self.height = self._cam.Height.get()
        self.offset_x = self._cam.OffsetX.get()
        self.offset_y = self._cam.OffsetY.get()
        return self.width, self.height, self.offset_x, self.offset_y

    def _validate(self, value: int, min_val: int, max_val: int, inc: int, name: str) -> bool:
        if value < min_val or value > max_val:
            print(f'Attempted to set {name} to {value} but it is out of range ({min_val}, {max_val})')
            return False
        if inc and (value - min_val) % inc != 0:
            print(f'Attempted to set {name} to {value} but it is not a valid increment of {inc}')
            return False
        return True

    def set(self, width: int, height: int, offset_x: int, offset_y: int):
        if not all([
            self._validate(width, self.width_min, self.width_max, self.width_inc, 'width'),
            self._validate(height, self.height_min, self.height_max, self.height_inc, 'height'),
            self._validate(offset_x, self.offset_x_min, self.offset_x_max, self.offset_x_inc, 'offset_x'),
            self._validate(offset_y, self.offset_y_min, self.offset_y_max, self.offset_y_inc, 'offset_y'),
        ]):
            return
        self._cam.OffsetX.set(0)
        self._cam.OffsetY.set(0)
        self._cam.Width.set(width)
        self._cam.Height.set(height)
        self._cam.OffsetX.set(offset_x)
        self._cam.OffsetY.set(offset_y)
        return self.get()

    def full(self):
        self._cam.OffsetX.set(0)
        self._cam.OffsetY.set(0)
        self._cam.Width.set(self._cam.WidthMax.get())
        self._cam.Height.set(self._cam.HeightMax.get())
        return self.get()
