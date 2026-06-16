# -*- coding: utf-8 -*-
"""
后台屏幕读取模块
支持从后台窗口直接读取像素数据，实现真正的后台图色识别
对标按键精灵的后台找图找色功能

核心技术：
- 使用 Win32 API 的 GetWindowDC 获取窗口设备上下文
- 使用 BitBlt 将窗口内容复制到内存DC
- 使用 GetPixel 读取指定坐标的颜色
- 支持后台截图、找图、找色等操作

注意：
- 需要以管理员身份运行才能获取某些窗口的DC
- 某些游戏/应用可能使用DirectX/OpenGL渲染，无法通过此方式读取
"""

import sys
import ctypes
import ctypes.wintypes
from typing import Tuple, Optional, List, Dict, Any
from dataclasses import dataclass

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32

    SRCCOPY = 0x00CC0020
    DIB_RGB_COLORS = 0
    BI_RGB = 0

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", ctypes.c_uint32),
            ("biWidth", ctypes.c_int32),
            ("biHeight", ctypes.c_int32),
            ("biPlanes", ctypes.c_uint16),
            ("biBitCount", ctypes.c_uint16),
            ("biCompression", ctypes.c_uint32),
            ("biSizeImage", ctypes.c_uint32),
            ("biXPelsPerMeter", ctypes.c_int32),
            ("biYPelsPerMeter", ctypes.c_int32),
            ("biClrUsed", ctypes.c_uint32),
            ("biClrImportant", ctypes.c_uint32),
        ]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [
            ("bmiHeader", BITMAPINFOHEADER),
            ("bmiColors", ctypes.c_uint32 * 1),
        ]


@dataclass
class BackendImage:
    """后台图像数据类"""
    width: int
    height: int
    pixels: List[int]

    def get_pixel(self, x: int, y: int) -> Tuple[int, int, int]:
        """获取指定坐标的RGB颜色"""
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return (0, 0, 0)
        idx = (y * self.width + x) * 3
        if idx + 2 >= len(self.pixels):
            return (0, 0, 0)
        return (self.pixels[idx], self.pixels[idx + 1], self.pixels[idx + 2])

    def get_pixel_bgr(self, x: int, y: int) -> Tuple[int, int, int]:
        """获取指定坐标的BGR颜色（用于OpenCV）"""
        r, g, b = self.get_pixel(x, y)
        return (b, g, r)


