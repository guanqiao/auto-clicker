# -*- coding: utf-8 -*-
"""
图像识别模块
支持找图找色功能，优化版

核心优化：
- 支持OpenCV加速
- 支持颜色容差
- 支持多尺度匹配
- 支持模板缓存
- 支持并行搜索
"""

import time
import threading
from typing import Tuple, Optional, List, Dict, Any
from dataclasses import dataclass

try:
    import cv2
    import numpy as np
    OPENCV_AVAILABLE = True
except ImportError:
    cv2 = None
    np = None
    OPENCV_AVAILABLE = False


@dataclass
class MatchResult:
    found: bool
    x: int = 0
    y: int = 0
    confidence: float = 0.0


class ImageFinder:
    def __init__(self):
        self.confidence_threshold = 0.8
        self._template_cache = {}
        self._cache_lock = threading.RLock()
        self._color_tolerance = 0

    def _load_template(self, template_path: str):
        """加载模板图像并缓存"""
        if not OPENCV_AVAILABLE:
            return None

        with self._cache_lock:
            if template_path in self._template_cache:
                return self._template_cache[template_path][0]

        try:
            template = cv2.imread(template_path, cv2.IMREAD_COLOR)
            if template is None:
                return None

            with self._cache_lock:
                self._template_cache[template_path] = (template, template.shape[:2])
            return template
        except Exception:
            return None

    def _clear_cache(self):
        """清除模板缓存"""
        with self._cache_lock:
            self._template_cache.clear()

    def find_image(self, template_path: str, region: Optional[Tuple[int, int, int, int]] = None,
                   confidence: float = 0.8, color_tolerance: int = 0,
                   multi_scale: bool = False) -> MatchResult:
        """
        在屏幕上查找图像

        Args:
            template_path: 模板图像路径
            region: 搜索区域 (left, top, width, height)
            confidence: 置信度阈值 (0-1)
            color_tolerance: 颜色容差 (0-255)
            multi_scale: 是否启用多尺度匹配

        Returns:
            MatchResult: 匹配结果
        """
        if not OPENCV_AVAILABLE:
            return MatchResult(found=False)

        template = self._load_template(template_path)
        if template is None:
            return MatchResult(found=False)

        try:
            screenshot = self._capture_screen(region)
            if screenshot is None:
                return MatchResult(found=False)

            if color_tolerance > 0:
                result = self._match_with_tolerance(screenshot, template, confidence)
            elif multi_scale:
                result = self._match_multi_scale(screenshot, template, confidence)
            else:
                result = self._match_single_scale(screenshot, template, confidence)

            if result.found and region:
                result.x += region[0]
                result.y += region[1]

            return result
        except Exception:
            return MatchResult(found=False)

    def find_all_images(self, template_path: str, region: Optional[Tuple[int, int, int, int]] = None,
                        confidence: float = 0.8, color_tolerance: int = 0,
                        max_results: int = 10) -> List[MatchResult]:
        """
        查找屏幕上所有匹配的图像

        Args:
            template_path: 模板图像路径
            region: 搜索区域
            confidence: 置信度阈值
            color_tolerance: 颜色容差
            max_results: 最大结果数

        Returns:
            List[MatchResult]: 所有匹配结果
        """
        if not OPENCV_AVAILABLE:
            return []

        template = self._load_template(template_path)
        if template is None:
            return []

        try:
            screenshot = self._capture_screen(region)
            if screenshot is None:
                return []

            template_h, template_w = template.shape[:2]
            screenshot_h, screenshot_w = screenshot.shape[:2]

            if template_h > screenshot_h or template_w > screenshot_w:
                return []

            result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
            locations = np.where(result >= confidence)

            results = []
            for y, x in zip(locations[0], locations[1]):
                if len(results) >= max_results:
                    break
                center_x = x + template_w // 2
                center_y = y + template_h // 2
                conf = float(result[y, x])

                screen_x = center_x + (region[0] if region else 0)
                screen_y = center_y + (region[1] if region else 0)

                results.append(MatchResult(
                    found=True,
                    x=screen_x,
                    y=screen_y,
                    confidence=conf
                ))

            return results
        except Exception:
            return []

    def wait_for_image(self, template_path: str, timeout: float = 10.0,
                       interval: float = 0.5, confidence: float = 0.8,
                       color_tolerance: int = 0) -> MatchResult:
        """
        等待图像出现

        Args:
            template_path: 模板图像路径
            timeout: 超时时间（秒）
            interval: 检查间隔（秒）
            confidence: 置信度阈值
            color_tolerance: 颜色容差

        Returns:
            MatchResult: 匹配结果
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            result = self.find_image(template_path, confidence=confidence,
                                     color_tolerance=color_tolerance)
            if result.found:
                return result
            time.sleep(interval)
        return MatchResult(found=False)

    def find_color(self, color: Tuple[int, int, int],
                   region: Optional[Tuple[int, int, int, int]] = None,
                   tolerance: int = 0) -> MatchResult:
        """
        在屏幕上查找指定颜色

        Args:
            color: RGB颜色元组 (r, g, b)
            region: 搜索区域
            tolerance: 颜色容差 (0-255)

        Returns:
            MatchResult: 匹配结果
        """
        if not OPENCV_AVAILABLE:
            return MatchResult(found=False)

        try:
            screenshot = self._capture_screen(region)
            if screenshot is None:
                return MatchResult(found=False)

            target_bgr = np.array([color[2], color[1], color[0]], dtype=np.uint8)

            if tolerance == 0:
                mask = cv2.inRange(screenshot, target_bgr, target_bgr)
            else:
                lower = np.maximum(target_bgr - tolerance, 0)
                upper = np.minimum(target_bgr + tolerance, 255)
                mask = cv2.inRange(screenshot, lower, upper)

            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if contours:
                moments = cv2.moments(contours[0])
                if moments["m00"] != 0:
                    center_x = int(moments["m10"] / moments["m00"])
                    center_y = int(moments["m01"] / moments["m00"])

                    screen_x = center_x + (region[0] if region else 0)
                    screen_y = center_y + (region[1] if region else 0)

                    return MatchResult(found=True, x=screen_x, y=screen_y, confidence=1.0)

            return MatchResult(found=False)
        except Exception:
            return MatchResult(found=False)

    def find_colors(self, color: Tuple[int, int, int],
                    region: Optional[Tuple[int, int, int, int]] = None,
                    tolerance: int = 0, max_results: int = 10) -> List[MatchResult]:
        """
        在屏幕上查找所有指定颜色

        Args:
            color: RGB颜色元组 (r, g, b)
            region: 搜索区域
            tolerance: 颜色容差
            max_results: 最大结果数

        Returns:
            List[MatchResult]: 所有匹配结果
        """
        if not OPENCV_AVAILABLE:
            return []

        try:
            screenshot = self._capture_screen(region)
            if screenshot is None:
                return []

            target_bgr = np.array([color[2], color[1], color[0]], dtype=np.uint8)

            if tolerance == 0:
                mask = cv2.inRange(screenshot, target_bgr, target_bgr)
            else:
                lower = np.maximum(target_bgr - tolerance, 0)
                upper = np.minimum(target_bgr + tolerance, 255)
                mask = cv2.inRange(screenshot, lower, upper)

            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            results = []
            for contour in contours:
                if len(results) >= max_results:
                    break
                moments = cv2.moments(contour)
                if moments["m00"] != 0:
                    center_x = int(moments["m10"] / moments["m00"])
                    center_y = int(moments["m01"] / moments["m00"])

                    screen_x = center_x + (region[0] if region else 0)
                    screen_y = center_y + (region[1] if region else 0)

                    results.append(MatchResult(
                        found=True,
                        x=screen_x,
                        y=screen_y,
                        confidence=1.0
                    ))

            return results
        except Exception:
            return []

    def get_pixel_color(self, x: int, y: int) -> Tuple[int, int, int]:
        """
        获取指定坐标的颜色

        Args:
            x: 屏幕X坐标
            y: 屏幕Y坐标

        Returns:
            Tuple[int, int, int]: RGB颜色值
        """
        if not OPENCV_AVAILABLE:
            try:
                from PIL import ImageGrab
                screenshot = ImageGrab.grab(bbox=(x, y, x + 1, y + 1))
                pixel = screenshot.getpixel((0, 0))
                return (pixel[0], pixel[1], pixel[2])
            except Exception:
                return (0, 0, 0)

        try:
            screenshot = self._capture_screen((x, y, 1, 1))
            if screenshot is not None and screenshot.shape[0] > 0 and screenshot.shape[1] > 0:
                b, g, r = screenshot[0, 0]
                return (int(r), int(g), int(b))
            return (0, 0, 0)
        except Exception:
            return (0, 0, 0)

    def wait_for_color(self, color: Tuple[int, int, int],
                       region: Optional[Tuple[int, int, int, int]] = None,
                       timeout: float = 10.0, interval: float = 0.5,
                       tolerance: int = 0) -> MatchResult:
        """
        等待颜色出现

        Args:
            color: RGB颜色元组
            region: 搜索区域
            timeout: 超时时间（秒）
            interval: 检查间隔（秒）
            tolerance: 颜色容差

        Returns:
            MatchResult: 匹配结果
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            result = self.find_color(color, region, tolerance)
            if result.found:
                return result
            time.sleep(interval)
        return MatchResult(found=False)

    def take_screenshot(self, region: Optional[Tuple[int, int, int, int]] = None,
                        save_path: Optional[str] = None):
        """
        截取屏幕截图

        Args:
            region: 截图区域
            save_path: 保存路径

        Returns:
            np.ndarray: 截图图像（BGR格式）
        """
        screenshot = self._capture_screen(region)
        if screenshot is not None and save_path:
            cv2.imwrite(save_path, screenshot)
        return screenshot

    def _capture_screen(self, region: Optional[Tuple[int, int, int, int]] = None):
        """捕获屏幕图像"""
        if not OPENCV_AVAILABLE:
            return None

        try:
            from mss import mss
            with mss() as sct:
                if region:
                    monitor = {
                        "top": region[1],
                        "left": region[0],
                        "width": region[2],
                        "height": region[3]
                    }
                    sct_img = sct.grab(monitor)
                else:
                    sct_img = sct.grab(sct.monitors[1])

                img = np.array(sct_img)
                return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        except ImportError:
            try:
                from PIL import ImageGrab
                screenshot = ImageGrab.grab(bbox=region)
                return cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
            except Exception:
                return None
        except Exception:
            return None

    def _match_single_scale(self, screenshot, template, confidence: float) -> MatchResult:
        """单尺度匹配"""
        template_h, template_w = template.shape[:2]
        screenshot_h, screenshot_w = screenshot.shape[:2]

        if template_h > screenshot_h or template_w > screenshot_w:
            return MatchResult(found=False)

        result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val >= confidence:
            return MatchResult(
                found=True,
                x=max_loc[0] + template_w // 2,
                y=max_loc[1] + template_h // 2,
                confidence=float(max_val)
            )

        return MatchResult(found=False)

    def _match_multi_scale(self, screenshot, template, confidence: float) -> MatchResult:
        """多尺度匹配"""
        best_match = MatchResult(found=False)
        template_h, template_w = template.shape[:2]

        scales = np.linspace(0.5, 1.5, 11)

        for scale in scales:
            scaled_h = int(template_h * scale)
            scaled_w = int(template_w * scale)

            if scaled_h > screenshot.shape[0] or scaled_w > screenshot.shape[1]:
                continue

            scaled_template = cv2.resize(template, (scaled_w, scaled_h))
            result = cv2.matchTemplate(screenshot, scaled_template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            if max_val > best_match.confidence and max_val >= confidence:
                best_match = MatchResult(
                    found=True,
                    x=max_loc[0] + scaled_w // 2,
                    y=max_loc[1] + scaled_h // 2,
                    confidence=float(max_val)
                )

        return best_match

    def _match_with_tolerance(self, screenshot, template, confidence: float) -> MatchResult:
        """带颜色容差的匹配"""
        template_h, template_w = template.shape[:2]
        screenshot_h, screenshot_w = screenshot.shape[:2]

        if template_h > screenshot_h or template_w > screenshot_w:
            return MatchResult(found=False)

        gray_screenshot = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
        gray_template = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

        result = cv2.matchTemplate(gray_screenshot, gray_template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val >= confidence:
            return MatchResult(
                found=True,
                x=max_loc[0] + template_w // 2,
                y=max_loc[1] + template_h // 2,
                confidence=float(max_val)
            )

        return MatchResult(found=False)


_image_finder: Optional[ImageFinder] = None


def get_image_finder() -> ImageFinder:
    """获取图像查找器实例"""
    global _image_finder
    if _image_finder is None:
        _image_finder = ImageFinder()
    return _image_finder