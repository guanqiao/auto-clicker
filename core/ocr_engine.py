"""
OCR 文字识别模块
支持屏幕文字识别
"""

import os
import sys
import logging
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

# 尝试导入 PIL
try:
    from PIL import Image
except Exception:
    Image = None
    logger.warning("Pillow 未安装，OCR 截图功能不可用。请执行: pip install Pillow")

# 尝试导入 easyocr
try:
    import easyocr
    _EASYOCR_AVAILABLE = True
except Exception:
    easyocr = None
    _EASYOCR_AVAILABLE = False

# 尝试导入 pytesseract
try:
    import pytesseract
    _PYTESSERACT_AVAILABLE = True
except Exception:
    pytesseract = None
    _PYTESSERACT_AVAILABLE = False

# 尝试导入屏幕截图库
try:
    import pyautogui
    _PYAUTOGUI_AVAILABLE = True
except Exception:
    pyautogui = None
    _PYAUTOGUI_AVAILABLE = False

try:
    from PIL import ImageGrab
    _IMAGEGRAB_AVAILABLE = True
except Exception:
    ImageGrab = None
    _IMAGEGRAB_AVAILABLE = False


class OcrEngine:
    """
    OCR 文字识别引擎。
    对标按键精灵 / 大漠插件的文字识别能力。

    引擎优先级：
        1. EasyOCR（推荐，开箱即用）
        2. Pytesseract（需额外安装 Tesseract-OCR）
        3. 无可用引擎时返回空字符串并记录警告
    """

    def __init__(self):
        self._reader = None
        self._engine_name: Optional[str] = None
        self._init_engine()

    def _init_engine(self):
        """
        按优先级初始化 OCR 引擎。
        """
        if _EASYOCR_AVAILABLE:
            try:
                # 默认支持中英文，延迟初始化可在首次识别时进行
                self._engine_name = "easyocr"
                logger.info("OCR 引擎已选择: EasyOCR")
                return
            except Exception as e:
                logger.warning(f"EasyOCR 初始化失败: {e}")

        if _PYTESSERACT_AVAILABLE:
            try:
                # 简单验证 tesseract 是否可用
                pytesseract.get_tesseract_version()
                self._engine_name = "pytesseract"
                logger.info("OCR 引擎已选择: Pytesseract")
                return
            except Exception as e:
                logger.warning(f"Pytesseract 不可用（可能未安装 Tesseract）: {e}")

        self._engine_name = None
        logger.warning(
            "当前没有可用的 OCR 引擎。"
            "建议安装 EasyOCR: pip install easyocr，"
            "或安装 Pytesseract + Tesseract-OCR。"
        )

    def is_available(self) -> bool:
        """
        检查是否有可用的 OCR 引擎。

        Returns:
            True 表示至少有一个引擎可用
        """
        return self._engine_name is not None

    def get_engine_name(self) -> str:
        """
        返回当前使用的引擎名称。

        Returns:
            引擎名称，如 'easyocr' / 'pytesseract' / 'none'
        """
        return self._engine_name or "none"

    def recognize_text(self, image_path: str = None, region: Tuple[int, int, int, int] = None) -> str:
        """
        识别图片或屏幕区域中的文字。

        Args:
            image_path: 图片文件路径；若为 None，则截取屏幕 region 区域进行识别
            region: 屏幕区域 (left, top, right, bottom)；仅在 image_path 为 None 时生效

        Returns:
            识别到的文字，失败或无可用的引擎时返回空字符串
        """
        if image_path is None:
            image = self._capture_region(region)
            if image is None:
                return ""
        else:
            if not os.path.isfile(image_path):
                logger.error(f"图片文件不存在: {image_path}")
                return ""
            try:
                image = Image.open(image_path)
            except Exception as e:
                logger.error(f"打开图片失败: {e}")
                return ""

        return self._do_recognize(image)

    def recognize_screen(self, region: Tuple[int, int, int, int] = None) -> str:
        """
        直接识别屏幕区域文字。

        Args:
            region: 屏幕区域 (left, top, right, bottom)

        Returns:
            识别到的文字
        """
        image = self._capture_region(region)
        if image is None:
            return ""
        return self._do_recognize(image)

    def _capture_region(self, region: Tuple[int, int, int, int] = None):
        """
        截取屏幕区域。

        Args:
            region: (left, top, right, bottom)，None 表示全屏

        Returns:
            PIL.Image 对象，失败时返回 None
        """
        if Image is None:
            logger.error("Pillow 未安装，无法截图。请执行: pip install Pillow")
            return None

        try:
            if _IMAGEGRAB_AVAILABLE:
                if region is not None:
                    return ImageGrab.grab(bbox=region)
                return ImageGrab.grab()
            elif _PYAUTOGUI_AVAILABLE:
                if region is not None:
                    return pyautogui.screenshot(region=region)
                return pyautogui.screenshot()
            else:
                logger.error(
                    "没有可用的截图库。请安装 Pillow（推荐）或 pyautogui: "
                    "pip install Pillow"
                )
                return None
        except Exception as e:
            logger.error(f"截图失败: {e}")
            return None

    def _do_recognize(self, image) -> str:
        """
        使用当前引擎执行 OCR 识别。

        Args:
            image: PIL.Image 对象

        Returns:
            识别到的文字
        """
        if self._engine_name == "easyocr":
            return self._recognize_with_easyocr(image)
        elif self._engine_name == "pytesseract":
            return self._recognize_with_pytesseract(image)
        else:
            logger.warning("没有可用的 OCR 引擎，跳过识别。")
            self._print_install_guide()
            return ""

    def _recognize_with_easyocr(self, image) -> str:
        """
        使用 EasyOCR 识别。
        """
        try:
            # 延迟初始化 reader，避免构造时耗时过长
            if self._reader is None:
                logger.info("正在初始化 EasyOCR reader（首次识别可能较慢）...")
                # 默认启用 GPU（如果可用），可通过环境变量控制
                gpu = os.environ.get("EASYOCR_GPU", "1") != "0"
                self._reader = easyocr.Reader(["ch_sim", "en"], gpu=gpu)

            # EasyOCR 需要文件路径或 numpy 数组
            import numpy as np
            arr = np.array(image)
            results = self._reader.readtext(arr, detail=0)
            return "\n".join(results)
        except Exception as e:
            logger.error(f"EasyOCR 识别失败: {e}")
            return ""

    def _recognize_with_pytesseract(self, image) -> str:
        """
        使用 Pytesseract 识别。
        """
        try:
            text = pytesseract.image_to_string(image, lang="chi_sim+eng")
            return text.strip()
        except Exception as e:
            logger.error(f"Pytesseract 识别失败: {e}")
            return ""

    def _print_install_guide(self):
        """
        打印 OCR 引擎安装指引。
        """
        guide = (
            "\n【OCR 引擎安装指引】\n"
            "方案 1（推荐）: pip install easyocr\n"
            "  - 首次运行会自动下载模型，可能需要代理。\n"
            "  - 如需禁用 GPU: 设置环境变量 EASYOCR_GPU=0\n"
            "\n"
            "方案 2: pip install pytesseract Pillow\n"
            "  - 额外需要安装 Tesseract-OCR:\n"
            "    Windows: https://github.com/UB-Mannheim/tesseract/wiki\n"
            "    Ubuntu/Debian: sudo apt-get install tesseract-ocr tesseract-ocr-chi-sim\n"
            "    macOS: brew install tesseract tesseract-lang\n"
        )
        logger.warning(guide)


if __name__ == "__main__":
    # 简单的 CLI 测试入口
    import argparse

    parser = argparse.ArgumentParser(description="AutoClicker OCR 测试工具")
    parser.add_argument("--image", default=None, help="要识别的图片路径")
    parser.add_argument(
        "--region",
        default=None,
        help="屏幕区域，格式: left,top,right,bottom",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    engine = OcrEngine()
    print(f"引擎可用: {engine.is_available()}")
    print(f"当前引擎: {engine.get_engine_name()}")

    region = None
    if args.region:
        try:
            region = tuple(int(x.strip()) for x in args.region.split(","))
            if len(region) != 4:
                raise ValueError
        except Exception:
            print("区域格式错误，应为: left,top,right,bottom")
            sys.exit(1)

    text = engine.recognize_text(image_path=args.image, region=region)
    print("识别结果:")
    print(text)