class BackendScreenReader:
    """
    后台屏幕读取器
    通过 Win32 API 直接从窗口DC读取像素，无需前台显示
    """

    def __init__(self):
        self._dc_cache: Dict[int, int] = {}
        self._memory_dc = None
        self._bitmap = None

    def get_window_dc(self, hwnd: int) -> Optional[int]:
        """获取窗口的设备上下文"""
        if not IS_WINDOWS:
            return None
        try:
            hdc = user32.GetWindowDC(hwnd)
            if hdc:
                return hdc
            return None
        except Exception:
            return None

    def release_window_dc(self, hwnd: int, hdc: int):
        """释放窗口设备上下文"""
        if not IS_WINDOWS:
            return
        try:
            user32.ReleaseDC(hwnd, hdc)
        except Exception:
            pass

    def get_pixel_color(self, hwnd: int, x: int, y: int) -> Tuple[int, int, int]:
        """
        从后台窗口读取指定坐标的颜色

        Args:
            hwnd: 窗口句柄
            x: 窗口内相对X坐标
            y: 窗口内相对Y坐标

        Returns:
            RGB颜色元组
        """
        if not IS_WINDOWS:
            return (0, 0, 0)

        hdc = self.get_window_dc(hwnd)
        if not hdc:
            return (0, 0, 0)

        try:
            color_ref = gdi32.GetPixel(hdc, x, y)
            if color_ref == 0xFFFFFFFF:
                return (0, 0, 0)
            r = color_ref & 0xFF
            g = (color_ref >> 8) & 0xFF
            b = (color_ref >> 16) & 0xFF
            return (r, g, b)
        finally:
            self.release_window_dc(hwnd, hdc)

    def capture_window(self, hwnd: int) -> Optional[BackendImage]:
        """
        截取后台窗口的完整图像

        Args:
            hwnd: 窗口句柄

        Returns:
            BackendImage 或 None
        """
        if not IS_WINDOWS:
            return None

        hdc = self.get_window_dc(hwnd)
        if not hdc:
            return None

        try:
            rect = ctypes.wintypes.RECT()
            if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
                return None

            width = rect.right - rect.left
            height = rect.bottom - rect.top

            if width <= 0 or height <= 0:
                return None

            mem_dc = gdi32.CreateCompatibleDC(hdc)
            if not mem_dc:
                return None

            try:
                bmp = gdi32.CreateCompatibleBitmap(hdc, width, height)
                if not bmp:
                    return None

                try:
                    old_bmp = gdi32.SelectObject(mem_dc, bmp)

                    if not gdi32.BitBlt(
                        mem_dc, 0, 0, width, height,
                        hdc, 0, 0, SRCCOPY
                    ):
                        return None

                    bmi = BITMAPINFO()
                    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
                    bmi.bmiHeader.biWidth = width
                    bmi.bmiHeader.biHeight = -height
                    bmi.bmiHeader.biPlanes = 1
                    bmi.bmiHeader.biBitCount = 24
                    bmi.bmiHeader.biCompression = BI_RGB

                    buffer_size = width * height * 3
                    buffer = (ctypes.c_uint8 * buffer_size)()

                    gdi32.GetDIBits(
                        mem_dc, bmp, 0, height,
                        ctypes.byref(buffer),
                        ctypes.byref(bmi),
                        DIB_RGB_COLORS
                    )

                    pixels = list(buffer)
                    return BackendImage(width=width, height=height, pixels=pixels)

                finally:
                    gdi32.DeleteObject(bmp)
            finally:
                gdi32.DeleteDC(mem_dc)

        finally:
            self.release_window_dc(hwnd, hdc)

    def capture_window_region(self, hwnd: int, x: int, y: int, 
                              width: int, height: int) -> Optional[BackendImage]:
        """
        截取后台窗口的指定区域

        Args:
            hwnd: 窗口句柄
            x: 起始X坐标
            y: 起始Y坐标
            width: 区域宽度
            height: 区域高度

        Returns:
            BackendImage 或 None
        """
        if not IS_WINDOWS:
            return None

        hdc = self.get_window_dc(hwnd)
        if not hdc:
            return None

        try:
            mem_dc = gdi32.CreateCompatibleDC(hdc)
            if not mem_dc:
                return None

            try:
                bmp = gdi32.CreateCompatibleBitmap(hdc, width, height)
                if not bmp:
                    return None

                try:
                    gdi32.SelectObject(mem_dc, bmp)

                    if not gdi32.BitBlt(
                        mem_dc, 0, 0, width, height,
                        hdc, x, y, SRCCOPY
                    ):
                        return None

                    bmi = BITMAPINFO()
                    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
                    bmi.bmiHeader.biWidth = width
                    bmi.bmiHeader.biHeight = -height
                    bmi.bmiHeader.biPlanes = 1
                    bmi.bmiHeader.biBitCount = 24
                    bmi.bmiHeader.biCompression = BI_RGB

                    buffer_size = width * height * 3
                    buffer = (ctypes.c_uint8 * buffer_size)()

                    gdi32.GetDIBits(
                        mem_dc, bmp, 0, height,
                        ctypes.byref(buffer),
                        ctypes.byref(bmi),
                        DIB_RGB_COLORS
                    )

                    pixels = list(buffer)
                    return BackendImage(width=width, height=height, pixels=pixels)

                finally:
                    gdi32.DeleteObject(bmp)
            finally:
                gdi32.DeleteDC(mem_dc)

        finally:
            self.release_window_dc(hwnd, hdc)

    def find_color(self, hwnd: int, color: Tuple[int, int, int],
                   x1: int, y1: int, x2: int, y2: int,
                   similarity: float = 1.0) -> Tuple[int, int]:
        """
        在后台窗口中查找指定颜色

        Args:
            hwnd: 窗口句柄
            color: RGB颜色元组
            x1, y1: 搜索区域左上角
            x2, y2: 搜索区域右下角
            similarity: 相似度 (0-1)

        Returns:
            (x, y) 找到的坐标，未找到返回 (-1, -1)
        """
        image = self.capture_window_region(hwnd, x1, y1, x2 - x1, y2 - y1)
        if not image:
            return (-1, -1)

        tolerance = int((1 - similarity) * 255)
        target_r, target_g, target_b = color

        for y in range(image.height):
            for x in range(image.width):
                r, g, b = image.get_pixel(x, y)
                if (abs(r - target_r) <= tolerance and
                    abs(g - target_g) <= tolerance and
                    abs(b - target_b) <= tolerance):
                    return (x1 + x, y1 + y)

        return (-1, -1)

    def find_image(self, hwnd: int, template_path: str,
                   x1: int = 0, y1: int = 0, x2: int = 0, y2: int = 0,
                   similarity: float = 0.8) -> Tuple[int, int]:
        """
        在后台窗口中查找指定图像

        Args:
            hwnd: 窗口句柄
            template_path: 模板图像路径
            x1, y1: 搜索区域左上角 (0,0表示全屏)
            x2, y2: 搜索区域右下角 (0,0表示全屏)
            similarity: 相似度 (0-1)

        Returns:
            (x, y) 找到的坐标，未找到返回 (-1, -1)
        """
        try:
            from PIL import Image
            template = Image.open(template_path).convert("RGB")
        except Exception:
            return (-1, -1)

        tw, th = template.size
        if tw == 0 or th == 0:
            return (-1, -1)

        rect = ctypes.wintypes.RECT()
        if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
            return (-1, -1)

        win_width = rect.right - rect.left
        win_height = rect.bottom - rect.top

        if x2 == 0:
            x2 = win_width
        if y2 == 0:
            y2 = win_height

        search_width = x2 - x1
        search_height = y2 - y1

        if search_width < tw or search_height < th:
            return (-1, -1)

        image = self.capture_window_region(hwnd, x1, y1, search_width, search_height)
        if not image:
            return (-1, -1)

        template_pixels = list(template.getdata())
        template_rgb = [(r, g, b) for (r, g, b) in template_pixels]

        tolerance = int((1 - similarity) * 255)
        best_score = 0
        best_pos = (-1, -1)

        for y in range(search_height - th + 1):
            for x in range(search_width - tw + 1):
                score = 0
                total = 0
                for ty in range(th):
                    for tx in range(tw):
                        r1, g1, b1 = image.get_pixel(x + tx, y + ty)
                        r2, g2, b2 = template_rgb[ty * tw + tx]
                        if (abs(r1 - r2) <= tolerance and
                            abs(g1 - g2) <= tolerance and
                            abs(b1 - b2) <= tolerance):
                            score += 1
                        total += 1

                match_rate = score / total
                if match_rate >= similarity and match_rate > best_score:
                    best_score = match_rate
                    best_pos = (x1 + x + tw // 2, y1 + y + th // 2)
                    if match_rate == 1.0:
                        return best_pos

        return best_pos

    def wait_for_color(self, hwnd: int, color: Tuple[int, int, int],
                       x1: int, y1: int, x2: int, y2: int,
                       timeout: float = 10.0, interval: float = 0.5,
                       similarity: float = 1.0) -> Tuple[int, int]:
        """
        等待后台窗口中出现指定颜色

        Args:
            hwnd: 窗口句柄
            color: RGB颜色元组
            x1, y1, x2, y2: 搜索区域
            timeout: 超时时间（秒）
            interval: 检查间隔（秒）
            similarity: 相似度

        Returns:
            (x, y) 找到的坐标，超时返回 (-1, -1)
        """
        import time
        start_time = time.time()
        while time.time() - start_time < timeout:
            result = self.find_color(hwnd, color, x1, y1, x2, y2, similarity)
            if result != (-1, -1):
                return result
            time.sleep(interval)
        return (-1, -1)

    def wait_for_image(self, hwnd: int, template_path: str,
                       x1: int = 0, y1: int = 0, x2: int = 0, y2: int = 0,
                       timeout: float = 10.0, interval: float = 0.5,
                       similarity: float = 0.8) -> Tuple[int, int]:
        """
        等待后台窗口中出现指定图像

        Args:
            hwnd: 窗口句柄
            template_path: 模板图像路径
            x1, y1, x2, y2: 搜索区域
            timeout: 超时时间（秒）
            interval: 检查间隔（秒）
            similarity: 相似度

        Returns:
            (x, y) 找到的坐标，超时返回 (-1, -1)
        """
        import time
        start_time = time.time()
        while time.time() - start_time < timeout:
            result = self.find_image(hwnd, template_path, x1, y1, x2, y2, similarity)
            if result != (-1, -1):
                return result
            time.sleep(interval)
        return (-1, -1)

    def get_window_size(self, hwnd: int) -> Tuple[int, int]:
        """获取窗口客户区大小"""
        if not IS_WINDOWS:
            return (0, 0)
        try:
            rect = ctypes.wintypes.RECT()
            if user32.GetClientRect(hwnd, ctypes.byref(rect)):
                return (rect.right - rect.left, rect.bottom - rect.top)
            return (0, 0)
        except Exception:
            return (0, 0)


_backend_reader: Optional[BackendScreenReader] = None


def get_backend_screen_reader() -> BackendScreenReader:
    """获取后台屏幕读取器单例"""
    global _backend_reader
    if _backend_reader is None:
        _backend_reader = BackendScreenReader()
    return _backend_reader


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="后台屏幕读取测试工具")
    parser.add_argument("--hwnd", type=int, default=0, help="窗口句柄")
    parser.add_argument("--test-pixel", action="store_true", help="测试读取像素")
    parser.add_argument("--test-capture", action="store_true", help="测试截取窗口")
    parser.add_argument("--test-find-color", action="store_true", help="测试找色")
    parser.add_argument("--color", default="FF0000", help="颜色值，如 FF0000")
    args = parser.parse_args()

    reader = BackendScreenReader()

    if args.hwnd == 0:
        args.hwnd = user32.GetForegroundWindow()
        print(f"使用前台窗口句柄: {args.hwnd}")

    if args.test_pixel:
        print("测试读取像素...")
        color = reader.get_pixel_color(args.hwnd, 100, 100)
        print(f"坐标 (100, 100) 的颜色: {color}")

    if args.test_capture:
        print("测试截取窗口...")
        image = reader.capture_window(args.hwnd)
        if image:
            print(f"截取成功: {image.width}x{image.height}")
            print(f"像素数量: {len(image.pixels)}")
        else:
            print("截取失败")

    if args.test_find_color:
        print("测试找色...")
        try:
            color_str = args.color.lstrip("#")
            r = int(color_str[0:2], 16)
            g = int(color_str[2:4], 16)
            b = int(color_str[4:6], 16)
            result = reader.find_color(args.hwnd, (r, g, b), 0, 0, 0, 0)
            print(f"找色结果: {result}")
        except Exception as e:
            print(f"颜色格式错误: {e}")