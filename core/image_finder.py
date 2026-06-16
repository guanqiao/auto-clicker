"""
图像识别模块
支持找图找色功能
"""
import time
from typing import Tuple, Optional, List
from dataclasses import dataclass

try:
    from PIL import Image, ImageGrab
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False


@dataclass
class MatchResult:
    """匹配结果"""
    found: bool
    x: int = 0
    y: int = 0
    confidence: float = 0.0


class ImageFinder:
    """图像查找器"""
    
    def __init__(self):
        self.confidence_threshold = 0.8
    
    def find_image(self, template_path: str, region: Optional[Tuple[int, int, int, int]] = None,
                   confidence: float = 0.8) -> MatchResult:
        """
        在屏幕上查找图像
        
        Args:
            template_path: 模板图像路径
            region: 搜索区域 (left, top, width, height)
            confidence: 置信度阈值 (0-1)
        
        Returns:
            MatchResult: 匹配结果
        """
        if not PYAUTOGUI_AVAILABLE:
            return MatchResult(found=False)
        
        try:
            location = pyautogui.locateOnScreen(
                template_path,
                region=region,
                confidence=confidence,
                grayscale=True
            )
            
            if location:
                center = pyautogui.center(location)
                return MatchResult(
                    found=True,
                    x=center.x,
                    y=center.y,
                    confidence=confidence
                )
            return MatchResult(found=False)
        except Exception as e:
            print(f"找图失败: {e}")
            return MatchResult(found=False)
    
    def find_all_images(self, template_path: str, region: Optional[Tuple[int, int, int, int]] = None,
                        confidence: float = 0.8) -> List[MatchResult]:
        """
        查找屏幕上所有匹配的图像
        
        Args:
            template_path: 模板图像路径
            region: 搜索区域
            confidence: 置信度阈值
        
        Returns:
            List[MatchResult]: 所有匹配结果
        """
        if not PYAUTOGUI_AVAILABLE:
            return []
        
        try:
            locations = pyautogui.locateAllOnScreen(
                template_path,
                region=region,
                confidence=confidence,
                grayscale=True
            )
            
            results = []
            for location in locations:
                center = pyautogui.center(location)
                results.append(MatchResult(
                    found=True,
                    x=center.x,
                    y=center.y,
                    confidence=confidence
                ))
            return results
        except Exception as e:
            print(f"找图失败: {e}")
            return []
    
    def wait_for_image(self, template_path: str, timeout: float = 10.0,
                       interval: float = 0.5, confidence: float = 0.8) -> MatchResult:
        """
        等待图像出现
        
        Args:
            template_path: 模板图像路径
            timeout: 超时时间（秒）
            interval: 检查间隔（秒）
            confidence: 置信度阈值
        
        Returns:
            MatchResult: 匹配结果
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            result = self.find_image(template_path, confidence=confidence)
            if result.found:
                return result
            time.sleep(interval)
        return MatchResult(found=False)
    
    def find_color(self, color: Tuple[int, int, int], 
                   region: Optional[Tuple[int, int, int, int]] = None) -> MatchResult:
        """
        在屏幕上查找指定颜色
        
        Args:
            color: RGB颜色元组 (r, g, b)
            region: 搜索区域
        
        Returns:
            MatchResult: 匹配结果
        """
        if not PIL_AVAILABLE:
            return MatchResult(found=False)
        
        try:
            screenshot = ImageGrab.grab(bbox=region)
            pixels = screenshot.load()
            
            width, height = screenshot.size
            for y in range(height):
                for x in range(width):
                    pixel = pixels[x, y]
                    if pixel[:3] == color:
                        # 转换为屏幕坐标
                        screen_x = (region[0] if region else 0) + x
                        screen_y = (region[1] if region else 0) + y
                        return MatchResult(found=True, x=screen_x, y=screen_y, confidence=1.0)
            
            return MatchResult(found=False)
        except Exception as e:
            print(f"找色失败: {e}")
            return MatchResult(found=False)
    
    def get_pixel_color(self, x: int, y: int) -> Tuple[int, int, int]:
        """
        获取指定坐标的颜色
        
        Args:
            x: 屏幕X坐标
            y: 屏幕Y坐标
        
        Returns:
            Tuple[int, int, int]: RGB颜色值
        """
        if not PYAUTOGUI_AVAILABLE:
            return (0, 0, 0)
        
        try:
            return pyautogui.pixel(x, y)
        except Exception as e:
            print(f"获取颜色失败: {e}")
            return (0, 0, 0)
    
    def take_screenshot(self, region: Optional[Tuple[int, int, int, int]] = None,
                        save_path: Optional[str] = None):
        """
        截取屏幕截图
        
        Args:
            region: 截图区域
            save_path: 保存路径
        
        Returns:
            Image.Image: 截图图像
        """
        if not PIL_AVAILABLE:
            return None
        
        screenshot = ImageGrab.grab(bbox=region)
        if save_path:
            screenshot.save(save_path)
        return screenshot


# 单例实例
_image_finder: Optional[ImageFinder] = None


def get_image_finder() -> ImageFinder:
    """获取图像查找器实例"""
    global _image_finder
    if _image_finder is None:
        _image_finder = ImageFinder()
    return _image_finder
